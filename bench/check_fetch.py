import json
from unittest.mock import patch
from pramaan.fetch import fetch
from pramaan import ledger
urls = [
 'https://www.au.bank.in/',
 'https://www.au.bank.in/notice-board-language/rates-at-a-quick-glance/English.pdf',
 'https://www.au.bank.in/TEST_PRODUCT-pramaan-known-missing-404',
]
for url in urls:
 r = fetch(url, force=True)
 print(json.dumps({k:v for k,v in vars(r).items() if k != 'body'}), flush=True)
 if r.error is None:
  with patch('httpx.Client', side_effect=AssertionError('Cache hit must not use network')):
   cached = fetch(url)
  assert cached.from_cache and cached.body == r.body, cached
conn = ledger.connect()
for url in urls:
 row = dict(conn.execute('SELECT * FROM documents WHERE url=?',(url,)).fetchone())
 print(json.dumps(row), flush=True)
rows = [dict(conn.execute('SELECT * FROM documents WHERE url=?',(url,)).fetchone()) for url in urls]
assert rows[0]['http_status'] == 200 and rows[0]['raw_path'].endswith('.html')
assert rows[1]['http_status'] == 200 and rows[1]['raw_path'].endswith('.pdf')
assert rows[2]['http_status'] == 404 and rows[2]['raw_path'] is None
print('PASS: live HTML, PDF, 404 and network-free cache checks', flush=True)
conn.close()


