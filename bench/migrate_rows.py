"""Re-extract cached table rows without reparsing PDFs or re-embedding unchanged text."""
import json
from pathlib import Path
from pramaan import ledger
from pramaan.extraction import Chunk,insert_chunks
from pramaan.table_rows import records,markdown_rows


def main() -> None:
    """Change table-bearing documents only, preserving original geometry in SQL."""
    c=ledger.connect()
    c.execute('CREATE TABLE IF NOT EXISTS row_layout_sources (source_id INTEGER PRIMARY KEY,page INTEGER,words_json TEXT NOT NULL,source_text TEXT NOT NULL)')
    c.execute('CREATE TABLE IF NOT EXISTS row_migrations (document_id INTEGER PRIMARY KEY,finished_at TEXT)')
    c.execute('CREATE TABLE IF NOT EXISTS chunk_citations (chunk_id INTEGER PRIMARY KEY REFERENCES chunks(id) ON DELETE CASCADE,evidence_json TEXT NOT NULL)')
    docs=c.execute("SELECT DISTINCT document_id FROM chunks WHERE text LIKE '|%' OR text LIKE '%\n|%' ORDER BY document_id").fetchall()
    changed=0
    for (doc,) in docs:
        if c.execute('SELECT 1 FROM row_migrations WHERE document_id=?',(doc,)).fetchone(): continue
        old=c.execute('SELECT * FROM chunks WHERE document_id=? ORDER BY ordinal,id',(doc,)).fetchall()
        new=[]
        paragraph_layouts={}
        with c:
            for row in old:
                layout=c.execute('SELECT * FROM chunk_layout WHERE chunk_id=?',(row['id'],)).fetchone()
                if not layout:
                    layout=c.execute('SELECT l.* FROM chunk_layout l JOIN chunk_layout_links x ON x.source_chunk_id=l.chunk_id WHERE x.chunk_id=?',(row['id'],)).fetchone()
                page=layout['page'] if layout else None
                table=markdown_rows(row['text'])
                if table:
                    c.execute('INSERT OR IGNORE INTO row_layout_sources VALUES (?,?,?,?)',(row['id'],page,layout['words_json'] if layout else '[]',row['text']))
                    prefix=row['text'].splitlines()[0]
                    inherited=row['section'] if prefix==row['section'] and not prefix.startswith('|') else None
                    for record in records(table,inherited):
                        record.update(source_id=row['id'],page=page)
                        new.append(Chunk(record['section'],len(new),record['text'],row['char_start'],citation=record))
                else:
                    if layout: paragraph_layouts[row['text']]=(page,layout['words_json'])
                    new.append(Chunk(row['section'],len(new),row['text'],row['char_start']))
            if [(r['section'],r['text']) for r in old]!=[(r.section,r.text) for r in new]:
                insert_chunks(c,doc,new)
                for row in c.execute('SELECT id,text FROM chunks WHERE document_id=?',(doc,)).fetchall():
                    if row['text'] in paragraph_layouts:
                        c.execute('INSERT INTO chunk_layout VALUES (?,?,?)',(row['id'],*paragraph_layouts[row['text']]))
                changed+=1
            c.execute('INSERT INTO row_migrations VALUES (?,?)',(doc,ledger.now()))
        print(json.dumps({'document':doc,'old_chunks':len(old),'new_chunks':len(new),'changed_documents':changed}),flush=True)
    result={'changed_documents':changed,'total_chunks':c.execute('SELECT COUNT(*) FROM chunks').fetchone()[0],'reused_embeddings':c.execute('SELECT COUNT(embedding) FROM chunks').fetchone()[0],'pending_embeddings':c.execute('SELECT COUNT(*) FROM chunks WHERE embedding IS NULL').fetchone()[0]}
    Path('data/raw/row_migration_report.json').write_text(json.dumps(result,indent=2))
    print(json.dumps(result),flush=True)
    c.close()


if __name__=='__main__': main()
