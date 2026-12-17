"""Real HTTP negative control; private composer injection, never a public API option."""
import argparse,json,os,re,threading,time
from dataclasses import replace
from pathlib import Path
import httpx,uvicorn
from pramaan.api import create_app
from pramaan import compose,guard


def main() -> None:
    """Corrupt only composed claims while keeping actual retrieved evidence intact."""
    os.environ['PRAMAAN_SCHEDULE_REFRESH']='0'
    server=uvicorn.Server(uvicorn.Config(create_app(),host='127.0.0.1',port=8766,log_level='warning'))
    thread=threading.Thread(target=server.run,daemon=True);thread.start()
    original=compose.compose.__kwdefaults__['recompose'];report=[]
    try:
        with httpx.Client(base_url='http://127.0.0.1:8766',timeout=120) as client:
            deadline=time.monotonic()+180
            while True:
                try:
                    health=client.get('/v1/health').json()
                    if health.get('encoder_ready'):break
                except httpx.HTTPError:pass
                if time.monotonic()>deadline:raise TimeoutError('API did not become ready')
                time.sleep(.1)
            for persistent in (False,True):
                calls=[]
                def corrupt(question,evidence,forbidden):
                    draft=original(question,evidence,forbidden);changed=0;result=[]
                    for claim in draft:
                        if (persistent or not calls) and claim.url and claim.url.endswith('/Debit-Card-SOC.pdf'):
                            text,n=re.subn(r'(Rs\.?\s*)200\b',r'\g<1>250',claim.text,flags=re.I)
                            if n:claim=replace(claim,text=text);changed+=n
                        result.append(claim)
                    calls.append(changed);return result
                compose.compose.__kwdefaults__['recompose']=corrupt
                response=client.post('/v1/ask',json={'question':'What replacement fees do the published debit card documents state?'})
                response.raise_for_status();answer=response.json()
                assert calls[0]>0,'Negative control did not alter a real SOC claim'
                assert answer['composed_claims_struck']>0
                assert any('250' in text for item in answer['verification_failures'] for text in item['unmatched'])
                assert answer['verification_attempts']==2
                if persistent:
                    assert answer['status']=='cannot_confirm' and not answer['verified'] and not answer['citations']
                    assert '250' not in answer['answer']
                else:
                    assert answer['verified'] and answer['status']=='answered'
                    assert any(c['url'].endswith('/Debit-Card-SOC.pdf') and '200' in c['quote'] for c in answer['citations'])
                report.append({'persistent_corruption':persistent,'corruptions_per_attempt':calls,'response':guard.sanitize(answer)})
                print(json.dumps({'persistent':persistent,'status':answer['status'],'struck':answer['composed_claims_struck'],'attempts':answer['verification_attempts'],'corruptions':calls}),flush=True)
    finally:
        compose.compose.__kwdefaults__['recompose']=original;server.should_exit=True;thread.join(timeout=60)
    out=Path('bench/results/live_negative_control.json');out.write_text(json.dumps({'passed':True,'transport':'real HTTP /v1/ask','evidence_modified':False,'cases':report},indent=2),encoding='utf-8')


if __name__=='__main__':main()
