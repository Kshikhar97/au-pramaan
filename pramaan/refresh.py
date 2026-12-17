"""Non-overlapping 24-hour corpus refresh with actual fetch/change evidence."""
import asyncio
from collections.abc import Awaitable,Callable
from datetime import datetime,timedelta,timezone
import json

from . import ledger

SCHEMA='''
CREATE TABLE IF NOT EXISTS refresh_jobs (
 id INTEGER PRIMARY KEY,origin TEXT NOT NULL,started_at TEXT NOT NULL,finished_at TEXT,
 status TEXT NOT NULL,found INTEGER DEFAULT 0,fetched INTEGER DEFAULT 0,failed INTEGER DEFAULT 0,
 changed INTEGER DEFAULT 0,error TEXT);
CREATE TABLE IF NOT EXISTS content_changes (
 id INTEGER PRIMARY KEY,job_id INTEGER REFERENCES refresh_jobs(id),document_id INTEGER REFERENCES documents(id),
 previous_hash TEXT,new_hash TEXT NOT NULL,detected_at TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS refresh_extraction_errors (
 document_id INTEGER PRIMARY KEY,error TEXT NOT NULL);
'''


class RefreshFailure(RuntimeError):
    """A failed job that retains counts already measured before the failure."""

    def __init__(self,message: str,counts: dict) -> None:
        """Attach observed counts to the failure rather than replacing them with zero."""
        super().__init__(message)
        self.counts=counts


def refresh_corpus(job_id: int) -> dict:
    """Force real network checks; extract/hash/index only changed source documents."""
    from .discover import discover,kind_of
    from .fetch import fetch
    from .extract_pdf import extract as pdf_extract
    from .extract_html import extract as html_extract
    from .extraction import insert_chunks
    from . import index,versions
    c=ledger.connect();c.executescript(SCHEMA)
    log=ledger.start_crawl(c,f'refresh job {job_id}');c.commit()
    found=fetched=failed=changed=0
    unchanged=transferred=saved=0
    errors=[]
    try:
        discovery=discover()
        if discovery['seed_errors'] or not discovery['sitemap'] or not discovery['llms']:
            raise RuntimeError('Incomplete discovery: '+json.dumps(discovery['seed_errors']))
        routes=discovery['routes'];found=len(routes)
        for url,via in routes.items():
            # Discovery must not advance an existing document's last_checked.
            if c.execute('SELECT 1 FROM documents WHERE url=?',(url,)).fetchone() is None:
                ledger.upsert_document(c,url,kind_of(url),via)
        c.commit()
        for url in sorted(routes):
            before=c.execute('SELECT * FROM documents WHERE url=?',(url,)).fetchone()
            result=fetch(url,force=True,conn=c)
            c.commit()
            transferred+=result.transferred_bytes;saved+=result.saved_bytes
            if result.not_modified:
                fetched+=1;unchanged+=1;continue
            if result.error:
                failed+=1;errors.append({'url':url,'error':result.error});continue
            fetched+=1
            digest=ledger.content_hash(result.body)
            if before['content_hash']==digest and before['extraction_confidence'] is not None:
                continue
            changed+=1
            with c:
                c.execute('INSERT INTO content_changes(job_id,document_id,previous_hash,new_hash,detected_at) VALUES (?,?,?,?,?)',(job_id,before['id'],before['content_hash'],digest,ledger.now()))
            try:
                with c:
                    extractor=pdf_extract if result.body.startswith(b'%PDF-') else html_extract
                    chunks=extractor(before['id'],result.body,result.url,conn=c)
                    insert_chunks(c,before['id'],chunks)
                    c.execute('DELETE FROM refresh_extraction_errors WHERE document_id=?',(before['id'],))
            except Exception as exc:
                failed+=1;error=f'{type(exc).__name__}: {exc}'
                errors.append({'url':url,'error':error})
                with c:
                    c.execute('DELETE FROM chunks WHERE document_id=?',(before['id'],))
                    c.execute('UPDATE documents SET extraction_confidence=NULL,effective_date=NULL,effective_date_raw=NULL WHERE id=?',(before['id'],))
                    c.execute('CREATE TABLE IF NOT EXISTS refresh_extraction_errors (document_id INTEGER PRIMARY KEY,error TEXT NOT NULL)')
                    c.execute('INSERT OR REPLACE INTO refresh_extraction_errors VALUES (?,?)',(before['id'],error))
        # Fingerprints/lexical artifacts must reflect removed or new chunks too.
        if changed: index.build()
        from .facts import populate
        populate(c)
        from .profile import populate as populate_products
        populate_products(c)
        versions.detect(c)
        from .runtime_cache import export
        export()
        from .runtime_cache import load,topics
        data=load();topics(data['rows'])
        result={'found':found,'fetched':fetched,'failed':failed,'changed':changed,'errors':errors,
                'status':'succeeded' if failed==0 else 'partial','not_modified':unchanged,'transferred_body_bytes':transferred,'saved_body_bytes':saved}
        return result
    except Exception as exc:
        failed+=1
        errors.append({'error':f'{type(exc).__name__}: {exc}'})
        raise RefreshFailure(f'Refresh failed: {type(exc).__name__}: {exc}',dict(found=found,fetched=fetched,failed=failed,changed=changed)) from exc
    finally:
        ledger.finish_crawl(c,log,found=found,fetched=fetched,failed=failed)
        c.execute('UPDATE crawl_log SET note=? WHERE id=?',(json.dumps({'refresh_job':job_id,'errors':errors}),log))
        c.commit();c.close()


class RefreshService:
    """Schedule real refreshes without overlapping jobs or blocking HTTP handlers."""

    def __init__(self,on_ready: Callable[[],Awaitable[None]],*,worker: Callable[[int],dict] = refresh_corpus,interval: float = 86400,enabled: bool = True) -> None:
        """Use an injectable worker/interval for tests; production defaults to 24h."""
        if not 0<interval<=86400: raise ValueError('Refresh interval must be within 24 hours')
        self.on_ready=on_ready;self.worker=worker;self.interval=interval;self.enabled=enabled
        self.task=None;self.scheduler=None;self.job_id=None
        self.guard=asyncio.Lock();self.stop=asyncio.Event()
        c=ledger.connect();c.executescript(SCHEMA)
        c.execute("UPDATE refresh_jobs SET status='interrupted',finished_at=?,error='Process stopped before completion' WHERE status='running'",(ledger.now(),))
        previous=c.execute('SELECT MAX(started_at) FROM refresh_jobs').fetchone()[0]
        anchor=datetime.fromisoformat(previous) if previous else datetime.now(timezone.utc)
        self.next_run=anchor+timedelta(seconds=interval) if enabled else None
        c.commit();c.close()

    def start(self) -> None:
        """Start the 24-hour timer once, after the API index is ready."""
        if self.enabled and self.scheduler is None:
            self.scheduler=asyncio.create_task(self._schedule())

    def status(self) -> dict:
        """Read actual persisted run state, with no fabricated successful update."""
        c=ledger.connect()
        try:
            last=c.execute('SELECT * FROM refresh_jobs ORDER BY id DESC LIMIT 1').fetchone()
            successful=c.execute("SELECT MAX(finished_at) FROM refresh_jobs WHERE status='succeeded'").fetchone()[0]
            return {'enabled':self.enabled,'interval_seconds':self.interval,'active':self.task is not None and not self.task.done(),
                    'next_run_at':self.next_run.isoformat() if self.next_run else None,
                    'last_successful_refresh':successful,'last_job':dict(last) if last else None,
                    'status':last['status'] if last else 'not_yet_run'}
        finally: c.close()

    async def trigger(self,origin: str = 'manual') -> dict:
        """Start one job or return the already-running job, never enqueue duplicates."""
        async with self.guard:
            if self.task is not None and not self.task.done():
                return {'job_id':self.job_id,'status':'already_running'}
            def create():
                c=ledger.connect()
                try:
                    cur=c.execute("INSERT INTO refresh_jobs(origin,started_at,status) VALUES (?,?,'running')",(origin,ledger.now()))
                    c.commit();return cur.lastrowid
                finally: c.close()
            self.job_id=await asyncio.to_thread(create)
            self.task=asyncio.create_task(self._run(self.job_id))
            return {'job_id':self.job_id,'status':'running'}

    async def _run(self,job_id: int) -> None:
        try:
            result=await asyncio.to_thread(self.worker,job_id)
            await self.on_ready()
            error=json.dumps(result.get('errors',[])) if result.get('errors') else None
            state=result['status']
        except Exception as exc:
            result=exc.counts if isinstance(exc,RefreshFailure) else {}
            error=f'{type(exc).__name__}: {exc}';state='failed'
        def finish():
            c=ledger.connect()
            try:
                c.execute('UPDATE refresh_jobs SET finished_at=?,status=?,found=?,fetched=?,failed=?,changed=?,error=? WHERE id=?',
                          (ledger.now(),state,result.get('found'),result.get('fetched'),result.get('failed'),result.get('changed'),error,job_id))
                c.commit()
            finally:c.close()
        await asyncio.to_thread(finish)

    async def _schedule(self) -> None:
        while not self.stop.is_set():
            delay=max(0,(self.next_run-datetime.now(timezone.utc)).total_seconds())
            try: await asyncio.wait_for(self.stop.wait(),timeout=delay)
            except asyncio.TimeoutError:
                await self.trigger('scheduled')
                self.next_run=datetime.now(timezone.utc)+timedelta(seconds=self.interval)

    async def close(self) -> None:
        """Stop the timer and let any active worker finish its recorded transaction."""
        self.stop.set()
        if self.scheduler: await self.scheduler
        if self.task: await self.task
