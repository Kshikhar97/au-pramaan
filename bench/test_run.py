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
            # Subject is persistence, not readiness: this stub models /v1/ask only.
            report=run([{'id':str(i),'question':'TEST_QUESTION'} for i in range(3)],'http://test.invalid',output,db=db,wait_for_ready=False)
            self.assertEqual(report['count'],3);self.assertEqual(report['errors'],1)
            conn=ledger.connect(db);rows=conn.execute('SELECT * FROM runs ORDER BY id').fetchall();conn.close()
            self.assertEqual(len(rows),3)
            self.assertTrue(all(r['verified'] is None for r in rows))
            self.assertIsNone(rows[2]['answer']);self.assertTrue(output.exists())


if __name__=='__main__': unittest.main()


class ReadinessChecks(unittest.TestCase):
    """A benchmark must not start against a cold encoder.

    The API serves HTTP before the encoder loads and answers 'warming_up' for
    16 to 31 seconds. Questions asked in that window measure the harness, not
    the system.
    """

    def _client(self, handler):
        real = httpx.Client
        return patch('bench.run.httpx.Client',
                     side_effect=lambda **kw: real(transport=httpx.MockTransport(handler), **kw))

    def _await(self, handler):
        from bench.run import run
        with tempfile.TemporaryDirectory() as tmp, self._client(handler):
            return run([{'id': '1', 'question': 'TEST_QUESTION'}],
                       'http://test.invalid', Path(tmp) / 'r.json', db=Path(tmp) / 'l.db')

    def test_waits_then_proceeds_once_the_encoder_is_ready(self):
        state = {'ready': False}
        def handler(request):
            if request.url.path == '/v1/health':
                was, state['ready'] = state['ready'], True
                return httpx.Response(200, json={'ready': True, 'encoder_ready': was})
            return httpx.Response(200, json={'answer': 'TEST', 'citations': [], 'refused': False})
        report = self._await(handler)
        self.assertEqual(report['errors'], 0)

    def test_an_encoder_error_stops_the_run(self):
        def handler(request):
            if request.url.path == '/v1/health':
                return httpx.Response(200, json={'ready': False, 'encoder_ready': False,
                                                 'encoder_error': 'TEST_ENCODER_FAILURE'})
            return httpx.Response(200, json={'answer': 'TEST', 'citations': []})
        with self.assertRaises(RuntimeError) as caught:
            self._await(handler)
        self.assertIn('TEST_ENCODER_FAILURE', str(caught.exception))

    def test_a_service_without_health_is_not_waited_on(self):
        def handler(request):
            if request.url.path == '/v1/health':
                return httpx.Response(404, text='not found')
            return httpx.Response(200, json={'answer': 'TEST', 'citations': [], 'refused': False})
        self.assertEqual(self._await(handler)['errors'], 0)
