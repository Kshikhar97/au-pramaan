"""Capture full answers and source evidence after each Phase 3 block."""
import argparse,json,time
from pathlib import Path
import httpx,yaml
from .run import run
from pramaan.html_chrome import normalize

def main() -> None:
    """Wait for background warm-up and write exact answer text, not just counts."""
    parser=argparse.ArgumentParser();parser.add_argument('--block',type=int,required=True);args=parser.parse_args()
    with httpx.Client(timeout=15,trust_env=False) as client:
        deadline=time.monotonic()+180
        while not client.get('http://127.0.0.1:8000/v1/health').json()['encoder_ready']:
            if time.monotonic()>deadline:raise TimeoutError('Encoder warm-up failed')
            time.sleep(.3)
    root=Path('bench/results');prefix=f'phase3_block{args.block}'
    report=run(yaml.safe_load(Path('bench/brief_scenarios.yaml').read_text(encoding='utf-8')),'http://127.0.0.1:8000',root/(prefix+'_runs.json'))
    lines=['# Phase 3 block '+str(args.block)+' — exact live answers','']
    for item in report['results']:
        answer=item['response'];lines+=['## '+item['question']['question'],'','```text',answer['answer'],'```','']
        for text in [answer['answer']]+[e['quote'] for e in answer['citations']]:
            for phrase in ['Mutual Funds on WhatsApp','Explore More','Open Account','Know More','Book Now','Open Savings Account']:
                assert normalize(phrase) not in normalize(text),(item['question']['id'],phrase)
        print(json.dumps({'scenario':item['question']['id'],'answer':answer['answer'],'verified':answer['verified'],'attempts':answer.get('verification_attempts'),'struck':answer.get('composed_claims_struck')}),flush=True)
    (root/(prefix+'_answers.md')).write_text('\n'.join(lines),encoding='utf-8')

if __name__=='__main__':main()
