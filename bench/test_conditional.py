"""Conditional refresh retains cached source evidence and skips 304 response bodies."""
import tempfile,unittest,httpx
from pathlib import Path
from unittest.mock import patch
from pramaan import ledger,fetch
class ConditionalTests(unittest.TestCase):
 def test_second_refresh_304_preserves_evidence(self):
  with tempfile.TemporaryDirectory() as tmp:
   c=ledger.connect(Path(tmp)/'test.db');url='https://test.invalid/TEST.pdf';ledger.upsert_document(c,url,'pdf','link');c.commit();requests=[];body=b'%PDF-TEST_CONTENT'
   def handler(request):
    requests.append(request)
    if len(requests)==1:return httpx.Response(200,content=body,headers={'ETag':'"TEST_VERSION"','Last-Modified':'Mon, 14 Dec 2026 00:00:00 GMT','Content-Type':'application/pdf'})
    self.assertEqual(request.headers['If-None-Match'],'"TEST_VERSION"');self.assertIn('If-Modified-Since',request.headers)
    return httpx.Response(304,headers={'ETag':'"TEST_VERSION"'})
   client=httpx.Client
   with patch('pramaan.fetch.httpx.Client',side_effect=lambda **kw:client(transport=httpx.MockTransport(handler),**kw)),patch('pramaan.fetch.robots.require'),patch('pramaan.fetch._pace'),patch.object(fetch,'RAW_DIR',Path(tmp)):
    first=fetch.fetch(url,force=True,conn=c);c.commit();before=dict(c.execute('SELECT * FROM documents').fetchone())
    second=fetch.fetch(url,force=True,conn=c);c.commit();after=dict(c.execute('SELECT * FROM documents').fetchone())
   self.assertTrue(second.not_modified);self.assertIsNone(second.body);self.assertEqual(second.transferred_bytes,0);self.assertEqual(second.saved_bytes,len(body))
   for key in ['content_hash','raw_path','fetched_at','http_status']:self.assertEqual(before[key],after[key])
   self.assertEqual(after['last_http_status'],304);self.assertEqual(Path(after['raw_path']).read_bytes(),body);c.close()
 def test_browser_validator_headers_and_304(self):
  with tempfile.TemporaryDirectory() as tmp:
   c=ledger.connect(Path(tmp)/'test.db');url='https://test.invalid/TEST.html';ledger.upsert_document(c,url,'html','seed');c.commit()
   client=httpx.Client;body=b'TEST_BODY'
   with patch('pramaan.fetch.httpx.Client',side_effect=lambda **kw:client(transport=httpx.MockTransport(lambda r:httpx.Response(403)),**kw)),patch('pramaan.fetch.robots.require'),patch('pramaan.fetch._pace'),patch.object(fetch,'RAW_DIR',Path(tmp)),patch('pramaan.fetch._browser',side_effect=[(url,200,'text/html',body,{'etag':'TEST_TAG'}),(url,304,'text/html',b'',{'etag':'TEST_TAG'})]) as browser:
    fetch.fetch(url,force=True,conn=c);second=fetch.fetch(url,force=True,conn=c)
   self.assertEqual(browser.call_args.args[1],{'If-None-Match':'TEST_TAG'});self.assertTrue(second.not_modified);self.assertEqual(second.transferred_bytes,0);self.assertEqual(second.saved_bytes,len(body));c.close()
 def test_failed_refresh_keeps_successful_cache(self):
  with tempfile.TemporaryDirectory() as tmp:
   c=ledger.connect(Path(tmp)/'test.db');url='https://test.invalid/TEST.pdf';ledger.upsert_document(c,url,'pdf','link');c.commit();client=httpx.Client;responses=iter([httpx.Response(200,content=b'%PDF-TEST',headers={'etag':'TEST_TAG'}),httpx.Response(404)])
   with patch('pramaan.fetch.httpx.Client',side_effect=lambda **kw:client(transport=httpx.MockTransport(lambda r:next(responses)),**kw)),patch('pramaan.fetch.robots.require'),patch('pramaan.fetch._pace'),patch.object(fetch,'RAW_DIR',Path(tmp)):
    fetch.fetch(url,force=True,conn=c);before=dict(c.execute('SELECT * FROM documents').fetchone());fetch.fetch(url,force=True,conn=c);after=dict(c.execute('SELECT * FROM documents').fetchone())
   for key in ['raw_path','content_hash','etag','fetched_at']:self.assertEqual(before[key],after[key])
   self.assertEqual(after['last_http_status'],404);self.assertTrue(after['fetch_error']);c.close()
if __name__=='__main__':unittest.main()
