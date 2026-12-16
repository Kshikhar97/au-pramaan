"""Export a fast serving snapshot from existing vectors. Never encode or rebuild."""
import argparse,json,pickle,sqlite3,time,uuid
from pathlib import Path
import numpy as np
from . import ledger
from .index import INDEX_DIR,MODEL


def revision() -> int:
    """Read one indexed invalidation counter without scanning the corpus."""
    c=sqlite3.connect(f'file:{ledger.DB_PATH.as_posix()}?mode=ro',uri=True)
    try:return c.execute('SELECT revision FROM serving_revision WHERE id=1').fetchone()[0]
    finally:c.close()


def export() -> dict:
    """Publish immutable memory-mapped vectors and trusted local lexical metadata."""
    from .retrieve import Retriever
    start=time.perf_counter();c=ledger.connect()
    c.executescript('CREATE TABLE IF NOT EXISTS serving_revision(id INTEGER PRIMARY KEY,revision INTEGER NOT NULL); INSERT OR IGNORE INTO serving_revision VALUES(1,0);')
    for table in ('chunks','documents'):
        for action in ('INSERT','UPDATE','DELETE'):
            c.execute(f'CREATE TRIGGER IF NOT EXISTS serving_{table}_{action} AFTER {action} ON {table} BEGIN UPDATE serving_revision SET revision=revision+1 WHERE id=1; END')
    c.commit();before=revision();r=Retriever(use_cache=False)
    if revision()!=before:raise RuntimeError('Corpus changed during snapshot export; retry after refresh finishes')
    generation=uuid.uuid4().hex;INDEX_DIR.mkdir(parents=True,exist_ok=True)
    vectors=INDEX_DIR/(generation+'.npy');metadata=INDEX_DIR/(generation+'.pkl')
    np.save(vectors,r.vectors)
    rows=[{key:row[key] for key in row.keys() if key!='embedding'} for row in r.rows]
    with metadata.open('wb') as f:pickle.dump({'rows':rows,'bm25':r.bm25,'families':{key:[row['id'] for row in members] for key,members in r.family_sections.items()}},f,protocol=5)
    info={'model':MODEL,'revision':before,'vectors':vectors.name,'metadata':metadata.name,'chunk_count':len(rows),'export_seconds':time.perf_counter()-start}
    staging=INDEX_DIR/'runtime.json.tmp';staging.write_text(json.dumps(info));staging.replace(INDEX_DIR/'runtime.json')
    c.close();return info


def load() -> dict | None:
    """Load only our generated local snapshot; reject stale generations explicitly."""
    path=INDEX_DIR/'runtime.json'
    if not path.exists():return None
    info=json.loads(path.read_text())
    if info['model']!=MODEL or info['revision']!=revision():raise ValueError('Serving snapshot stale: run python -m pramaan.runtime_cache --export (no re-embedding)')
    with (INDEX_DIR/info['metadata']).open('rb') as f:data=pickle.load(f)
    data['vectors']=np.load(INDEX_DIR/info['vectors'],mmap_mode='r')
    if len(data['rows'])!=info['chunk_count'] or data['vectors'].shape[0]!=info['chunk_count']:raise ValueError('Incomplete serving snapshot')
    return data


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--export',action='store_true',required=True);parser.parse_args()
    print(json.dumps(export(),indent=2),flush=True)
