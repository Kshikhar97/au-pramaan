"""Incremental indexing must never discard unchanged passage vectors."""
import tempfile
from pathlib import Path
from unittest.mock import patch
import unittest
import numpy as np
from pramaan import ledger,index


class IncrementalChecks(unittest.TestCase):
    """Exercise the real persistence path with a tiny fake encoder."""

    def test_only_missing_vectors_encoded(self) -> None:
        """A changed corpus fingerprint must not force a full model rebuild."""
        with tempfile.TemporaryDirectory() as directory:
            path=Path(directory)/'ledger.db'
            original_connect=ledger.connect
            c=original_connect(path)
            doc=ledger.upsert_document(c,'https://example.test/TEST_PRODUCT','html','sitemap')
            old=(np.ones(384,dtype=np.float32)/np.sqrt(384)).astype(np.float32).tobytes()
            c.execute('INSERT INTO chunks(document_id,ordinal,text,embedding) VALUES (?,?,?,?)',(doc,0,'TEST_UNCHANGED',old))
            c.execute('INSERT INTO chunks(document_id,ordinal,text) VALUES (?,?,?)',(doc,1,'TEST_CHANGED'))
            c.commit();c.close()
            calls=[]
            class Encoder:
                def get_sentence_embedding_dimension(self) -> int:
                    """Match the configured BGE dimension."""
                    return 384
                def encode(self,texts,**kwargs):
                    """Capture just the passages that require encoding."""
                    calls.extend(texts)
                    return np.tile(np.frombuffer(old,dtype=np.float32),(len(texts),1))
            with patch.object(index,'INDEX_DIR',Path(directory)/'index'),patch.object(ledger,'DB_PATH',path),patch.object(ledger,'connect',side_effect=lambda:original_connect(path)),patch.object(index,'model',return_value=Encoder()):
                result=index.build()
            self.assertEqual(calls,['TEST_CHANGED'])
            self.assertEqual(result['embedded_chunks'],2)
            c=original_connect(path)
            self.assertEqual(c.execute("SELECT embedding FROM chunks WHERE text='TEST_UNCHANGED'").fetchone()[0],old)
            c.close()


if __name__=='__main__': unittest.main()
