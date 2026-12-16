"""Serving cache validation is independent of embeddings and untrusted source text."""
import json,pickle,tempfile,unittest
from pathlib import Path
from unittest.mock import patch
import numpy as np
from pramaan import runtime_cache

class CacheTests(unittest.TestCase):
 def test_mmap_and_stale_rejection(self):
  with tempfile.TemporaryDirectory() as tmp:
   root=Path(tmp);np.save(root/'vectors.npy',np.zeros((2,3),dtype=np.float32))
   with (root/'rows.pkl').open('wb') as f:pickle.dump({'rows':[{'id':1},{'id':2}],'bm25':None,'families':{}},f)
   (root/'runtime.json').write_text(json.dumps({'model':runtime_cache.MODEL,'revision':7,'vectors':'vectors.npy','metadata':'rows.pkl','chunk_count':2}))
   with patch.object(runtime_cache,'INDEX_DIR',root),patch.object(runtime_cache,'revision',return_value=7):
    data=runtime_cache.load();self.assertIsInstance(data['vectors'],np.memmap);del data
   with patch.object(runtime_cache,'INDEX_DIR',root),patch.object(runtime_cache,'revision',return_value=8):
    with self.assertRaisesRegex(ValueError,'snapshot stale'):runtime_cache.load()

if __name__=='__main__':unittest.main()
