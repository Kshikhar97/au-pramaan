"""Final real-HTTP checks; no production crawl or embedding operations."""
import json,time
from pathlib import Path
import httpx
from pramaan import guard,ledger

def main():
 with httpx.Client(base_url='http://127.0.0.1:8000',timeout=120,trust_env=False) as client:
  deadline=time.monotonic()+180
  while True:
   try:
    health=client.get('/v1/health').json()
    if health.get('encoder_ready'):break
   except httpx.HTTPError:pass
   if time.monotonic()>deadline:raise TimeoutError('Encoder not ready')
   time.sleep(.1)
  response=client.post('/v1/ask',json={'question':'Who is the Assistant Vice President of Marketing at AU?'});response.raise_for_status();avp=response.json()
  assert avp['status']=='refused' and avp['route']=='out_of_scope' and not avp['citations']
  response=client.post('/v1/ask',json={'question':'What replacement fees do the published debit card documents state?'});response.raise_for_status();answer=response.json()
  assert answer['verified'] and answer['citations'] and answer['composed_claims_checked']>0
  state=client.get('/v1/crawl/status').json();fd=[r for r in state['content_changes'] if r['document_id']==205]
  assert fd and fd[0]['effective_date']=='2026-12-16' and fd[0]['previous_hash'] is None
  assert '/v1/ask' in client.get('/openapi.json').json()['paths']
  final_health=client.get('/v1/health').json();assert final_health['startup_index_loads']==1
 c=ledger.connect();counts=dict(c.execute('SELECT COUNT(*) AS chunks,SUM(embedding IS NOT NULL) AS embedded,SUM(section IS NOT NULL) AS sectioned FROM chunks').fetchone());c.close()
 report={'health':final_health,'appointment_response':avp,'grounded_response':answer,'fd_admin_event':fd[0],'counts':counts,'embedding_rebuild':False}
 Path('bench/results/final_live_checks.json').write_text(json.dumps(guard.sanitize(report),indent=2,ensure_ascii=False),encoding='utf-8')
 print(json.dumps({'avp':avp['answer'],'grounded_status':answer['status'],'counts':counts}),flush=True)

if __name__=='__main__':main()
