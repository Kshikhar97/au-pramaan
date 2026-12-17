"""Source-backed product enumeration; never nearest-neighbour product guessing."""
import re,sqlite3
from pathlib import Path
from urllib.parse import urlparse,urljoin
from selectolax.lexbor import LexborHTMLParser
from . import ledger
from .compose import Answer,_citation
from .verify import Evidence,verify_facts
from .statements import extract

SCHEMA='''CREATE TABLE IF NOT EXISTS product_sources(
 product_id INTEGER PRIMARY KEY REFERENCES products(id),document_id INTEGER NOT NULL REFERENCES documents(id),
 anchor_text TEXT NOT NULL,anchor_href TEXT NOT NULL);'''

def category_of(name: str,url: str) -> str | None:
    """Classify a named official account link, never a generic action link."""
    host=urlparse(url).hostname or '';path=urlparse(url).path.casefold()
    if not (host=='au.bank.in' or host.endswith('.au.bank.in')) or not re.match(r'^AU\s+',name,re.I):return None
    if 'savings' in name.casefold() or re.search(r'/savings-account/.+',path):return 'savings'
    if re.search(r'/current-account/.+',path) or re.search(r'\bcurrent account\b',name,re.I):return 'current'
    return None

def populate(conn: sqlite3.Connection) -> int:
    """Capture product identities from official cached links, with provenance.

    Navigation is not embedded as answer evidence. A typed catalogue assertion
    is restricted to the product name, category and its published target URL.
    """
    conn.executescript(SCHEMA);links={}
    for d in conn.execute("SELECT id,url,raw_path FROM documents WHERE kind='html' AND raw_path IS NOT NULL"):
        tree=LexborHTMLParser(Path(d['raw_path']).read_bytes())
        for a in tree.css('a[href]'):
            name=' '.join(a.text(separator=' ',strip=True).split());target=urljoin(d['url'],a.attributes['href']).split('?')[0];category=category_of(name,target)
            if category is None:continue
            score=(int(category in name.casefold()),len(name))
            if target not in links or score>links[target][0]:links[target]=(score,name,category,d['id'])
    for target,(_,name,category,document_id) in links.items():
        existing=conn.execute('SELECT id FROM products WHERE page_url=?',(target,)).fetchone()
        if existing:
            product_id=existing[0];conn.execute('UPDATE products SET name=?,category=? WHERE id=?',(name,category,product_id))
        else:
            cur=conn.execute('INSERT INTO products(name,category,page_url) VALUES (?,?,?)',(name,category,target));product_id=cur.lastrowid
        conn.execute('INSERT OR REPLACE INTO product_sources VALUES (?,?,?,?)',(product_id,document_id,name,target))
    conn.commit();return len(links)

def handles(question: str) -> bool:
    """Reserve catalogue availability, suitability and product identity comparison."""
    q=question.casefold()
    return 'suitable' in q or 'compare' in q or bool(re.search(r'(?:what|which).{0,30}accounts?.{0,35}(?:available|offer)|what.{0,15}accounts?.{0,15}(?:have|provide)',q))

def answer(question: str,conn: sqlite3.Connection) -> Answer:
    """Enumerate products directly; numerical feature comparisons fail explicitly."""
    has_sources=conn.execute("SELECT 1 FROM sqlite_master WHERE name='product_sources'").fetchone()
    if not has_sources:return Answer('The source-backed product catalogue is not populated. Please use AU’s official product pages.','cannot_confirm')
    rows=[dict(r) for r in conn.execute('SELECT p.*,d.url AS source_url,d.title AS source_title,d.last_checked,s.anchor_text,s.anchor_href FROM products p JOIN product_sources s ON s.product_id=p.id JOIN documents d ON d.id=s.document_id ORDER BY p.name COLLATE NOCASE')]
    q=question.casefold();suitable='suitable' in q;comparison='compare' in q
    if comparison and 'relevant' not in q:pass
    elif suitable or 'savings' in q or ('relevant' in q and comparison):rows=[r for r in rows if r['category']=='savings']
    elif 'current' in q:rows=[r for r in rows if r['category']=='current']
    mentioned=[]
    for r in rows:
        tokens=[w for w in re.findall(r'\w+',r['name'].casefold()) if w not in {'au','savings','account'}]
        if tokens and all(re.search(r'\b'+re.escape(w)+r'\b',q) for w in tokens):mentioned.append(r)
    named=comparison and len(mentioned)==2
    if named:rows=mentioned
    if not rows:return Answer('I cannot confirm products in that category from the captured catalogue. Please check AU’s official product pages.','cannot_confirm')
    evidence=[Evidence(r['anchor_text'],r['source_url'],None,last_checked=r['last_checked'],title=r['source_title'],fused_score=1.0,live=True,row={'catalogue_entry':{'name':r['name'],'category':r['category'],'page_url':r['anchor_href']}},extraction_confidence=1.0) for r in rows]
    facts=[f for e in evidence for f in extract(e) if f.kind=='catalogue_product'];check=verify_facts(facts,evidence)
    if not check.passed:return Answer('I cannot verify the captured product names. Please check AU’s official product pages.','cannot_confirm',verification_failures=[{'unmatched':check.unmatched}])
    names=', '.join(r['name'] for r in rows)
    if named:
        descriptions='; '.join(r['name']+' is listed as a '+r['category']+' account' for r in rows)
        text=descriptions+'. The catalogue does not establish their fee or balance differences; use the linked product pages for those details.'
        status='answered'
    else:
        text='Published account options include '+names+'. '
        if suitable:text+='These are product options, not a personal recommendation. Which matters most to you: balance requirements, fees or features?';status='clarify'
        elif comparison:text+='Which two would you like to compare?';status='clarify'
        else:text+='The linked product pages show the individual account details.';status='answered'
    citations=[{**_citation(e),'product_url':r['page_url']} for e,r in zip(evidence,rows)]
    return Answer(text,status,citations,True,1,claims_checked=len(facts),facts=facts)
