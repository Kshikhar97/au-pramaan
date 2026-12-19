"""One command that reports everything Claude needs from the live ledger.

Writes ledger_docs.csv (one row per document) and prints a short report:
the escalation destinations contacts.resolve can actually find, a spot-check
of the titles the backfill rewrote, and the corpus split by discovery route.

    python -m bench.export_docs
"""
from __future__ import annotations

import csv
import json
from pathlib import Path

from pramaan import contacts, ledger

OUT = Path('ledger_docs.csv')
COLUMNS = ('url', 'title', 'discovered_via', 'kind', 'http_status',
           'effective_date', 'extraction_confidence', 'path_class')


def main() -> None:
    conn = ledger.connect()
    try:
        rows = list(conn.execute(f"SELECT {','.join(COLUMNS)} FROM documents"))
        with OUT.open('w', newline='', encoding='utf-8') as handle:
            writer = csv.writer(handle)
            writer.writerow(COLUMNS)
            writer.writerows(tuple(r[c] for c in COLUMNS) for r in rows)
        print(f'Wrote {OUT.resolve()} with {len(rows)} documents\n')

        print('=== escalation destinations found in the corpus ===')
        print(json.dumps(contacts.diagnose(conn), indent=2, ensure_ascii=False)[:4000])

        print('\n=== title spot-check: pages whose titles the backfill should have fixed ===')
        for pattern in ('%fixed-deposit-interest-rates%', '%rates-at-a-quick-glance%',
                        '%Debit-Card-SOC%', '%citizen-charter%', '%grievance%'):
            for row in conn.execute(
                    'SELECT url,title FROM documents WHERE url LIKE ? LIMIT 2', (pattern,)):
                print(f'  {row["title"]!r}\n      {row["url"]}')

        print('\n=== corpus by discovery route ===')
        for row in conn.execute(
                'SELECT discovered_via,kind,COUNT(*) n FROM documents '
                'WHERE http_status BETWEEN 200 AND 299 GROUP BY discovered_via,kind '
                'ORDER BY n DESC'):
            print(f'  {row["discovered_via"]:<12} {row["kind"]:<6} {row["n"]}')
    finally:
        conn.close()


if __name__ == '__main__':
    main()
