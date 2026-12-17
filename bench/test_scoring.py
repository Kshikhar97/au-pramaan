import unittest
from unittest.mock import patch
import numpy as np
from rank_bm25 import BM25Okapi
from pramaan.retrieve import Retriever
class ScoringTests(unittest.TestCase):
 def test_multiple_variants_share_additive_scores(self):
  r=Retriever.__new__(Retriever);r.vectors=np.eye(3,dtype=np.float32)
  r.bm25=BM25Okapi([['debit','card','replacement'],['fee','card'],['other','test']])
  r.rows=[dict(id=i,text='TEST_TEXT',section='TEST_SECTION',url='https://test.invalid',title=None,effective_date=None,date_confidence=None,path_class='current',extraction_confidence=1,evidence_json=None,source_page=None,char_start=None,ordinal=i,source_hash=None) for i in range(3)]
  class Encoder:
   def encode(self,texts,**kw):return np.tile(np.array([1.,0.,0.],dtype=np.float32),(len(texts),1))
  with patch('pramaan.retrieve.model',return_value=Encoder()):self.assertTrue(r.search('what does it cost to replace my debit card'))
  np.testing.assert_allclose(r.bm25.get_scores(['debit','card']),r.bm25.get_scores(['debit'])+r.bm25.get_scores(['card']))
if __name__=='__main__':unittest.main()
