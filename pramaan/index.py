"""CPU passage embeddings and a matching, reproducible BM25 index."""
import argparse
import gzip
import hashlib
import json
from pathlib import Path
import re
import sys
import sqlite3
import threading
MODEL_LOCK=threading.Lock()
_MODEL_INSTANCE=None
from typing import TYPE_CHECKING, Sequence

if TYPE_CHECKING:
    from sentence_transformers import SentenceTransformer
import time
from functools import lru_cache

import numpy as np
from . import ledger

MODEL = 'BAAI/bge-small-en-v1.5'
QUERY_PREFIX = 'Represent this sentence for searching relevant passages: '
INDEX_DIR = ledger.DB_PATH.parent / 'raw' / 'index'
STOP = set('a an the is are was were what does do it to my for of in on and or how much please me i'.split())


def tokenize(text: str) -> list[str]:
    """Lowercase lexical tokens; retain numbers and currency, normalize separators."""
    return [t.replace(',', '') for t in re.findall(r'\d+(?:,\d{3})*(?:\.\d+)?|[^\W\d_]+|[\u20b9$\u20ac\u00a3\u00a5%]', text.lower()) if t not in STOP]


@lru_cache(maxsize=1)
def model() -> "SentenceTransformer":
    """Load the specified BGE encoder on CPU, shared across queries."""
    global _MODEL_INSTANCE
    with MODEL_LOCK:
        if _MODEL_INSTANCE is None:
            from sentence_transformers import SentenceTransformer
            import torch
            torch.set_num_threads(min(4, torch.get_num_threads()))
            _MODEL_INSTANCE=SentenceTransformer(MODEL,device='cpu',local_files_only=True)
        return _MODEL_INSTANCE


def prepare_tables(conn: sqlite3.Connection) -> int:
    """Repair mixed table sections from cached Markdown, retaining original evidence.

    Save originals and link derived chunks to their original word geometry.
    Only unattributed tables with explicit section-marker rows are changed.
    """
    from .table_sections import classify
    conn.execute('CREATE TABLE IF NOT EXISTS index_chunk_sources (chunk_id INTEGER PRIMARY KEY, document_id INTEGER, section TEXT, text TEXT NOT NULL)')
    conn.execute('CREATE TABLE IF NOT EXISTS chunk_layout_links (chunk_id INTEGER PRIMARY KEY REFERENCES chunks(id) ON DELETE CASCADE, source_chunk_id INTEGER REFERENCES chunks(id) ON DELETE CASCADE)')
    changed = 0
    for row in conn.execute("SELECT * FROM chunks WHERE section IS NULL AND text LIKE '|%' ORDER BY id").fetchall():
        lines = row['text'].splitlines()
        cells = [[cell.strip().replace('<br>', '\n').replace(r'\|','|') for cell in re.split(r'(?<!\\)\|', line)[1:-1]] for line in lines if line.startswith('|') and not re.fullmatch(r'[| :\-]+',line)]
        annotated = classify(cells)
        if not any(item.is_section_row for item in annotated):
            continue
        sections = []
        current = None
        for item in annotated:
            if item.is_section_row:
                current = item.section
            if current is None:
                continue
            # Cell boundaries remain explicit. Each source row stays intact.
            text = '| ' + ' | '.join(cells[item.row_index]) + ' |'
            if not sections or sections[-1][0] != current or len(sections[-1][1]) + len(text) > 1200:
                sections.append([current, current + '\n' + text])
            else:
                sections[-1][1] += '\n' + text
        if not sections:
            continue
        # Rows before the first marker are evidence too.
        prefix = [item for item in annotated if item.section is None]
        if prefix:
            sections.insert(0, [None, '\n'.join('| '+' | '.join(cells[item.row_index])+' |' for item in prefix)])
        if conn.execute('SELECT 1 FROM facts WHERE chunk_id=? LIMIT 1',(row['id'],)).fetchone():
            raise ValueError(f"Cannot rechunk fact-referenced evidence: {row['id']}")
        conn.execute('INSERT OR IGNORE INTO index_chunk_sources VALUES (?,?,?,?)',(row['id'],row['document_id'],row['section'],row['text']))
        conn.execute('UPDATE chunks SET section=?,text=?,embedding=NULL WHERE id=?',(*sections[0],row['id']))
        for section,text in sections[1:]:
            cur=conn.execute('INSERT INTO chunks(document_id,section,ordinal,text,char_start) VALUES (?,?,?,?,?)',(row['document_id'],section,row['ordinal'],text,row['char_start']))
            conn.execute('INSERT INTO chunk_layout_links VALUES (?,?)',(cur.lastrowid,row['id']))
        changed += 1
    renumber_chunks(conn)
    conn.commit()
    return changed


def renumber_chunks(conn: sqlite3.Connection) -> None:
    """Keep derived passages ordered beside their source without changing text."""
    # Derived passages retain their parent's position in document order.
    for doc in conn.execute('SELECT DISTINCT c.document_id FROM chunks c JOIN chunk_layout_links l ON l.chunk_id=c.id').fetchall():
        ordered=conn.execute('SELECT c.id FROM chunks c LEFT JOIN chunk_layout_links l ON l.chunk_id=c.id WHERE c.document_id=? ORDER BY c.ordinal,COALESCE(l.source_chunk_id,c.id),CASE WHEN l.chunk_id IS NULL THEN 0 ELSE 1 END,c.id',(doc[0],)).fetchall()
        conn.executemany('UPDATE chunks SET ordinal=? WHERE id=?',[(ordinal,row[0]) for ordinal,row in enumerate(ordered)])

def fingerprint(rows: Sequence[sqlite3.Row]) -> str:
    """Identify the exact chunk text, sections and IDs represented by an index."""
    h=hashlib.sha256()
    for r in rows:
        h.update(json.dumps([r['id'],r['section'],r['text']],ensure_ascii=True).encode())
    return h.hexdigest()


def build(batch_size: int = 32) -> dict:
    """Encode normalized float32 passage vectors in batches and save lexical tokens."""
    start=time.perf_counter()
    conn=ledger.connect()
    # Admin/benchmark readers must not interrupt a checkpointed build.
    conn.execute('PRAGMA busy_timeout=30000')
    conn.execute('PRAGMA journal_mode=WAL')
    try:
        # Extraction owns section/row attribution; indexing never rewrites evidence.
        rows=conn.execute('SELECT id,text,section,embedding FROM chunks ORDER BY id').fetchall()
        if not rows:
            raise ValueError('No chunks to index')
        digest=fingerprint(rows)
        conn.execute('CREATE TABLE IF NOT EXISTS search_index_state (id INTEGER PRIMARY KEY, model TEXT, fingerprint TEXT)')
        state=conn.execute('SELECT model,fingerprint FROM search_index_state WHERE id=1').fetchone()
        if state is not None and state['model']!=MODEL:
            conn.execute('UPDATE chunks SET embedding=NULL')
            rows=conn.execute('SELECT id,text,section,embedding FROM chunks ORDER BY id').fetchall()
        conn.execute('INSERT OR REPLACE INTO search_index_state VALUES (1,?,?)',(MODEL,digest))
        conn.commit()
        pending_count=sum(r['embedding'] is None for r in rows)
        print(f'Encoding {pending_count} changed/new chunks; reusing {len(rows)-pending_count} vectors',file=sys.stderr,flush=True)
        encoder=model()
        dimension=encoder.get_sentence_embedding_dimension()
        work=sorted([r for r in rows if r['embedding'] is None],key=lambda row:len(row['text']))
        for offset in range(0,len(work),batch_size):
            pending=work[offset:offset+batch_size]
            vectors=encoder.encode([r['text'] for r in pending],batch_size=batch_size,normalize_embeddings=True,convert_to_numpy=True,show_progress_bar=False)
            vectors=np.asarray(vectors,dtype=np.float32)
            with conn:
                conn.executemany('UPDATE chunks SET embedding=? WHERE id=?',[(v.tobytes(),r['id']) for r,v in zip(pending,vectors)])
            if offset % (batch_size*10)==0 or offset+batch_size>=len(work):
                print(f'Embedded {min(offset+batch_size,len(work))}/{len(work)} passages ({time.perf_counter()-start:.1f}s)',file=sys.stderr,flush=True)
        INDEX_DIR.mkdir(parents=True,exist_ok=True)
        with gzip.open(INDEX_DIR/'tokens.json.gz','wt',encoding='utf-8') as f:
            json.dump({'ids':[r['id'] for r in rows],'tokens':[tokenize(r['text']) for r in rows]},f)
        info={'model':MODEL,'device':'cpu','normalized':True,'chunk_count':len(rows),'embedding_dimension':int(dimension),'build_seconds':time.perf_counter()-start,'fingerprint':fingerprint(rows),'built_at':ledger.now(),'query_prefix':QUERY_PREFIX}
        (INDEX_DIR/'manifest.json').write_text(json.dumps(info,indent=2))
        return stats()
    finally:
        conn.close()


def stats() -> dict:
    """Report corpus count, vector dimension, elapsed build time and actual sizes."""
    manifest=INDEX_DIR/'manifest.json'
    info=json.loads(manifest.read_text()) if manifest.exists() else {'build_seconds':None,'embedding_dimension':None}
    conn=ledger.connect()
    try:
        info.update(dict(conn.execute('SELECT COUNT(*) AS chunk_count,COUNT(embedding) AS embedded_chunks,COALESCE(SUM(LENGTH(embedding)),0) AS embedding_bytes FROM chunks').fetchone()))
    finally:
        conn.close()
    info['keyword_bytes']=(INDEX_DIR/'tokens.json.gz').stat().st_size if (INDEX_DIR/'tokens.json.gz').exists() else 0
    info['index_payload_bytes']=info['embedding_bytes']+info['keyword_bytes']
    info['ledger_bytes']=ledger.DB_PATH.stat().st_size
    info['ledger_sidecar_bytes']=sum(path.stat().st_size for suffix in ('-wal','-shm') if (path:=ledger.DB_PATH.with_name(ledger.DB_PATH.name+suffix)).exists())
    info['on_disk_bytes']=info['ledger_bytes']+info['ledger_sidecar_bytes']+info['keyword_bytes']+(manifest.stat().st_size if manifest.exists() else 0)
    return info


def update_documents(document_ids: list[int],batch_size: int=32) -> dict:
    """Encode missing chunks in named documents only; require the existing model."""
    if not document_ids:raise ValueError('Name the changed documents explicitly')
    manifest=json.loads((INDEX_DIR/'manifest.json').read_text())
    if manifest['model']!=MODEL:raise ValueError('Incremental updates cannot change the model')
    c=ledger.connect()
    try:
        ids=sorted(set(document_ids));marks=','.join('?' for _ in ids)
        pending=c.execute(f'SELECT id,text FROM chunks WHERE document_id IN ({marks}) AND embedding IS NULL ORDER BY LENGTH(text)',ids).fetchall()
        if pending:
            encoder=model()
            for offset in range(0,len(pending),batch_size):
                batch=pending[offset:offset+batch_size]
                vectors=encoder.encode([r['text'] for r in batch],batch_size=batch_size,normalize_embeddings=True,convert_to_numpy=True,show_progress_bar=False)
                with c:c.executemany('UPDATE chunks SET embedding=? WHERE id=?',[(np.asarray(v,dtype=np.float32).tobytes(),r['id']) for r,v in zip(batch,vectors)])
                print(f'Incremental embeddings {min(offset+batch_size,len(pending))}/{len(pending)}',flush=True)
    finally:c.close()
    from .runtime_cache import export_documents
    return {**export_documents(document_ids),'encoded_chunks':len(pending)}


def main() -> None:
    """Build the index or display its persisted statistics."""
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--build',action='store_true')
    parser.add_argument('--stats',action='store_true')
    parser.add_argument('--batch-size',type=int,default=32)
    args=parser.parse_args()
    if args.batch_size<1: parser.error('batch-size must be positive')
    if not(args.build or args.stats): parser.error('Choose --build or --stats')
    print(json.dumps(build(args.batch_size) if args.build else stats(),indent=2))


if __name__=='__main__':
    main()
