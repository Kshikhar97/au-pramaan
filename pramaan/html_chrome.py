"""Learn repeated HTML blocks across cached pages; never use marketing-word lists."""
from collections import Counter
import json,math,re
from pathlib import Path
from selectolax.lexbor import LexborHTMLParser
from . import ledger

PATH=ledger.DB_PATH.parent/'raw'/'html_chrome.json'

def normalize(text: str) -> str:
    """Compare text across DOM boundaries without punctuation/case differences."""
    return ' '.join(re.findall(r'\w+',text.casefold()))

def learn(pages: list[bytes], share: float=.6) -> dict:
    """Count each block once per page; require at least two independent pages."""
    counts=Counter()
    for html in pages:
        tree=LexborHTMLParser(html)
        for node in tree.css('script,style'):node.decompose()
        blocks={normalize(node.text(separator=' ',strip=True)) for node in tree.css('*')}
        counts.update(b for b in blocks if 2<=len(b)<=1800)
    minimum=max(2,math.ceil(len(pages)*share))
    return {'pages':len(pages),'share':share,'minimum_pages':minimum,'blocks':{b:n for b,n in counts.items() if n>=minimum}}

def load() -> set[str]:
    """Load the auditable learned corpus vocabulary; absent training is explicit."""
    return set(json.loads(PATH.read_text(encoding='utf-8'))['blocks']) if PATH.exists() else set()

def clean_cached() -> dict:
    """Re-extract affected indexed HTML only; new unindexed pages remain deferred."""
    from . import extract_html
    from .extraction import insert_chunks
    c=ledger.connect()
    try:
        docs=[dict(r) for r in c.execute("SELECT id,url,raw_path FROM documents WHERE kind='html' AND raw_path IS NOT NULL")]
        training=learn([Path(d['raw_path']).read_bytes() for d in docs])
        PATH.write_text(json.dumps(training,ensure_ascii=False,indent=2),encoding='utf-8')
        changed=[]
        for d in docs:
            old=c.execute('SELECT section,text FROM chunks WHERE document_id=? ORDER BY ordinal,id',(d['id'],)).fetchall()
            if not old:continue
            chunks=extract_html.extract(d['id'],Path(d['raw_path']).read_bytes(),d['url'],conn=c)
            if [(r['section'],r['text']) for r in old]!=[(r.section,r.text) for r in chunks]:
                insert_chunks(c,d['id'],chunks)
                changed.append({'document_id':d['id'],'old_chunks':len(old),'new_chunks':len(chunks)})
        c.commit()
        pending=sum(c.execute('SELECT COUNT(*) FROM chunks WHERE document_id=? AND embedding IS NULL',(d['document_id'],)).fetchone()[0] for d in changed)
        return {'training_pages':len(docs),'repeated_blocks':len(training['blocks']),'changed':changed,'pending_embeddings':pending}
    finally:c.close()
