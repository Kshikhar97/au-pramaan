"""Subject facts bypass ranking and match variant section strings by subject."""
import tempfile
from pathlib import Path
import unittest
from unittest.mock import patch
from pramaan.retrieve import Retriever
from pramaan import ledger
from pramaan.facts import populate,for_subject,subject_of
from pramaan.extraction import Chunk,insert_chunks

class FactTests(unittest.TestCase):
    def test_subject_query_ignores_rank_and_section_spelling(self):
        with tempfile.TemporaryDirectory() as tmp:
            c=ledger.connect(Path(tmp)/'test.db')
            for url,section,text in [('https://test.invalid/TEST_SOC','TEST_VARIANT Debit Card > Replacement Charges','Replacement Charges: Rs 200'),('https://test.invalid/TEST_OCTOBER','Debit Cards','Card replacement fee Rs 300')]:
                doc=ledger.upsert_document(c,url,'pdf','link');insert_chunks(c,doc,[Chunk(section,0,text,None)])
            populate(c);rows=for_subject(c,'debit_card.replacement')
            self.assertEqual({r['value'] for r in rows},{'200','300'})
            self.assertEqual(len({r['url'] for r in rows}),2)
            resident=Retriever.__new__(Retriever)
            resident.search=lambda *args: []
            resident.family_sections={}
            resident.rows_by_id={r['id']:r for r in c.execute('SELECT c.*,d.url,d.title,d.effective_date,d.path_class,d.extraction_confidence,NULL AS date_confidence,NULL AS evidence_json,NULL AS source_page,NULL AS source_hash FROM chunks c JOIN documents d ON d.id=c.document_id')}
            connect=ledger.connect
            with patch('pramaan.ledger.connect',side_effect=lambda:connect(Path(tmp)/'test.db')):
                expanded=resident.search_for_arbitration('debit card replacement fee',k=1)
            self.assertEqual(len(expanded),2)
            self.assertTrue(all(h.candidate_origin=='subject_fact' and h.fused_score==0 for h in expanded))
            populate(c);self.assertEqual(len(for_subject(c,'debit_card.replacement')),2)
            c.close()
    def test_no_cross_product_subject(self):
        self.assertEqual(subject_of('replacement fee','Credit Cards'),'credit_card.replacement')

if __name__=='__main__': unittest.main()
