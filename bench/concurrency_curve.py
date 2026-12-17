"""Twenty genuinely concurrent HTTP requests with barrier and latency distributions."""
import concurrent.futures,json,threading,time
from collections import Counter
from pathlib import Path
import httpx,numpy as np


def measure(size: int) -> dict:
    barrier=threading.Barrier(size)
    def request(i):
        # Construct clients before the barrier so TLS/context setup cannot stagger arrivals.
        with httpx.Client(base_url='http://127.0.0.1:8000',timeout=90,trust_env=False) as client:
            barrier.wait(timeout=30);clock=time.perf_counter()
            try:
                response=client.post('/v1/ask',json={'question':'minimum balance for savings account'})
                elapsed=(time.perf_counter()-clock)*1000;response.raise_for_status();data=response.json()
                partial=bool(data.get('citations')) and not data.get('verified',False)
                return {'request':i,'latency_ms':elapsed,'http_status':response.status_code,'status':data['status'],'verified':data.get('verified',False),'complete':data.get('complete',data.get('verified',False)),'partial_answer':partial}
            except Exception as exc:return {'request':i,'latency_ms':(time.perf_counter()-clock)*1000,'status':'transport_error','error':type(exc).__name__,'partial_answer':False}
    with concurrent.futures.ThreadPoolExecutor(max_workers=size) as pool:results=list(pool.map(request,range(size)))
    completed=[r for r in results if r['status'] in ('answered','clarify','escalated') and r.get('verified')]
    degraded=[r for r in results if r['status'] in ('queue_full','timeout','unavailable')]
    failures=[r for r in results if r not in completed and r not in degraded]
    def quantiles(rows):return {'p50_ms':float(np.percentile([r['latency_ms'] for r in rows],50)),'p95_ms':float(np.percentile([r['latency_ms'] for r in rows],95))} if rows else None
    report={'requests':size,'encoder':'warm; same resident API','all_requests':quantiles(results),'completed_answers':quantiles(completed),'gracefully_degraded':quantiles(degraded),'counts':dict(Counter(r['status'] for r in results)),'unexpected_failures':failures,'partial_answers':sum(r['partial_answer'] for r in results),'results':results}
    assert not failures and report['partial_answers']==0
    return report


def main() -> None:
    reports=[]
    for size in (5,10,20,40):
        report=measure(size);reports.append(report)
        print(json.dumps({k:v for k,v in report.items() if k!='results'}),flush=True)
    Path('bench/results/concurrency_curve.json').write_text(json.dumps(reports,indent=2),encoding='utf-8')


if __name__=='__main__':main()
