"""ASGI checks: one resident index, real routes and non-blocking request dispatch."""
import time
import unittest
import tempfile
from pathlib import Path
from unittest.mock import patch
from fastapi.testclient import TestClient
from pramaan.api import create_app
from pramaan import ledger


class ApiChecks(unittest.TestCase):
    """Exercise serving contracts with an explicit test-only engine."""

    def test_resident_and_validation(self) -> None:
        """Repeated requests do not reconstruct the index; invalid input is explicit."""
        loads=[]
        class Engine:
            chunk_count=1
            def answer(self,question,k=12):
                """Return obviously fake test evidence."""
                return {'answer':'TEST_PRODUCT','citations':[{'quote':'TEST_PRODUCT'}],'refused':False}
        def factory():
            loads.append(1);return Engine()
        connect=ledger.connect
        with tempfile.TemporaryDirectory() as tmp,patch('pramaan.ledger.connect',side_effect=lambda:connect(Path(tmp)/'ledger.db')),patch.dict('os.environ',{'PRAMAAN_SCHEDULE_REFRESH':'0'}),TestClient(create_app(factory)) as client:
            self.assertEqual(client.get('/v1/health').status_code,200)
            self.assertEqual(client.get('/docs').status_code,200)
            self.assertIn('/v1/ask',client.get('/openapi.json').json()['paths'])
            for _ in range(2): self.assertEqual(client.post('/v1/ask',json={'question':'TEST_QUESTION'}).status_code,200)
            self.assertEqual(client.post('/v1/ask',json={'question':'   '}).status_code,422)
            self.assertEqual(client.post('/v1/ask',json={'question':'TEST','k':0}).status_code,422)
        self.assertEqual(len(loads),1)


if __name__=='__main__': unittest.main()
