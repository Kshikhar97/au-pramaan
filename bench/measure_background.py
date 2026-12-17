"""Measure unattended warm-up and the first query after encoder readiness."""
import httpx,time,json
from pathlib import Path

def main() -> None:
 with httpx.Client(timeout=120,trust_env=False) as c:
  first=None;deadline=time.monotonic()+180
  while True:
   try:h=c.get('http://127.0.0.1:8000/v1/health').json()
   except httpx.HTTPError:
    if time.monotonic()>deadline:raise
    time.sleep(.05);continue
   if first is None:first=h
   if h.get('encoder_error'):raise RuntimeError(h['encoder_error'])
   if h.get('encoder_ready'):break
   if time.monotonic()>deadline:raise TimeoutError('Warm-up deadline exceeded')
   time.sleep(.1)
  assert h['inference_requests']==0
  t=time.perf_counter();a=c.post('http://127.0.0.1:8000/v1/ask',json={'question':'minimum balance for savings account'});a.raise_for_status()
  report={'disk_cache':'warm, not disk-cold','first_health':first,'warm_finished_before_any_query':h,'first_real_query_ms':(time.perf_counter()-t)*1000,'status':a.json()['status']}
 Path('bench/results/background_warm_optimized.json').write_text(json.dumps(report,indent=2));print(json.dumps(report),flush=True)
if __name__=='__main__':main()
