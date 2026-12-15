"""Repair cached rows affected by duplicate-value column matching, incrementally."""
import json
from pramaan import ledger
from pramaan.table_rows import records,markdown_rows


def main() -> None:
    """Reconstruct only ambiguous rows from retained source-table cells."""
    c=ledger.connect();c.execute('PRAGMA busy_timeout=30000')
    affected=[]
    for row in c.execute('SELECT chunk_id,evidence_json FROM chunk_citations'):
        evidence=json.loads(row['evidence_json'])
        values=[cell['value'] for cell in evidence.get('cells',[])]
        headers=[h for h in evidence.get('headers',[]) if h]
        if headers and len(headers)!=len(values)+1 and len(set(values))<len(values):
            affected.append((row['chunk_id'],evidence))
    changed=0;documents=set()
    with c:
        for chunk_id,evidence in affected:
            source=c.execute('SELECT source_text FROM row_layout_sources WHERE source_id=?',(evidence['source_id'],)).fetchone()[0]
            prefix=source.splitlines()[0]
            inherited=evidence['section'] if prefix==evidence['section'] and not prefix.startswith('|') else None
            fresh=next(row for row in records(markdown_rows(source),inherited) if row['row_index']==evidence['row_index'])
            old=c.execute('SELECT document_id,text,section FROM chunks WHERE id=?',(chunk_id,)).fetchone()
            if old['text']!=fresh['text']:
                c.execute('UPDATE chunks SET text=?,section=?,embedding=NULL WHERE id=?',(fresh['text'],fresh['section'],chunk_id))
                changed+=1;documents.add(old['document_id'])
            evidence.update(fresh)
            c.execute('UPDATE chunk_citations SET evidence_json=? WHERE chunk_id=?',(json.dumps(evidence),chunk_id))
    print(json.dumps({'audited_ambiguous_rows':len(affected),'changed_rows':changed,'changed_documents':sorted(documents)}),flush=True)
    c.close()


if __name__=='__main__': main()
