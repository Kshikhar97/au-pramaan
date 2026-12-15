"""Harness persistence must distinguish evidence, refusals and failed requests."""
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import httpx
from bench.run import run
from pramaan import ledger


class HarnessChecks(unittest.TestCase):
    """Use explicit TEST evidence and a private ledger, never live corpus rows."""
    def test_each_attempt_persisted_and_verification_unknown(self):
        real_client=httpx.Client
        responses=[{'answer':'TEST_EVIDENCE','citations':[{'quote':'TEST_EVIDENCE'}],'refused':False},
                   {'answer':'TEST_REFUSAL','citations':[],'refused':True}]
        def transport(request):
            return httpx.Response(200,json=responses.pop(0)) if responses else httpx.Response(503,text='TEST_FAILURE')
        with tempfile.TemporaryDirectory() as tmp,patch('bench.run.httpx.Client',side_effect=lambda **kw:real_client(transport=httpx.MockTransport(transport),**kw)):
            db=Path(tmp)/'ledger.db';output=Path(tmp)/'results.json'
            report=run([{'id':str(i),'question':'TEST_QUESTION'} for i in range(3)],'http://test.invalid',output,db=db)
            self.assertEqual(report['count'],3);self.assertEqual(report['errors'],1)
            conn=ledger.connect(db);rows=conn.execute('SELECT * FROM runs ORDER BY id').fetchall();conn.close()
            self.assertEqual(len(rows),3)
            self.assertTrue(all(r['verified'] is None for r in rows))
            self.assertIsNone(rows[2]['answer']);self.assertTrue(output.exists())


if __name__=='__main__': unittest.main()
