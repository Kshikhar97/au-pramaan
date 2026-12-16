"""Robots policy fixtures never call AU or fetch excluded source bytes."""
import unittest,httpx,tempfile
from pathlib import Path
from unittest.mock import patch
from pramaan import robots,ledger,fetch
class RobotsTests(unittest.TestCase):
 def test_specificity_wildcard_and_allow(self):
  r=robots.parse('User-agent: *\nDisallow: /private/*\nAllow: /private/public$')
  self.assertFalse(r.allowed('https://test.invalid/private/file'));self.assertTrue(r.allowed('https://test.invalid/private/public'));self.assertFalse(r.allowed('https://test.invalid/private/public/child'))
 def test_agent_group(self):
  r=robots.parse('User-agent: *\nDisallow: /\nUser-agent: PramaanBot\nAllow: /')
  self.assertTrue(r.allowed('https://test.invalid/source'))
 def test_failure_and_cache(self):
  robots.CACHE.clear();calls=[]
  def transport(request):calls.append(str(request.url));return httpx.Response(503)
  with httpx.Client(transport=httpx.MockTransport(transport)) as c:
   self.assertFalse(robots.check('https://test.invalid/source',c).allowed('https://test.invalid/source'));robots.check('https://test.invalid/other',c)
  self.assertEqual(len(calls),1)
 def test_denied_fetch_has_no_fake_source_check(self):
  with tempfile.TemporaryDirectory() as tmp:
   c=ledger.connect(Path(tmp)/'test.db');url='https://test.invalid/private'
   ledger.upsert_document(c,url,'pdf','link');c.execute('UPDATE documents SET last_checked=NULL');c.commit()
   with patch('pramaan.fetch.robots.require',side_effect=robots.RobotsDenied('TEST_EXCLUSION')),patch('pramaan.fetch.httpx.Client') as client:
    r=fetch.fetch(url,force=True,conn=c);client.assert_not_called()
   self.assertIn('EXCLUSION',r.error);self.assertIsNone(c.execute('SELECT last_checked FROM documents').fetchone()[0]);c.close()
if __name__=='__main__':unittest.main()
