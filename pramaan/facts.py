"""Corpus-wide, row-citable fee subjects, independent of nearest-neighbour ranks."""
import re
import sqlite3
from .verify import normalize


def subject_of(text: str, section: str | None = None) -> str | None:
    """Recognize explicit card replacement subjects; never mix debit and credit."""
    context=normalize((section or '')+' '+text)
    if re.search(r'replac|reissu',context):
        if 'debit card' in context: return 'debit_card.replacement'
        if 'credit card' in context: return 'credit_card.replacement'
    return None


def populate(conn: sqlite3.Connection) -> int:
    """Extract labelled replacement amounts from every cached row, idempotently."""
    conn.execute('CREATE INDEX IF NOT EXISTS idx_facts_subject ON facts(subject)')
    count=0
    rows=conn.execute('SELECT id,text,section FROM chunks').fetchall()
    for row in rows:
        subject=subject_of(row['text'],row['section'])
        if not subject: continue
        for line in row['text'].splitlines():
            if not re.search(r'replac|reissu',line,re.I): continue
            matches=list(re.finditer(r'(?:replacement|reissuance|reissue)[^\n]{0,100}?(?:Rs\.?|INR|\u20b9)\s*([\d,]+(?:\.\d+)?)',line,re.I))
            if not matches: continue
            # Retain the whole printed condition; subsequent amounts may be
            # exemptions, not additional unconditional fees.
            value=matches[0][1].replace(',','')
            if not conn.execute('SELECT 1 FROM facts WHERE chunk_id=? AND subject=? AND value=? AND conditions=?',(row['id'],subject,value,line)).fetchone():
                conn.execute("INSERT INTO facts(chunk_id,kind,subject,value,unit,conditions) VALUES (?,'fee',?,?,'INR',?)",(row['id'],subject,value,line));count+=1
    conn.commit();return count


def for_subject(conn: sqlite3.Connection,subject: str) -> list[dict]:
    """Read every document stating this subject, retaining all dates and paths."""
    return [dict(r) for r in conn.execute('SELECT f.*,c.text,c.section,c.document_id,d.url,d.title,d.effective_date,d.last_checked,d.http_status,d.path_class FROM facts f JOIN chunks c ON c.id=f.chunk_id JOIN documents d ON d.id=c.document_id WHERE f.subject=? ORDER BY f.id',(subject,))]
