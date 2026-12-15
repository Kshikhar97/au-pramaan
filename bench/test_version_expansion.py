"""Version expansion preserves ranking and only adds matching sections."""
import unittest
from pramaan import ledger
from pramaan.retrieve import Hit,expand_version_candidates


class ExpansionChecks(unittest.TestCase):
    """Exercise family expansion without embeddings or network access."""

    def test_family_section_expansion(self) -> None:
        """Older low-confidence members survive; unrelated sections do not."""
        c=ledger.connect(':memory:')
        try:
            ids=[]
            for name,path in [('TEST_NEW','current'),('TEST_OLD','old')]:
                doc=ledger.upsert_document(c,'https://example.test/'+name,'pdf','sitemap',title='TEST_FAMILY',path_class=path,extraction_confidence=0.0)
                for section in ('TEST_SECTION','TEST_OTHER'):
                    cur=c.execute('INSERT INTO chunks(document_id,section,ordinal,text) VALUES (?,?,?,?)',(doc,section,0,'TEST_CONTENT'))
                    ids.append(cur.lastrowid)
            h=Hit(ids[0],'TEST_CONTENT','TEST_SECTION','https://example.test/TEST_NEW','TEST_FAMILY',None,None,'current',1.0,2.0,.8,.03)
            out=expand_version_candidates([h],conn=c)
            self.assertEqual([x.chunk_id for x in out],[ids[0],ids[2]])
            self.assertIs(out[0],h)
            self.assertEqual(out[0].fused_score,.03)
            self.assertEqual(out[1].candidate_origin,'version_family')
            self.assertEqual(out[1].fused_score,0.0)
            self.assertEqual(out[1].path_class,'old')
            self.assertEqual(out[1].extraction_confidence,0.0)
            self.assertEqual(len(expand_version_candidates(out,conn=c)),2)
            h.section=None
            self.assertEqual(expand_version_candidates([h],conn=c),[h])
        finally:
            c.close()


if __name__=='__main__':
    unittest.main()
