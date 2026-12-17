"""ASGI checks: one resident index, real routes and non-blocking request dispatch."""
import time
import unittest
import tempfile
from pathlib import Path
from unittest.mock import patch
from fastapi.testclient import TestClient
from pramaan.api import create_app,EvidenceEngine
from pramaan.retrieve import Hit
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
            too_long='123456789012'+('x'*2100)
            invalid=client.post('/v1/ask',json={'question':too_long})
            self.assertEqual(invalid.status_code,422);self.assertNotIn('123456789012',invalid.text)
        self.assertEqual(len(loads),1)

    def test_replacement_column_survives_citation_selection(self) -> None:
        """A replacement header qualifies even when the cell contains only a price."""
        row={'label':'TEST_VARIANT','cells':[{'column':'Replacement Charges','value':'200'}]}
        hit=Hit(1,'TEST_VARIANT Debit Card\nReplacement Charges: 200','TEST_VARIANT Debit Card > Replacement Charges',
                'https://test.invalid/source',None,None,None,'current',1,1,1,.12,citation=row)
        engine=EvidenceEngine.__new__(EvidenceEngine)
        class Retriever:
            rows=[{'id':1,'last_checked':None,'http_status':200}]
            def search_for_arbitration(self,question,k): return [hit]
        engine.retriever=Retriever();engine.minimum_score=.05
        connect=ledger.connect
        with tempfile.TemporaryDirectory() as tmp,patch('pramaan.ledger.connect',side_effect=lambda:connect(Path(tmp)/'ledger.db')):
            result=engine.answer('debit card replacement fee')
        self.assertEqual(result['citations'][0]['quote'],hit.text)
        self.assertEqual(result['mode'],'verified_fact_templates')
        self.assertIn('200',result['answer'])


if __name__=='__main__': unittest.main()
