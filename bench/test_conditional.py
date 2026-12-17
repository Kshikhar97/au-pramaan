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
if __name__=='__main__':unittest.main()
