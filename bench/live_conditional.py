"""Low-load two-source live conditional-request measurement, not a corpus-wide crawl."""
import json
from pathlib import Path
from pramaan import ledger,fetch
URLS=['https://www.au.bank.in/interest-rates/fixed-deposit-interest-rates','https://www.au.bank.in/content-fragmnets/pdf/service-fees/debit-card/Debit-Card-SOC.pdf']
def main():
 c=ledger.connect();before=[dict(c.execute('SELECT id,url,content_hash,effective_date,etag,last_modified FROM documents WHERE url=?',(u,)).fetchone()) for u in URLS];rounds=[]
 for number in (1,2):
  rows=[]
  for url in URLS:
   result=fetch.fetch(url,force=True,conn=c);c.commit()
   row={'url':url,'status':result.status,'not_modified':result.not_modified,'transferred_body_bytes':result.transferred_bytes,'avoided_body_bytes':result.saved_bytes,'etag':result.etag,'last_modified':result.last_modified,'error':result.error}
   rows.append(row);print(json.dumps(row),flush=True)
  rounds.append(rows)
 first=sum(r['transferred_body_bytes'] for r in rounds[0]);second=sum(r['transferred_body_bytes'] for r in rounds[1]);valid=all(not r['error'] for batch in rounds for r in batch);report={'scope':'Two existing discovered sources only; no repeated whole-corpus refresh','bytes_exclude':'HTTP headers, TLS and browser subresources','before':before,'rounds':rounds,'first_body_bytes':first,'second_body_bytes':second,'all_requests_succeeded':valid,'second_round_304_saved_bytes':sum(r['avoided_body_bytes'] for r in rounds[1] if r['not_modified']),'body_bytes_reduction':first-second if valid else None,'body_reduction_percent':100*(first-second)/first if valid and first else None}
 Path('bench/results/live_conditional.json').write_text(json.dumps(report,indent=2),encoding='utf-8');c.close();print(json.dumps({'first':first,'second':second,'percent':report['body_reduction_percent']}),flush=True)
if __name__=='__main__':main()
