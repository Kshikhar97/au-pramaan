"""Measure live Phase 1 through HTTP, keeping clarifications separate from verification."""
import argparse,json,time
from pathlib import Path
import httpx

QUERIES=[
 'Which savings account is suitable for me?',
 'What documents are required to open an account?',
 'Compare two relevant AU Bank products.',
 'Where can I find the latest schedule of charges?',
 'I am unable to complete a process. What should I do next?',
 'Explain this banking term in simple language.',
 'what does it cost to replace my debit card',
 'What documents are required to open a savings account?',
 'Explain minimum average balance in simple language.',
 'What replacement fees do the published debit card documents state?',
]


def main() -> None:
    """Wait for startup, record real API results, and test rank-independent conflicts."""
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--base-url',default='http://127.0.0.1:8000')
    parser.add_argument('--output',type=Path,default=Path('bench/results/phase1_live.json'))
    args=parser.parse_args()
    with httpx.Client(base_url=args.base_url,timeout=600) as c:
        deadline=time.monotonic()+900
        while True:
            try:
                response=c.get('/v1/health');response.raise_for_status();break
            except httpx.HTTPError:
                if time.monotonic()>deadline: raise
                time.sleep(5)
        health=response.json();print(json.dumps(health),flush=True)
        results=[]
        for question in QUERIES:
            clock=time.perf_counter();response=c.post('/v1/ask',json={'question':question});response.raise_for_status()
            result={'question':question,'http_seconds':time.perf_counter()-clock,'response':response.json()}
            results.append(result);print(json.dumps({'question':question,'status':result['response']['status'],'attempts':result['response']['verification_attempts'],'http_seconds':result['http_seconds']}),flush=True)
        counts={'blocked':0,'first_attempt':0,'after_retry':0,'clarifications':0,'score_refusals':0}
        for result in results[:6]:
            answer=result['response'];status=answer['status']
            if status=='cannot_confirm':counts['blocked']+=1
            elif status=='answered':counts['first_attempt' if answer['verification_attempts']==1 else 'after_retry']+=1
            elif status=='clarify':counts['clarifications']+=1
            elif status=='refused':counts['score_refusals']+=1
        candidates=results[6]['response']['subject_candidates']
        assert any(x['value']=='200' and x['url'].endswith('/Debit-Card-SOC.pdf') for x in candidates)
        assert any(x['value']=='300' and '/rates-at-a-quick-glance/' in x['url'] for x in candidates)
        after=c.get('/v1/health').json();assert after['startup_index_loads']==1
        report={'health':health,'health_after':after,'six_scenario_counts':counts,'block_rate_over_six':counts['blocked']/6,'live_test_6_pass':True,'results':results}
    args.output.parent.mkdir(parents=True,exist_ok=True)
    args.output.write_text(json.dumps(report,indent=2),encoding='utf-8')
    print(json.dumps(counts),flush=True)


if __name__=='__main__':main()
