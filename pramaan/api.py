"""Versioned asynchronous serving of resident, verbatim, row-cited evidence.

Section B composition and verification are intentionally not implemented here.
"""
from contextlib import asynccontextmanager
from collections.abc import AsyncIterator,Callable
from dataclasses import asdict
from datetime import date
import asyncio
import os
from pathlib import Path
import re
import time

from fastapi import FastAPI,HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel,Field

from . import ledger,versions
from .arbitrate import Candidate,arbitrate
from .index import model
from .retrieve import Retriever

ROOT=Path(__file__).resolve().parent.parent


class AskRequest(BaseModel):
    """A question and retrieval budget; voice language does not imply translation."""
    question: str=Field(min_length=1,max_length=2000)
    language: str=Field(default='en-IN',pattern=r'^(en-IN|hi-IN|en|hi|hinglish)$')
    k: int=Field(default=12,ge=1,le=30)


class EvidenceEngine:
    """Keep the model, both indexes and citation metadata resident between requests."""

    def __init__(self) -> None:
        """Load and warm once at startup, never from an ask handler."""
        self.retriever=Retriever()
        model()
        self.retriever.search('banking fees',k=1)
        self.chunk_count=len(self.retriever.rows)
        self.document_ids={row['id']:row['document_id'] for row in self.retriever.rows}
        self.document_routes={row['id']:row['discovered_via'] for row in self.retriever.rows}
        self.minimum_score=float(os.getenv('PRAMAAN_MIN_RRF_SCORE','0.05'))
        if not 0<=self.minimum_score<=1: raise ValueError('PRAMAAN_MIN_RRF_SCORE must be between 0 and 1')

    def answer(self, question: str, k: int = 12) -> dict:
        """Return exact source excerpts and row citations; never generate bank facts."""
        start=time.perf_counter()
        candidates=self.retriever.search_for_arbitration(question,k)
        ranked=[h for h in candidates if h.candidate_origin=='retrieval']
        best=max((h.fused_score for h in ranked),default=0.0)
        if best<self.minimum_score:
            return {'answer':'I could not find enough published evidence to answer that question.',
                    'refused':True,'mode':'extractive','citations':[],'candidates':[],
                    'arbitration':[],'best_fused_score':best,'latency_ms':(time.perf_counter()-start)*1000}
        selected=[]; seen=set()
        replacement=bool(re.search(r'replac|reissu',question,re.I))
        for hit in candidates:
            if hit.url in seen: continue
            row=hit.citation or {}
            if replacement and not re.search(r'replac|reissu',' '.join([row.get('label') or '']+[str(cell.get('column') or '')+' '+str(cell['value']) for cell in row.get('cells',[])]),re.I):
                continue
            selected.append(hit);seen.add(hit.url)
            if len(selected)==3: break
        if not selected: selected=ranked[:1]
        citations=[]
        for hit in selected:
            citations.append({'chunk_id':hit.chunk_id,'url':hit.url,'title':hit.title,
                              'section':hit.section,'effective_date':hit.effective_date,
                              'date_confidence':hit.date_confidence,'path_class':hit.path_class,
                              'extraction_confidence':hit.extraction_confidence,
                              'row':hit.citation,'quote':hit.text,
                              'section_note':None if hit.section else 'Section attribution is unavailable'})
        groups={}
        for hit in candidates:
            key=versions.version_key(hit.title)
            if key and hit.section:
                row=hit.citation or {}
                groups.setdefault((key,hit.section,row.get('label')),[]).append(hit)
        rulings=[]
        for (_,section,label),hits in groups.items():
            if len({h.url for h in hits})<2: continue
            ruling=arbitrate([Candidate(self.document_ids[h.chunk_id],h.url,date.fromisoformat(h.effective_date) if h.effective_date else None,h.date_confidence or 0.0,h.path_class,discovered_via=self.document_routes[h.chunk_id],section=section,extraction_confidence=h.extraction_confidence or 0.0) for h in hits])
            rulings.append({'section':section,'row_label':label,'winner_url':ruling.winner.url,
                            'basis':ruling.basis,'ranked_urls':[c.url for c in ruling.ranked]})
        return {'answer':'Published evidence:\n\n'+'\n\n'.join(hit.text for hit in selected),
                'refused':False,'mode':'extractive','citations':citations,
                'candidates':[asdict(hit) for hit in candidates],'arbitration':rulings,
                'best_fused_score':best,'latency_ms':(time.perf_counter()-start)*1000}


def crawl_status() -> dict:
    """Expose actual ledger state, distinguishing completion from refresh success."""
    conn=ledger.connect()
    try:
        result=ledger.crawl_status(conn)
        result['last_checked']=conn.execute('SELECT MAX(last_checked) FROM documents').fetchone()[0]
        result['last_completed_crawl']=(result['last_run'] or {}).get('finished_at')
        # The legacy helper calls any completed run successful. Do not repeat
        # that claim for a failed run; scheduled-job success is reported separately.
        result['last_successful_update']=conn.execute('SELECT MAX(finished_at) FROM crawl_log WHERE failed=0 AND found>0').fetchone()[0]
        has_errors=conn.execute("SELECT 1 FROM sqlite_master WHERE name='refresh_extraction_errors'").fetchone()
        result['extraction_failures']=[dict(row) for row in conn.execute('SELECT d.url,e.error FROM refresh_extraction_errors e JOIN documents d ON d.id=e.document_id')] if has_errors else []
        return result
    finally:
        conn.close()


def conflict_queue() -> dict:
    """Return real detected version families and persisted conflict records."""
    conn=ledger.connect()
    try:
        return {'families':versions.detect(conn,write=False),
                'queue':[dict(row) for row in conn.execute('SELECT * FROM conflicts ORDER BY detected_at DESC,id DESC')]}
    finally:
        conn.close()


def create_app(engine_factory: Callable[[],EvidenceEngine] = EvidenceEngine) -> FastAPI:
    """Create the API; dependency injection keeps tests independent of model loading."""
    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        app.state.engine=await asyncio.to_thread(engine_factory)
        app.state.startup_loads=1
        app.state.started=time.monotonic()
        app.state.requests=asyncio.Semaphore(4)
        from .refresh import RefreshService
        async def reload_index() -> None:
            engine=await asyncio.to_thread(engine_factory)
            app.state.engine=engine
        app.state.refresh_service=RefreshService(reload_index,enabled=os.getenv('PRAMAAN_SCHEDULE_REFRESH','1')!='0',interval=float(os.getenv('PRAMAAN_REFRESH_SECONDS','86400')))
        app.state.refresh_service.start()
        yield
        if app.state.refresh_service is not None:
            await app.state.refresh_service.close()
    app=FastAPI(title='AU Pramaan API',version='1.0.0',lifespan=lifespan)
    app.add_middleware(CORSMiddleware,allow_origins=os.getenv('PRAMAAN_ALLOWED_ORIGINS','*').split(','),allow_methods=['GET','POST'],allow_headers=['Content-Type'],allow_credentials=False)

    @app.get('/v1/health')
    async def health() -> dict:
        """Report readiness and the resident startup-load count."""
        return {'status':'ok','ready':True,'chunk_count':app.state.engine.chunk_count,
                'startup_index_loads':app.state.startup_loads,'uptime_seconds':time.monotonic()-app.state.started}

    @app.post('/v1/ask')
    async def ask(request: AskRequest) -> dict:
        """Answer from cached evidence without blocking the event loop."""
        if not request.question.strip(): raise HTTPException(422,'Question cannot be whitespace')
        async with app.state.requests:
            engine=app.state.engine
            result=await asyncio.to_thread(engine.answer,request.question,request.k)
        result['input_language']=request.language
        return result

    @app.get('/v1/crawl/status')
    async def status() -> dict:
        """Read real crawl timestamps, failure details and scheduler state."""
        result=await asyncio.to_thread(crawl_status)
        service=app.state.refresh_service
        result['refresh']=await asyncio.to_thread(service.status) if service else {'status':'not_configured'}
        return result

    @app.post('/v1/refresh',status_code=202)
    async def refresh() -> dict:
        """Start a non-overlapping refresh job; no fake completion response."""
        service=app.state.refresh_service
        if service is None: raise HTTPException(503,'Refresh service is not configured')
        return await service.trigger('manual')

    @app.get('/v1/conflicts')
    async def conflicts() -> dict:
        """Expose version arbitration evidence without hiding older documents."""
        return await asyncio.to_thread(conflict_queue)

    @app.get('/')
    async def demo() -> FileResponse:
        """Serve the widget demo host."""
        path=ROOT/'web'/'index.html'
        if not path.exists(): raise HTTPException(503,'Demo host is not installed')
        return FileResponse(path)

    @app.get('/admin')
    async def admin() -> FileResponse:
        """Serve the crawl and conflict admin view."""
        path=ROOT/'web'/'admin.html'
        if not path.exists(): raise HTTPException(503,'Admin page is not installed')
        return FileResponse(path)

    app.mount('/web',StaticFiles(directory=ROOT/'web'),name='web')
    return app


app=create_app()
