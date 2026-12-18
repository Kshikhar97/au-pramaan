"""Run public question sets through the API and persist one ledger row per answer."""
import argparse
from datetime import datetime,timezone
import json
from pathlib import Path
import time
import httpx
import yaml
from pramaan import ledger,guard

ROOT=Path(__file__).resolve().parent


def run(questions: list[dict],base_url: str,output: Path,*,db: Path | None = None,wait_for_ready: bool = True) -> dict:
    """Record API outcomes; preserve verifier results only when actually measured."""
    conn=ledger.connect(db) if db else ledger.connect()
    results=[]

    def await_ready(client,limit=180.0)->None:
        """Block until the encoder has warmed, so no question is wasted on it.

        The API serves HTTP before the encoder is loaded and answers
        'warming_up' for 16 to 31 seconds afterwards. A run started immediately
        scores that whole window as failures and reports a number about the
        harness rather than the system.
        """
        deadline=time.perf_counter()+limit
        while time.perf_counter()<deadline:
            try:
                response=client.get('/v1/health',timeout=10)
            except httpx.HTTPError:
                time.sleep(2.0);continue
            if response.status_code==404:return  # no health endpoint: nothing to wait for
            try:
                health=response.json()
            except ValueError:
                return  # not a health-reporting service; do not block on it
            if health.get('encoder_error'):raise RuntimeError(f"encoder failed: {health['encoder_error']}")
            if health.get('encoder_ready') and health.get('ready'):return
            time.sleep(2.0)
        raise RuntimeError(f'encoder not ready after {limit:.0f}s; refusing to run a benchmark against a cold service')

    # A question with `follows` continues its predecessor's conversation, so the
    # session issued for the first turn is threaded through the chain. Without
    # this, multi-turn questions are sent as isolated turns and the category
    # UC1 requires cannot be measured at all.
    sessions: dict[str,str] = {}
    try:
        with httpx.Client(base_url=base_url.rstrip('/'),timeout=120) as client:
            if wait_for_ready:await_ready(client)
            for question in questions:
                started=ledger.now();clock=time.perf_counter();payload=None;error=None
                body={'question':question['question'],'language':question.get('language','en-IN')}
                if question.get('follows'):
                    prior=sessions.get(str(question['follows']))
                    if prior:body['session_id']=prior
                    else:error='Chain broken: no session recorded for '+str(question['follows'])
                try:
                    if error:raise ValueError(error)
                    response=client.post('/v1/ask',json=body)
                    response.raise_for_status();payload=response.json()
                    if not isinstance(payload.get('answer'),str) or not isinstance(payload.get('citations'),list):
                        raise ValueError('API did not return an answer and citation list')
                except (httpx.HTTPError,ValueError) as exc:
                    error=f'{type(exc).__name__}: {exc}'
                elapsed=round((time.perf_counter()-clock)*1000)
                if payload and payload.get('session_id'):
                    sessions[str(question['id'])]=payload['session_id']
                # A failed request is still a recorded attempt, with no invented answer.
                answer=guard.redact(payload.get('answer')) if payload and error is None else None
                citations=payload.get('citations') if payload and error is None else []
                with conn:
                    verified=payload.get('verified') if payload and payload.get('verification_attempts',0)>0 else None
                    cur=conn.execute('INSERT INTO runs(started_at,question_id,language,answer,citations,verified,latency_ms) VALUES (?,?,?,?,?,?,?)',
                                     (started,str(question['id']),question.get('language','en-IN'),answer,guard.redact(json.dumps(citations,ensure_ascii=False)),verified,elapsed))
                safe_question=guard.sanitize(question)
                if payload is not None:payload=guard.sanitize(payload)
                result={'run_id':cur.lastrowid,'question':safe_question,'started_at':started,'latency_ms':elapsed,'error':error,'response':payload}
                results.append(result)
                print(json.dumps({'id':question['id'],'run_id':cur.lastrowid,'latency_ms':elapsed,'refused':payload.get('refused') if payload else None,'citations':len(citations),'error':error}),flush=True)
    finally: conn.close()
    report={'started_at':results[0]['started_at'] if results else None,'base_url':base_url,'count':len(results),'errors':sum(r['error'] is not None for r in results),'results':results}
    output.parent.mkdir(parents=True,exist_ok=True)
    output.write_text(json.dumps(report,indent=2,ensure_ascii=False),encoding='utf-8')
    return report


def main() -> None:
    """Load a YAML question set and emit a timestamped JSON benchmark report."""
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--base-url',default='http://127.0.0.1:8000')
    parser.add_argument('--questions',type=Path,default=ROOT/'benchmark.yaml')
    parser.add_argument('--output',type=Path)
    args=parser.parse_args()
    questions=yaml.safe_load(args.questions.read_text(encoding='utf-8'))
    if not isinstance(questions,list) or not questions or any(not isinstance(q,dict) or not q.get('id') or not q.get('question') for q in questions):
        raise ValueError('Questions must be a nonempty YAML list of id/question/language records')
    output=args.output or ROOT/'results'/f"{datetime.now(timezone.utc):%Y%m%dT%H%M%SZ}.json"
    report=run(questions,args.base_url,output)
    print(f"Recorded {report['count']} runs, {report['errors']} errors; report: {output}")
    if report['errors']: raise SystemExit(1)


if __name__=='__main__': main()
