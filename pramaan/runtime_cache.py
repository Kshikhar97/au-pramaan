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


def export_documents(document_ids: list[int]) -> dict:
    """Publish changed documents while reusing every unaffected cached vector.

    Requires a complete prior snapshot and embedded replacement chunks. Never
    silently falls back to a full corpus encoding or database scan.
    """
    from rank_bm25 import BM25Okapi
    from .index import tokenize,fingerprint,QUERY_PREFIX
    from .versions import version_key
    from .facts import subject_of
    from .answering import topic_catalogue
    import gzip
    start=time.perf_counter();before=revision()
    old=json.loads((INDEX_DIR/'runtime.json').read_text())
    if old['model']!=MODEL:raise ValueError('Incremental publication requires the same embedding model')
    with (INDEX_DIR/old['metadata']).open('rb') as f:cached=pickle.load(f)
    previous=np.load(INDEX_DIR/old['vectors'],mmap_mode='r')
    positions={r['id']:i for i,r in enumerate(cached['rows'])}
    ids=set(document_ids);c=ledger.connect()
    try:
        query='SELECT c.*,d.url,d.title,d.discovered_via,d.effective_date,d.path_class,d.extraction_confidence,d.last_checked,d.http_status,d.content_hash AS source_hash,n.date_confidence,p.evidence_json,l.page AS source_page FROM chunks c JOIN documents d ON d.id=c.document_id LEFT JOIN extraction_notes n ON n.document_id=d.id LEFT JOIN chunk_citations p ON p.chunk_id=c.id LEFT JOIN chunk_layout l ON l.chunk_id=c.id WHERE c.document_id IN ('+','.join('?' for _ in ids)+') ORDER BY c.id'
        replacements=[dict(r) for r in c.execute(query,sorted(ids))]
    finally:c.close()
    if any(r['embedding'] is None for r in replacements):raise ValueError('Changed documents have missing vectors')
    fresh_vectors={r['id']:np.frombuffer(r.pop('embedding'),dtype=np.float32) for r in replacements}
    rows=sorted([r for r in cached['rows'] if r['document_id'] not in ids]+replacements,key=lambda r:r['id'])
    vectors=np.stack([fresh_vectors[r['id']] if r['id'] in fresh_vectors else previous[positions[r['id']]] for r in rows])
    tokens=[tokenize(r['text']) for r in rows];bm25=BM25Okapi(tokens)
    live={r['id'] for r in rows}
    families={key:[i for i in members if i in live] for key,members in cached['families'].items()}
    for row in replacements:
        key=version_key(row['title'])
        if key and row['section']:families.setdefault((key,subject_of(row['text'],row['section']) or row['section']),[]).append(row['id'])
    families={k:v for k,v in families.items() if v}
    if revision()!=before:raise RuntimeError('Corpus changed during incremental publication')
    generation=uuid.uuid4().hex;vector_path=INDEX_DIR/(generation+'.npy');metadata=INDEX_DIR/(generation+'.pkl')
    np.save(vector_path,vectors)
    with metadata.open('wb') as f:pickle.dump({'rows':rows,'bm25':bm25,'families':families},f,protocol=5)
    with gzip.open(INDEX_DIR/'tokens.json.gz','wt',encoding='utf-8') as f:json.dump({'ids':[r['id'] for r in rows],'tokens':tokens},f)
    manifest={'model':MODEL,'device':'cpu','normalized':True,'chunk_count':len(rows),'embedding_dimension':vectors.shape[1],'build_seconds':time.perf_counter()-start,'fingerprint':fingerprint(rows),'built_at':ledger.now(),'query_prefix':QUERY_PREFIX}
    (INDEX_DIR/'manifest.json').write_text(json.dumps(manifest,indent=2))
    catalogue=topic_catalogue(rows)
    (INDEX_DIR/(metadata.name+'.topics.json')).write_text(json.dumps({'revision':before,'topics':{k:[r['id'] for r in values] for k,values in catalogue.items()}}))
    info={'model':MODEL,'revision':before,'vectors':vector_path.name,'metadata':metadata.name,'chunk_count':len(rows),'export_seconds':time.perf_counter()-start,'changed_documents':sorted(ids),'reused_vectors':len(rows)-len(replacements)}
    staging=INDEX_DIR/'runtime.json.tmp';staging.write_text(json.dumps(info));staging.replace(INDEX_DIR/'runtime.json')
    return info


def topics(rows: list,by_id: dict | None = None) -> dict:
    """Load generation-bound topic IDs; prepare only when the sidecar is missing."""
    info=json.loads((INDEX_DIR/'runtime.json').read_text())
    path=INDEX_DIR/(info['metadata']+'.topics.json')
    if path.exists():
        value=json.loads(path.read_text())
        if value['revision']==info['revision']:
            by_id=by_id or {row['id']:row for row in rows}
            return {kind:[by_id[i] for i in ids] for kind,ids in value['topics'].items()}
    from .answering import topic_catalogue
    result=topic_catalogue(rows)
    value={'revision':info['revision'],'topics':{kind:[row['id'] for row in values] for kind,values in result.items()}}
    temporary=path.with_suffix('.tmp');temporary.write_text(json.dumps(value));temporary.replace(path)
    return result


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    group=parser.add_mutually_exclusive_group(required=True)
    group.add_argument('--export',action='store_true');group.add_argument('--prepare-topics',action='store_true')
    args=parser.parse_args()
    if args.export:
        info=export();data=load();topics(data['rows']);print(json.dumps(info,indent=2),flush=True)
    else:
        data=load()
        if data is None:raise ValueError('Export the serving snapshot first')
        print(json.dumps({key:len(values) for key,values in topics(data['rows']).items()}),flush=True)
