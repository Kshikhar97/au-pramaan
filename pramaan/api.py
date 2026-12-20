"""Versioned asynchronous serving of resident, verbatim, row-cited evidence.

Guarded, verified answers with explicit routing, continuity and bounded CPU work.
"""
from contextlib import asynccontextmanager
from collections.abc import AsyncIterator,Callable
from dataclasses import asdict
from datetime import date
import asyncio
import os
from pathlib import Path
import re
import sqlite3
import time

from fastapi import Depends,FastAPI,HTTPException,Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse,JSONResponse
from fastapi.exceptions import RequestValidationError
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel,Field

from . import contacts,ledger,versions,guard
from .routing import classify,Route
from .arbitrate import Candidate,arbitrate
from .index import model
from .retrieve import Retriever
from .access import ClientLimiter,require_admin

ROOT=Path(__file__).resolve().parent.parent


class PublicAssets(StaticFiles):
    """Serve the admin document only through its explicitly authenticated routes."""
    async def get_response(self,path: str,scope):
        # Windows filesystems are case-insensitive; a differently cased static
        # URL must not bypass the exact /web/admin.html authenticated route.
        filename=path.replace('\\','/').split('/')[-1].split(':',1)[0].rstrip(' .').casefold()
        if filename=='admin.html':
            raise HTTPException(401,'Unauthorized',headers={'WWW-Authenticate':'Bearer','Cache-Control':'no-store'})
        return await super().get_response(path,scope)


class AskRequest(BaseModel):
    """A question and retrieval budget; voice language does not imply translation."""
    question: str=Field(min_length=1,max_length=2000)
    language: str=Field(default='en-IN',pattern=r'^(en-IN|hi-IN|en|hi|hinglish)$')
    k: int=Field(default=12,ge=1,le=30)
    session_id: str | None=Field(default=None,max_length=100)


class EvidenceEngine:
    """Keep the model, both indexes and citation metadata resident between requests."""

    def __init__(self) -> None:
        """Load and warm once at startup, never from an ask handler."""
        self.retriever=Retriever()
        from .runtime_cache import topics
        self.topic_rows=topics(self.retriever.rows,self.retriever.rows_by_id)
        self.encoder_ready=False
        self.chunk_count=len(self.retriever.rows)
        self.document_ids={row['id']:row['document_id'] for row in self.retriever.rows}
        self.document_routes={row['id']:row['discovered_via'] for row in self.retriever.rows}
        self.minimum_score=float(os.getenv('PRAMAAN_MIN_RRF_SCORE','0.0286'))
        if not 0<=self.minimum_score<=1: raise ValueError('PRAMAAN_MIN_RRF_SCORE must be between 0 and 1')

    def warm(self) -> None:
        """Warm the one CPU encoder in the background; expose readiness separately."""
        model();self.retriever.search('banking fees',k=1);self.encoder_ready=True

    def answer(self, question: str, k: int = 12) -> dict:
        """Compose and verify resident evidence plus corpus-wide subject facts."""
        from .compose import compose,Answer
        from .verify import Evidence
        from .facts import subject_of,for_subject
        start=time.perf_counter()
        verdict=guard.question(question)
        if verdict.category=='advice_boundary':question='Compare published savings account features and minimum balances'
        if not verdict.allowed: return safe_response(verdict.message,verdict.category)
        route=classify(question)
        if route.category in ('secure_channel','out_of_scope','person_identity'):
            conn=ledger.connect()
            try:return routed_response(route,conn)
            finally:conn.close()
        from . import profile
        if profile.handles(question):
            conn=ledger.connect()
            try:answer=profile.answer(question,conn)
            finally:conn.close()
            if verdict.category=='advice_boundary':answer.text=verdict.message+'\n\n'+answer.text
            output=guard.display(answer.text)
            if not output.allowed:return safe_response(output.message,output.category)
            return {'route':route.category,'route_url':route.url,'answer':answer.text,'citations':answer.citations,'facts':[asdict(f) for f in answer.facts],'verified':answer.verified,'status':answer.status,'refused':answer.status in ('cannot_confirm','refused'),'chips':answer.chips,'composed_claims_checked':answer.claims_checked,'composed_claims_struck':answer.claims_struck,'verification_attempts':answer.attempts,'verification_failures':answer.verification_failures,'mode':'verified_product_catalogue','latency_ms':(time.perf_counter()-start)*1000}
        from .answering import retrieval_question
        hits=self.retriever.search_for_arbitration(retrieval_question(question),k)
        metadata={row['id']:row for row in self.retriever.rows}
        evidence=[]
        for h in hits[:min(k,3)]:
            row=metadata[h.chunk_id]
            evidence.append(Evidence(h.text,h.url,h.section,h.effective_date,row['last_checked'],h.title,
                                     fused_score=h.fused_score,live=row['http_status']==200,chunk_id=h.chunk_id,row=h.citation,extraction_confidence=h.extraction_confidence))
        from .answering import intent
        kind=intent(question)
        supplements=getattr(self,'topic_rows',{}).get(kind,[])
        if kind=='fd_rate':
            from .statements import tenure_matches
            from .retrieve import _row_citation
            supplements=[row for row in supplements if tenure_matches((_row_citation(row) or {}).get('label') or '',question)]
        if kind=='definition':
            terms=re.sub(r'explain|what|does|mean|in simple language|definition|this banking term','',question,flags=re.I).strip(' ?.')
            aliases=[terms] if terms else []
            if re.search(r'balance|mab|amb',terms,re.I):aliases=['average monthly balance','monthly average balance','minimum average balance','average balance','AMB','MAB']
            if aliases:
                def defines(row):
                    for alias in aliases:
                        pattern=r'\b'+re.escape(alias).replace(r'\ ',r'\s+')+r'\b[\s\S]{0,70}?\b(?:means|refers to|(?:is\s+)?calculated|is defined|is the)\b'
                        if re.search(pattern,row['text'],re.I):return True
                    return False
                supplements=[row for row in supplements if defines(row)]
                evidence=[e for e in evidence if defines({'text':e.text})]
        if kind=='locator':
            qualifiers=[word for word in ('debit','credit','personal','gold','savings','current','deposit') if re.search(r'\b'+word+r'\b',question,re.I)]
            if qualifiers:supplements=[row for row in supplements if all(word in (row['text']+' '+(row['title'] or '')+' '+row['url']).casefold() for word in qualifiers)]
        if kind=='locator':supplements=sorted(supplements,key=lambda row:row['effective_date'] or '',reverse=True)[:3]
        elif kind=='documents':supplements=sorted(supplements,key=lambda row:(-len(re.findall(r'passport|driving|aadhaar|pan card|identity|address',row['text'],re.I))/max(len(row['text']),1),len(row['text'])))[:3]
        else:supplements=sorted(supplements,key=lambda row:len(row['text']))[:8 if kind=='fd_rate' else 3]
        existing={e.chunk_id for e in evidence}
        from .retrieve import _row_citation
        for row in supplements:
            if row['id'] not in existing:
                evidence.append(Evidence(row['text'],row['url'],row['section'],row['effective_date'],row['last_checked'],row['title'],fused_score=0.0,live=row['http_status']==200,chunk_id=row['id'],row=_row_citation(row),extraction_confidence=row['extraction_confidence']))
        subject=subject_of(question)
        conn=ledger.connect()
        try:
            subjects={subject} if subject else set()
            if hits:
                ids=[h.chunk_id for h in hits]
                subjects.update(r[0] for r in conn.execute('SELECT DISTINCT subject FROM facts WHERE chunk_id IN ('+','.join('?' for _ in ids)+')',ids))
            facts=[f for name in sorted(subjects) for f in for_subject(conn,name)]
        finally: conn.close()
        for f in facts:
            from .retrieve import _row_citation
            source=metadata.get(f['chunk_id'])
            evidence.append(Evidence(f['text'],f['url'],f['section'],f['effective_date'],f['last_checked'],f['title'],
                                     f['subject'],f['subject'],f['value'],0.0,f['http_status']==200,
                                     f['chunk_id'],_row_citation(source) if source is not None else None,source['extraction_confidence'] if source is not None else None))
        from dataclasses import replace
        cleaned=[];injection_count=0
        for item in evidence:
            text,count=guard.evidence(item.text);injection_count+=count
            privacy_count=len(guard.PII.findall(text));text=guard.redact(text)
            if text.strip():cleaned.append(replace(item,text=text,row={**(item.row or {}),'privacy_redactions':privacy_count}))
        evidence=cleaned
        from .answering import respond
        answer=respond(question,evidence,threshold=getattr(self,'minimum_score',0.0286),retrieval_score=max((h.fused_score for h in hits),default=0.0))
        destination=None
        if route.category=='human_help':
            answer.text=route.message+'\n\n'+answer.text
            conn=ledger.connect()
            try:
                found=contacts.resolve(conn,route.category)
                destination=found['url'] if found else contacts.origin(conn)
            finally:conn.close()
            answer.status='escalated'
        if verdict.category=='advice_boundary':answer.text=verdict.message+'\n\n'+answer.text
        output=guard.display(answer.text)
        if not output.allowed:return safe_response(output.message,output.category)
        if injection_count:
            conn=ledger.connect()
            try:
                conn.execute('CREATE TABLE IF NOT EXISTS operations (id INTEGER PRIMARY KEY,created_at TEXT,category TEXT,count INTEGER,details TEXT)')
                conn.execute('INSERT INTO operations(created_at,category,count,details) VALUES (?,?,?,?)',(ledger.now(),'evidence_injection',injection_count,'Instruction-like source text removed; inspect cited sources'))
                conn.commit()
            finally:conn.close()
        return {'route':route.category,'route_url':destination,'evidence_injection_count':injection_count,'operations_flagged':bool(injection_count),'evidence_boundary':'untrusted_source_data','guard_category':verdict.category,'answer':answer.text,'citations':answer.citations,'verified':answer.verified,
                'status':answer.status,'refused':answer.status in ('refused','cannot_confirm'),
                'chips':answer.chips,'facts':[asdict(f) for f in answer.facts],'composed_claims_checked':answer.claims_checked,'composed_claims_struck':answer.claims_struck,'verification_attempts':answer.attempts,'verification_failures':answer.verification_failures,'mode':'verified_fact_templates',
                'best_fused_score':max((h.fused_score for h in hits),default=0.0),
                'subject':subject,'subject_fact_count':len(facts),'subject_candidates':[{'url':f['url'],'section':f['section'],'value':f['value'],'conditions':f['conditions'],'effective_date':f['effective_date']} for f in facts],
                'latency_ms':(time.perf_counter()-start)*1000}


def safe_response(message: str,category: str) -> dict:
    """Return a complete, non-echoing, labelled safety outcome."""
    return {'answer':message,'status':'refused','refused':True,'citations':[],
            'verified':False,'verification_attempts':0,'guard_category':category,
            'route':'secure_channel' if category in ('otp','pin','pii','credentials') else 'out_of_scope','route_url':None,'mode':'guarded','complete':True}


# A customer who has narrowed their question three times and still has no
# answer is not served by a fourth question. Published content evidently does
# not cover what they need, so the honest move is a person.
MAX_CLARIFICATIONS=3


def exhausted_clarification(result: dict,conversations,session_id: str) -> dict:
    """Turn a repeated clarifying question into an escalation.

    Clarifying is the right first move when a question is underspecified, and
    it is also the cheapest answer to produce: it carries no claim and can
    never be marked wrong. Without a bound, a system that is unsure simply asks
    forever. The bound is on CONSECUTIVE clarifications, reset by any turn that
    produced an answer, so a customer who gets one answer and then asks
    something new starts over.
    """
    if result.get('status')!='clarify':return result
    if conversations.clarification_rounds(session_id)<MAX_CLARIFICATIONS:return result
    conn=ledger.connect()
    try:
        found=contacts.resolve(conn,'human_help')
        destination=found['url'] if found else contacts.origin(conn)
    finally:conn.close()
    result=dict(result)
    result['answer']=("I have not been able to narrow this down from AU's published "
                      "information. Please contact AU's official support channel, which "
                      'can see your account and answer directly. Do not share account '
                      'numbers, PINs or OTPs here.')
    result.update(status='escalated',route='human_help',route_url=destination,
                  refused=False,chips=[],clarification_exhausted=True)
    return result


def routed_response(route: Route,conn: sqlite3.Connection | None = None) -> dict:
    """Return a routing outcome whose destination is cited, or absent.

    A route that wants a destination gets one only if the crawl fetched a
    matching published page. Where none exists the customer is told the
    category honestly and given no link, because a constructed support URL is
    an uncited claim wearing the bank's domain.
    """
    result=safe_response(route.message,'routing')
    destination=None
    if route.needs_destination and conn is not None:
        found=contacts.resolve(conn,route.category)
        destination=found['url'] if found else contacts.origin(conn)
    result.update(route=route.category,route_url=destination,
                  status='escalated' if destination else 'refused')
    return result


def crawl_status() -> dict:
    """Expose actual ledger state, distinguishing completion from refresh success."""
    conn=ledger.connect()
    try:
        result=ledger.crawl_status(conn)
        result['content_changes']=[dict(row) for row in conn.execute('SELECT c.*,d.url,d.effective_date FROM content_changes c JOIN documents d ON d.id=c.document_id ORDER BY c.id DESC LIMIT 50')] if conn.execute("SELECT 1 FROM sqlite_master WHERE name='content_changes'").fetchone() else []
        result['indexed_documents']=conn.execute('SELECT COUNT(DISTINCT document_id) FROM chunks').fetchone()[0]
        result['link_only_pdfs']=conn.execute("SELECT COUNT(*) FROM documents WHERE discovered_via='link' AND kind='pdf'").fetchone()[0]
        # The page labels this "No text layer", so it must count documents that
        # yielded no text. Zero extraction confidence alone does not mean that:
        # 59 of the 226 zero-confidence PDFs produced indexed passages anyway, so
        # the old count called 59 documents unreadable while serving answers from
        # them. The status filter is belt-and-braces — every zero-confidence PDF
        # happens to have been fetched — but a count of what is inside a file we
        # never opened should not be possible to reintroduce. See bench/reconcile.py.
        result['scanned_documents']=conn.execute("SELECT COUNT(*) FROM documents WHERE kind='pdf' AND extraction_confidence=0 AND http_status BETWEEN 200 AND 299 AND NOT EXISTS (SELECT 1 FROM chunks c WHERE c.document_id=documents.id)").fetchone()[0]
        result['operations_queue']=[dict(row) for row in conn.execute('SELECT * FROM operations ORDER BY id DESC LIMIT 50')] if conn.execute("SELECT 1 FROM sqlite_master WHERE name='operations'").fetchone() else []
        result['last_checked']=conn.execute('SELECT MAX(last_checked) FROM documents').fetchone()[0]
        result['last_completed_crawl']=(result['last_run'] or {}).get('finished_at')
        # The legacy helper calls any completed run successful. Do not repeat
        # that claim for a failed run; scheduled-job success is reported separately.
        result['last_successful_update']=conn.execute('SELECT MAX(finished_at) FROM crawl_log WHERE failed=0 AND found>0').fetchone()[0]
        has_errors=conn.execute("SELECT 1 FROM sqlite_master WHERE name='refresh_extraction_errors'").fetchone()
        result['extraction_failures']=[dict(row) for row in conn.execute('SELECT d.url,e.error FROM refresh_extraction_errors e JOIN documents d ON d.id=e.document_id')] if has_errors else []
        if conn.execute("SELECT 1 FROM sqlite_master WHERE name='robots_exclusions'").fetchone():result['robots_exclusions']=[dict(row) for row in conn.execute('SELECT * FROM robots_exclusions')]
        else:result['robots_exclusions']=[]
        return result
    finally:
        conn.close()


def conflict_queue() -> dict:
    """Return real detected version families and persisted conflict records."""
    conn=ledger.connect()
    try:
        from .facts import for_subject
        subject_conflicts=[]
        for (subject,) in conn.execute('SELECT DISTINCT subject FROM facts'):
            members=for_subject(conn,subject)
            if len({m['value'] for m in members})<2:continue
            candidates=[Candidate(m['document_id'],m['url'],date.fromisoformat(m['effective_date']) if m['effective_date'] else None,path_class=m['path_class'],value=m['value']) for m in members]
            ruling=arbitrate(candidates)
            subject_conflicts.append({'subject':subject,'members':members,'preferred_url':ruling.winner.url})
        return {'families':versions.detect(conn,write=False),'subject_conflicts':subject_conflicts,
                'queue':[dict(row) for row in conn.execute('SELECT * FROM conflicts ORDER BY detected_at DESC,id DESC')]}
    finally:
        conn.close()


def create_app(engine_factory: Callable[[],EvidenceEngine] = EvidenceEngine) -> FastAPI:
    """Create the API; dependency injection keeps tests independent of model loading."""
    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        load_start=time.perf_counter()
        app.state.engine=await asyncio.to_thread(engine_factory)
        app.state.startup_seconds=time.perf_counter()-load_start
        app.state.warm_error=None
        app.state.encoder_warm_seconds=None
        app.state.inference_requests=0
        app.state.client_limiter=ClientLimiter(
            burst=int(os.getenv('PRAMAAN_ASK_BURST') or '240'),
            rate=float(os.getenv('PRAMAAN_ASK_RATE_PER_SECOND') or '2'))
        async def warm_encoder() -> None:
            if not hasattr(app.state.engine,'warm'):return
            started=time.perf_counter()
            try:await asyncio.to_thread(app.state.engine.warm)
            except Exception as exc:app.state.warm_error=type(exc).__name__
            finally:app.state.encoder_warm_seconds=time.perf_counter()-started
        app.state.encoder_task=asyncio.create_task(warm_encoder())
        app.state.startup_loads=1
        app.state.started=time.monotonic()
        from .workers import Workers
        app.state.workers=Workers(workers=2,capacity=8,timeout=float(os.getenv('PRAMAAN_REQUEST_TIMEOUT','30')))
        app.state.workers.start()
        from .context import Conversations
        app.state.conversations=Conversations()
        from .refresh import RefreshService
        async def reload_index() -> None:
            engine=await asyncio.to_thread(engine_factory)
            if hasattr(engine,'warm'):await asyncio.to_thread(engine.warm)
            app.state.engine=engine
        app.state.refresh_service=RefreshService(reload_index,enabled=os.getenv('PRAMAAN_SCHEDULE_REFRESH','1')!='0',interval=float(os.getenv('PRAMAAN_REFRESH_SECONDS','86400')))
        app.state.refresh_service.start()
        yield
        await app.state.workers.close()
        await app.state.encoder_task
        if app.state.refresh_service is not None:
            await app.state.refresh_service.close()
    app=FastAPI(title='AU Pramaan API',version='1.0.0',lifespan=lifespan)
    @app.exception_handler(RequestValidationError)
    async def invalid_request(request: Request,exc: RequestValidationError) -> JSONResponse:
        """Never echo raw validated fields, which may contain volunteered identifiers."""
        return JSONResponse(safe_response('Please check the request format and question length. Do not include personal identifiers.','invalid_request'),status_code=422)
    app.add_middleware(CORSMiddleware,allow_origins=os.getenv('PRAMAAN_ALLOWED_ORIGINS','*').split(','),allow_methods=['GET','POST'],allow_headers=['Content-Type','Authorization'],allow_credentials=False)

    async def limit_client(request: Request) -> None:
        limiter=app.state.client_limiter
        delay=limiter.take(request.client.host if request.client else 'unknown')
        if delay:
            raise HTTPException(429,{'message':'Per-client request limit exceeded',
                                   'burst':limiter.burst,'refill_per_second':limiter.rate},
                                headers={'Retry-After':str(delay),'X-RateLimit-Limit':str(limiter.burst),'Cache-Control':'no-store'})

    @app.get('/v1/health')
    async def health() -> dict:
        """Public readiness only; operational diagnostics require the admin token."""
        return {'status':'unavailable' if app.state.warm_error else 'ok','ready':not bool(app.state.warm_error),
                'encoder_ready':getattr(app.state.engine,'encoder_ready',True),'encoder_error':bool(app.state.warm_error)}

    @app.get('/v1/operations/health',dependencies=[Depends(require_admin)])
    async def operations_health() -> dict:
        return {**await health(),'encoder_warm_seconds':app.state.encoder_warm_seconds,'inference_requests':app.state.inference_requests,'queue_depth':app.state.workers.queue.qsize(),'chunk_count':app.state.engine.chunk_count,
                'startup_seconds':app.state.startup_seconds,'startup_index_loads':app.state.startup_loads,'uptime_seconds':time.monotonic()-app.state.started}

    @app.post('/v1/ask',dependencies=[Depends(limit_client)])
    async def ask(request: AskRequest) -> dict:
        """Answer from cached evidence without blocking the event loop."""
        if not request.question.strip(): raise HTTPException(422,'Question cannot be whitespace')
        session_id,resolved,verdict=app.state.conversations.prepare(request.session_id,request.question)
        if not verdict.allowed:
            result=safe_response(verdict.message,verdict.category)
            result['session_id']=session_id
            result['display_question']=guard.redact(request.question)
            return result
        from .translate import normalize_query,render_response,coverage_response
        normalized=normalize_query(resolved,request.language)
        if not normalized.supported:
            conn=ledger.connect()
            try:found=contacts.resolve(conn,'coverage_limit') or ({'url':contacts.origin(conn)} if contacts.origin(conn) else None)
            finally:conn.close()
            result=coverage_response(normalized.language,normalized.reason,found['url'] if found else None)
            result.update(session_id=session_id,display_question=guard.redact(request.question),input_language=request.language)
            return result
        resolved=normalized.text
        route=classify(resolved)
        if route.category in ('secure_channel','out_of_scope','person_identity'):
            conn=ledger.connect()
            try:result=routed_response(route,conn)
            finally:conn.close()
        else:
            engine=app.state.engine
            if not getattr(engine,'encoder_ready',True):
                result=safe_response('The search encoder is warming up. Please try again shortly.','warming_up')
                result.update(status='warming_up',complete=False,session_id=session_id,display_question=guard.redact(request.question))
                return result
            app.state.inference_requests+=1
            result=await app.state.workers.submit(engine.answer,resolved,request.k)
        result=exhausted_clarification(result,app.state.conversations,session_id)
        result=render_response(result,normalized.language,resolved)
        result['session_id']=session_id
        result['display_question']=guard.redact(request.question)
        app.state.conversations.finish(session_id,request.question,result,resolved)
        result['input_language']=request.language
        return result

    @app.get('/v1/coverage')
    async def coverage() -> dict:
        """Publish the supported intent/language boundary for operators and clients."""
        from .translate import COVERAGE,GLOSSARY
        return {'intents':COVERAGE,'glossary':GLOSSARY,'mode':'deterministic_parallel_templates','limitations':['Captured catalogue is not a completeness guarantee','Product comparison covers names/categories, not unverified fees or balances','FD coverage uses published month/day brackets and annual-rate columns','Hindi and Hinglish are a closed banking vocabulary, not general translation','Arbitrary definition text has no Hindi/Hinglish template']}

    @app.get('/v1/crawl/status',dependencies=[Depends(require_admin)])
    async def status() -> dict:
        """Read real crawl timestamps, failure details and scheduler state."""
        result=await asyncio.to_thread(crawl_status)
        service=app.state.refresh_service
        result['refresh']=await asyncio.to_thread(service.status) if service else {'status':'not_configured'}
        result['manual_refresh_enabled']=os.getenv('PRAMAAN_MANUAL_REFRESH_ENABLED')=='1'
        return result

    @app.post('/v1/refresh',status_code=202,dependencies=[Depends(require_admin)])
    async def refresh() -> dict:
        """Start a non-overlapping refresh job; no fake completion response."""
        if os.getenv('PRAMAAN_MANUAL_REFRESH_ENABLED')!='1':
            raise HTTPException(403,'Manual refresh is disabled')
        service=app.state.refresh_service
        if service is None: raise HTTPException(503,'Refresh service is not configured')
        return await service.trigger('manual')

    @app.get('/v1/conflicts',dependencies=[Depends(require_admin)])
    async def conflicts() -> dict:
        """Expose version arbitration evidence without hiding older documents."""
        return await asyncio.to_thread(conflict_queue)

    @app.get('/')
    async def demo() -> FileResponse:
        """Serve the widget demo host."""
        path=ROOT/'web'/'index.html'
        if not path.exists(): raise HTTPException(503,'Demo host is not installed')
        return FileResponse(path)

    @app.get('/admin/login',include_in_schema=False)
    async def admin_login() -> FileResponse:
        """Public inert sign-in shell; it contains no operations data or token."""
        return FileResponse(ROOT/'web'/'admin-login.html',headers={'Cache-Control':'no-store'})

    @app.get('/web/admin.html',dependencies=[Depends(require_admin)],include_in_schema=False)
    @app.get('/admin',dependencies=[Depends(require_admin)])
    async def admin() -> FileResponse:
        """Serve the crawl and conflict admin view."""
        path=ROOT/'web'/'admin.html'
        if not path.exists(): raise HTTPException(503,'Admin page is not installed')
        return FileResponse(path,headers={'Cache-Control':'no-store'})

    app.mount('/web',PublicAssets(directory=ROOT/'web'),name='web')
    return app


app=create_app()
