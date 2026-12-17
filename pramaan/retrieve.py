"""Hybrid BM25/BGE retrieval with reciprocal rank fusion, retaining old sources."""
from dataclasses import dataclass
from functools import lru_cache
import gzip
import json
import re
import sqlite3
import threading
ENCODER_LOCK=threading.Lock()

import numpy as np
from rank_bm25 import BM25Okapi
from . import ledger
from .index import INDEX_DIR,MODEL,QUERY_PREFIX,STOP,fingerprint,model,tokenize


@dataclass
class Hit:
    """Retrieved evidence and independent lexical, vector and RRF scores."""
    chunk_id: int
    text: str
    section: str | None
    url: str
    title: str | None
    effective_date: str | None
    date_confidence: float | None
    path_class: str
    extraction_confidence: float | None
    bm25_score: float
    vector_score: float
    fused_score: float
    candidate_origin: str = 'retrieval'
    citation: dict | None = None


SYNONYMS = [
    (r'\b(?:cost|costs|charge|charges|fee|fees)\b',('fee','charges','cost')),
    (r'\b(?:replace|replacement|reissue)\b',('replacement','reissue','replace')),
    (r'\b(?:minimum balance|minimum average balance|mab|amb)\b',('minimum average balance','MAB','AMB')),
    (r'\b(?:interest rate|interest rates|roi)\b',('interest rate','ROI','rate of interest')),
]


def query_variants(query: str, expand: bool = True) -> list[str]:
    """Produce up to three banking synonym variants, without a language model."""
    query=' '.join(query.lower().split())
    if not expand: return [query]
    if re.search(r'\bcard\b',query):
        query=re.sub(r'\bdebt\b','debit',query)
    query=re.sub(r'\breplac\b','replace',query)
    variants=[query]
    for index in range(3):
        variant=query
        matched=False
        for pattern,options in SYNONYMS:
            if re.search(pattern,variant):
                matched=True
                variant=re.sub(pattern,options[index],variant)
        if matched:
            # Banking noun phrases avoid ungrammatical verb/noun substitutions.
            variant=' '.join(word for word in variant.split() if word not in STOP)
        if variant not in variants: variants.append(variant)
    return variants


class Retriever:
    """Load one consistent corpus snapshot, including superseded and undated rows."""

    def __init__(self,*,use_cache: bool = True) -> None:
        """Load citation metadata and both indexes, rejecting stale artifacts."""
        cached=None
        if use_cache:
            from .runtime_cache import load
            cached=load()
        if cached is not None:
            self.rows=cached['rows'];self.bm25=cached['bm25'];self.vectors=cached['vectors']
            self.rows_by_id={row['id']:row for row in self.rows}
            self.family_sections={key:[self.rows_by_id[i] for i in members] for key,members in cached['families'].items()}
            return
        import sys
        print('Serving snapshot absent or explicitly bypassed: loading ledger (slow path)',file=sys.stderr,flush=True)
        manifest=json.loads((INDEX_DIR/'manifest.json').read_text())
        if manifest['model']!=MODEL: raise ValueError('Index model mismatch; rebuild index')
        conn=ledger.connect()
        try:
            self.rows=conn.execute('SELECT c.*,d.url,d.title,d.discovered_via,d.effective_date,d.path_class,d.extraction_confidence,d.last_checked,d.http_status,d.content_hash AS source_hash,n.date_confidence,p.evidence_json,l.page AS source_page FROM chunks c JOIN documents d ON d.id=c.document_id LEFT JOIN extraction_notes n ON n.document_id=d.id LEFT JOIN chunk_citations p ON p.chunk_id=c.id LEFT JOIN chunk_layout l ON l.chunk_id=c.id ORDER BY c.id').fetchall()
        finally:
            conn.close()
        if fingerprint(self.rows)!=manifest['fingerprint']: raise ValueError('Chunk corpus changed; run python -m pramaan.index --build')
        with gzip.open(INDEX_DIR/'tokens.json.gz','rt',encoding='utf-8') as f: lexical=json.load(f)
        if lexical['ids']!=[r['id'] for r in self.rows]: raise ValueError('Keyword index IDs do not match ledger')
        self.bm25=BM25Okapi(lexical['tokens'])
        if any(r['embedding'] is None for r in self.rows): raise ValueError('Missing embeddings; rebuild index')
        self.vectors=np.stack([np.frombuffer(r['embedding'],dtype=np.float32) for r in self.rows])
        if self.vectors.shape[1]!=manifest['embedding_dimension']: raise ValueError('Embedding dimensions do not match')
        from .versions import version_key
        self.family_sections={}
        self.rows_by_id={row['id']:row for row in self.rows}
        title_keys={title:version_key(title) for title in {row['title'] for row in self.rows}}
        for row in self.rows:
            key=title_keys[row['title']]
            if key and row['section']:
                from .facts import subject_of
                subject=subject_of(row['text'],row['section'])
                self.family_sections.setdefault((key,subject or row['section']),[]).append(row)

    def search(self, query: str, k: int = 12, expand: bool = True) -> list[Hit]:
        """Fuse ranked lists for each variant using RRF (constant 60).

        No date, path or extraction-confidence filtering is applied. RRF scores
        are rank evidence, not calibrated probabilities; query expansion affects
        their scale. Zero lexical matches do not cast BM25 votes.
        """
        if k<1: raise ValueError('k must be positive')
        if not query.strip(): return []
        variants=query_variants(query,expand)
        with ENCODER_LOCK:
            embeddings=model().encode([QUERY_PREFIX+v for v in variants],normalize_embeddings=True,convert_to_numpy=True,show_progress_bar=False)
        fused=np.zeros(len(self.rows),dtype=np.float64)
        best_bm=np.zeros(len(self.rows))
        best_vec=np.full(len(self.rows),-1.0)
        depth=min(max(100,k*8),len(self.rows))
        tokenized=[tokenize(variant) for variant in variants]
        token_scores={token:self.bm25.get_scores([token]) for token in {t for tokens in tokenized for t in tokens}}
        for tokens,embedding in zip(tokenized,embeddings):
            bm=sum((token_scores[token] for token in tokens),np.zeros(len(self.rows)))
            vector=self.vectors @ embedding
            best_bm=np.maximum(best_bm,bm)
            best_vec=np.maximum(best_vec,vector)
            for scores,lexical in ((bm,True),(vector,False)):
                order=np.argsort(-scores,kind='stable')[:depth]
                if lexical: order=order[scores[order]>0]
                for rank,index in enumerate(order,1): fused[index]+=1.0/(60+rank)
        order=np.argsort(-fused,kind='stable')[:k]
        return [Hit(r['id'],r['text'],r['section'],r['url'],r['title'],r['effective_date'],r['date_confidence'],r['path_class'],r['extraction_confidence'],float(best_bm[i]),float(best_vec[i]),float(fused[i]),'retrieval',_row_citation(r)) for i in order if fused[i]>0 for r in [self.rows[i]]]


    def search_for_arbitration(self, query: str, k: int = 12, expand: bool = True) -> list[Hit]:
        """Expand versions within this resident, internally consistent snapshot."""
        import time
        from .versions import version_key
        from .facts import subject_of
        hits=self.search(query,k,expand)
        expansion_start=time.perf_counter()
        sources={}
        for hit in hits:
            from .facts import subject_of
            key=(version_key(hit.title),subject_of(hit.text,hit.section) or hit.section)
            if key[0] and key[1]: sources.setdefault(key,set()).add(hit.url)
        seen={h.chunk_id for h in hits}
        for key,urls in sources.items():
            for row in self.family_sections.get(key,[]):
                if row['id'] in seen or not any(url!=row['url'] for url in urls): continue
                hits.append(Hit(row['id'],row['text'],row['section'],row['url'],row['title'],row['effective_date'],row['date_confidence'],row['path_class'],row['extraction_confidence'],0.0,0.0,0.0,'version_family',_row_citation(row)))
                seen.add(row['id'])
        # The facts path spans the entire corpus, even unrelated version
        # families and section spellings. Appended evidence has no ranking vote.
        from .facts import for_subject
        conn=ledger.connect()
        try:
            subjects={subject_of(query)}-{None}
            if seen:
                subjects.update(r[0] for r in conn.execute('SELECT DISTINCT subject FROM facts WHERE chunk_id IN ('+','.join('?' for _ in seen)+')',list(seen)))
            facts=[f for subject in subjects for f in for_subject(conn,subject)]
        finally: conn.close()
        for fact in facts:
            row=self.rows_by_id.get(fact['chunk_id'])
            if row is None or row['id'] in seen: continue
            hits.append(Hit(row['id'],row['text'],row['section'],row['url'],row['title'],row['effective_date'],row['date_confidence'],row['path_class'],row['extraction_confidence'],0.0,0.0,0.0,'subject_fact',_row_citation(row)))
            seen.add(row['id'])
        self.last_expansion_ms=(time.perf_counter()-expansion_start)*1000
        return hits


@lru_cache(maxsize=1)
def _retriever(signature: tuple[int,int]) -> Retriever:
    return Retriever()


def _row_citation(row: sqlite3.Row) -> dict:
    """Keep page/character provenance for prose as well as labelled table rows."""
    evidence=json.loads(row['evidence_json']) if row['evidence_json'] else {}
    evidence.setdefault('page',row['source_page'])
    evidence.update(char_start=row['char_start'],ordinal=row['ordinal'],source_hash=row['source_hash'])
    if evidence.get('source_id') is not None:
        evidence['char_start_scope']='source_table'
    return evidence


def expand_version_candidates(hits: list[Hit], *, conn: sqlite3.Connection | None = None) -> list[Hit]:
    """Append same-section evidence from other family members before arbitration.

    Keep the ranked hits and their scores unchanged. Added evidence has zero
    retrieval scores and an explicit origin, rather than a fabricated rank.
    No date, path or confidence filtering is applied. Unknown sections cannot
    establish a same-section match and are not expanded.
    """
    from . import versions
    if conn is None:
        connection=ledger.connect()
        try:
            return expand_version_candidates(hits,conn=connection)
        finally:
            connection.close()
    output=list(hits)
    seen={hit.chunk_id for hit in hits}
    groups=versions.families(conn)
    membership={row['url']:rows for rows in groups.values() for row in rows}
    for hit in hits:
        if not hit.section or not hit.section.strip():
            continue
        for document in membership.get(hit.url,[]):
            if document['url']==hit.url:
                continue
            from .facts import subject_of
            subject=subject_of(hit.text,hit.section)
            rows=conn.execute('SELECT * FROM chunks WHERE document_id=? ORDER BY ordinal,id',(document['id'],)).fetchall()
            for row in rows:
                if (subject_of(row['text'],row['section'])!=subject if subject else row['section']!=hit.section):
                    continue
                if row['id'] in seen:
                    continue
                seen.add(row['id'])
                output.append(Hit(row['id'],row['text'],row['section'],document['url'],
                                  document['title'],document['effective_date'],document['date_confidence'],
                                  document['path_class'],document['extraction_confidence'],
                                  0.0,0.0,0.0,'version_family',_citation(conn,row['id'])))
    return output


def search(query: str, k: int = 12, expand: bool = True) -> list[Hit]:
    """Retrieve lexical and semantic evidence, preserving all document versions."""
    signature=(ledger.DB_PATH.stat().st_mtime_ns,(INDEX_DIR/'manifest.json').stat().st_mtime_ns)
    return _retriever(signature).search(query,k,expand)


def search_for_arbitration(query: str, k: int = 12, expand: bool = True) -> list[Hit]:
    """Retrieve the ranked top k, then append same-section version evidence."""
    signature=(ledger.DB_PATH.stat().st_mtime_ns,(INDEX_DIR/'manifest.json').stat().st_mtime_ns)
    return _retriever(signature).search_for_arbitration(query,k,expand)


def _citation(conn: sqlite3.Connection, chunk_id: int) -> dict | None:
    if not conn.execute("SELECT 1 FROM sqlite_master WHERE name='chunk_citations'").fetchone():
        return None
    row=conn.execute('SELECT evidence_json FROM chunk_citations WHERE chunk_id=?',(chunk_id,)).fetchone()
    return json.loads(row[0]) if row else None
