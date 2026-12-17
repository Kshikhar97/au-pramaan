"""Incremental indexing must never discard unchanged passage vectors."""
import tempfile
from pathlib import Path
from unittest.mock import patch
import unittest
import numpy as np
import json,pickle
from pramaan import ledger,index


class IncrementalChecks(unittest.TestCase):
    """Exercise the real persistence path with a tiny fake encoder."""

    def test_named_document_publication_reuses_other_vectors(self) -> None:
        """New document encoding must leave the old vector bit-for-bit unchanged."""
        from pramaan import runtime_cache
        with tempfile.TemporaryDirectory() as directory:
            path=Path(directory)/'ledger.db';artifacts=Path(directory)/'index';artifacts.mkdir()
            connect=ledger.connect;c=connect(path)
            first=ledger.upsert_document(c,'https://test.invalid/TEST_A','html','sitemap');second=ledger.upsert_document(c,'https://test.invalid/TEST_B','html','sitemap')
            old=np.ones(384,dtype=np.float32)
            c.execute('INSERT INTO chunks(document_id,ordinal,text,embedding) VALUES (?,?,?,?)',(first,0,'TEST_OLD',old.tobytes()));old_id=c.execute('SELECT last_insert_rowid()').fetchone()[0]
            c.execute('INSERT INTO chunks(document_id,ordinal,text) VALUES (?,?,?)',(second,0,'TEST_NEW'))
            c.executescript('CREATE TABLE serving_revision(id INTEGER PRIMARY KEY,revision INTEGER); INSERT INTO serving_revision VALUES(1,0); CREATE TABLE extraction_notes(document_id INTEGER PRIMARY KEY,date_confidence REAL); CREATE TABLE chunk_citations(chunk_id INTEGER PRIMARY KEY,evidence_json TEXT); CREATE TABLE chunk_layout(chunk_id INTEGER PRIMARY KEY,page INTEGER);');c.commit();c.close()
            row={'id':old_id,'document_id':first,'ordinal':0,'text':'TEST_OLD','section':None,'title':None,'url':'https://test.invalid/TEST_A'}
            with (artifacts/'old.pkl').open('wb') as f:pickle.dump({'rows':[row],'families':{}},f)
            np.save(artifacts/'old.npy',old.reshape(1,-1))
            (artifacts/'runtime.json').write_text(json.dumps({'model':index.MODEL,'metadata':'old.pkl','vectors':'old.npy'}));(artifacts/'manifest.json').write_text(json.dumps({'model':index.MODEL}))
            calls=[]
            class Encoder:
                def encode(self,texts,**kwargs):
                    calls.extend(texts);return np.zeros((len(texts),384),dtype=np.float32)
            with patch.object(index,'INDEX_DIR',artifacts),patch.object(runtime_cache,'INDEX_DIR',artifacts),patch.object(ledger,'DB_PATH',path),patch.object(ledger,'connect',side_effect=lambda:connect(path)),patch.object(index,'model',return_value=Encoder()):
                result=index.update_documents([second]);loaded=runtime_cache.load()
            self.assertEqual(calls,['TEST_NEW']);self.assertEqual(result['reused_vectors'],1);np.testing.assert_array_equal(loaded['vectors'][0],old)
            loaded['vectors']._mmap.close()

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
