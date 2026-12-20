"""Account for every fetched document, so three slides cannot claim three totals.

The deck said 736 documents were "fetched and indexed", the admin page said 567
were indexed, and the limitations slide said 226 had no text layer. All three
were read off the ledger and no two of them agree: 736 - 567 is 169, not 226.

They disagree because each counts a different thing and none of them says so.
`indexed_documents` counts documents with at least one chunk. `scanned_documents`
counts PDFs whose extraction_confidence is 0 — with no http_status filter, so a
PDF that was discovered and never fetched is counted as one with no text layer.
A number that includes documents we never opened cannot be evidence about what
was inside them.

This prints the decomposition with each bucket named, so a figure on a slide can
be traced to the query that produced it.

    python -m bench.reconcile
    python -m bench.reconcile --json
"""
from __future__ import annotations

import argparse
import json
import re

from pramaan import ledger

FETCHED = 'http_status BETWEEN 200 AND 299'
NO_CHUNK = 'NOT EXISTS (SELECT 1 FROM chunks c WHERE c.document_id = documents.id)'


def counts(conn) -> dict:
    """Every bucket a fetched document can fall into, and nothing overlapping."""
    one = lambda sql: conn.execute(sql).fetchone()[0]
    fetched = one(f'SELECT COUNT(*) FROM documents WHERE {FETCHED}')
    indexed = one('SELECT COUNT(DISTINCT document_id) FROM chunks')
    result = {
        'discovered': one('SELECT COUNT(*) FROM documents'),
        'never_fetched': one('SELECT COUNT(*) FROM documents WHERE http_status IS NULL'),
        'refused': one('SELECT COUNT(*) FROM documents WHERE http_status = 403'),
        'fetched': fetched,
        'indexed': indexed,
        'fetched_without_a_chunk': one(
            f'SELECT COUNT(*) FROM documents WHERE {FETCHED} AND {NO_CHUNK}'),
        # What the admin page calls "No text layer" today.
        'confidence_zero_pdfs_any_state': one(
            "SELECT COUNT(*) FROM documents WHERE kind='pdf' AND extraction_confidence = 0"),
        # The same count restricted to documents we actually opened, which is the
        # only population a claim about text layers can be made about.
        'confidence_zero_pdfs_fetched': one(
            f"SELECT COUNT(*) FROM documents WHERE kind='pdf' "
            f'AND extraction_confidence = 0 AND {FETCHED}'),
        'confidence_zero_pdfs_with_chunks': one(
            f"SELECT COUNT(*) FROM documents WHERE kind='pdf' "
            f'AND extraction_confidence = 0 AND NOT ({NO_CHUNK})'),
        'chunks': one('SELECT COUNT(*) FROM chunks'),
        'awaiting_embedding': one('SELECT COUNT(*) FROM chunks WHERE embedding IS NULL'),
    }
    result['fetched_by_route'] = {
        f"{row['discovered_via']}/{row['kind']}": row['n'] for row in conn.execute(
            f'SELECT discovered_via, kind, COUNT(*) n FROM documents '
            f'WHERE {FETCHED} GROUP BY discovered_via, kind ORDER BY n DESC')}
    if conn.execute("SELECT 1 FROM sqlite_master WHERE name='extraction_notes'").fetchone():
        result['dated'] = one('SELECT COUNT(*) FROM documents WHERE effective_date IS NOT NULL')
        result['dated_by_confidence'] = {
            str(row['date_confidence']): row['n'] for row in conn.execute(
                'SELECT n.date_confidence, COUNT(*) n FROM documents d '
                'JOIN extraction_notes n ON n.document_id = d.id '
                'WHERE d.effective_date IS NOT NULL '
                'GROUP BY n.date_confidence ORDER BY n.date_confidence DESC')}
    # Devanagari is counted in Python: SQLite has no unicode-range matching, and
    # a GLOB that looks like it does would silently count the wrong thing.
    conn.create_function('devanagari', 1,
                         lambda s: 1 if s and re.search(r'[\u0900-\u097f]', s) else 0)
    result['devanagari_documents'] = one(
        'SELECT COUNT(DISTINCT document_id) FROM chunks WHERE devanagari(text) = 1')
    result['by_kind_without_a_chunk'] = {
        f"{row['kind']}/{'confidence 0' if row['zero'] else 'confidence above 0'}": row['n']
        for row in conn.execute(
            f'SELECT kind, extraction_confidence = 0 AS zero, COUNT(*) n FROM documents '
            f'WHERE {FETCHED} AND {NO_CHUNK} GROUP BY kind, zero ORDER BY n DESC')}
    # The reconciliation itself. If this does not hold, the buckets are wrong,
    # not the ledger, and nothing below should reach a slide.
    result['reconciles'] = fetched - indexed == result['fetched_without_a_chunk']
    return result


def report(c: dict) -> str:
    lines = [
        f"discovered                       {c['discovered']:>6}",
        f"  never fetched                  {c['never_fetched']:>6}",
        f"  refused (403)                  {c['refused']:>6}",
        f"fetched (HTTP 2xx)               {c['fetched']:>6}   <- the deck's corpus figure",
        f"  indexed (>= 1 chunk)           {c['indexed']:>6}   <- the admin page's figure",
        f"  fetched but no chunk           {c['fetched_without_a_chunk']:>6}",
        '',
        'fetched but no chunk, by kind and extraction confidence:',
    ]
    lines += [f"  {name:<30} {n:>6}" for name, n in c['by_kind_without_a_chunk'].items()]
    lines += [
        '',
        'what "No text layer" counts today:',
        f"  confidence 0 PDFs, any state   {c['confidence_zero_pdfs_any_state']:>6}"
        '   <- the limitations slide\'s figure',
        f"  of those, actually fetched     {c['confidence_zero_pdfs_fetched']:>6}"
        '   <- the only defensible claim',
        f"  of those, indexed anyway       {c['confidence_zero_pdfs_with_chunks']:>6}",
        '',
        '',
        'fetched by discovery route:',
    ]
    lines += [f"  {name:<30} {n:>6}" for name, n in c['fetched_by_route'].items()]
    if 'dated' in c:
        lines += ['', f"documents carrying an effective date {c['dated']:>6}"]
        lines += [f"  date confidence {conf:<14} {n:>6}"
                  for conf, n in c['dated_by_confidence'].items()]
    lines += [
        '',
        f"documents with Devanagari text   {c['devanagari_documents']:>6}",
        '',
        f"chunks                           {c['chunks']:>6}"
        '   <- the architecture slide\'s passage count',
        f"  awaiting embedding             {c['awaiting_embedding']:>6}",
        '',
        # Derived from the three numbers printed above, not from the flag stored
        # alongside them. A verdict that reads a value computed at the same time,
        # from the same place, as the figures it is vouching for is not a check.
        'reconciles: ' + ('yes' if c['fetched'] - c['indexed'] == c['fetched_without_a_chunk']
                          else 'NO — fetched minus indexed does not equal the no-chunk count'),
    ]
    return '\n'.join(lines)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('--json', action='store_true', help='emit the raw counts')
    args = parser.parse_args()
    conn = ledger.connect()
    try:
        c = counts(conn)
    finally:
        conn.close()
    print(json.dumps(c, indent=2) if args.json else report(c))


if __name__ == '__main__':
    main()
