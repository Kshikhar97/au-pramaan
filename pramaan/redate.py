"""Refresh date evidence from cached first pages without fetching or rechunking."""

import json
import logging
from pathlib import Path

import pdfplumber

from . import ledger
from .extraction import record_date
from .extract_html import extract as extract_html


def main() -> None:
    """Re-evaluate dates for the cached corpus and print date-confidence counts."""
    logging.getLogger('pdfminer').setLevel(logging.ERROR)
    conn = ledger.connect()
    failures = []
    try:
        rows = conn.execute("SELECT * FROM documents WHERE raw_path IS NOT NULL AND http_status BETWEEN 200 AND 299 AND fetch_error IS NULL ORDER BY url").fetchall()
        before = conn.execute('SELECT COUNT(*) FROM documents WHERE effective_date IS NOT NULL').fetchone()[0]
        for index, row in enumerate(rows, 1):
            try:
                with conn:
                    if row['kind'] == 'pdf':
                        with pdfplumber.open(row['raw_path'], pages=[1]) as document:
                            if not document.pages:
                                raise ValueError('PDF has no first page')
                            text = document.pages[0].extract_text(layout=True)
                            # None is an actual absence of extractable text; best()
                            # records the reason or a filename fallback explicitly.
                            record_date(conn, row['id'], text if text is not None else '', row['url'])
                    else:
                        extract_html(row['id'], Path(row['raw_path']).read_bytes(), row['url'], conn=conn)
            except Exception as exc:
                error = f'{type(exc).__name__}: {exc}'
                failures.append({'url': row['url'], 'error': error})
                with conn:
                    ledger.record_effective_date(conn, row['id'], None, None)
                    conn.execute('UPDATE extraction_notes SET date_reason=?,date_confidence=NULL WHERE document_id=?', (error, row['id']))
                print(json.dumps(failures[-1]), flush=True)
            if index % 50 == 0 or index == len(rows):
                print(f'Dates processed: {index}/{len(rows)}', flush=True)
        distribution = [dict(row) for row in conn.execute('SELECT n.date_confidence, COUNT(*) AS documents FROM documents d JOIN extraction_notes n ON n.document_id=d.id WHERE d.effective_date IS NOT NULL GROUP BY n.date_confidence ORDER BY n.date_confidence DESC')]
        report = {'processed': len(rows), 'previous_non_null': before,
                  'non_null': sum(row['documents'] for row in distribution),
                  'confidence_ge_0_9': sum(row['documents'] for row in distribution if row['date_confidence'] is not None and row['date_confidence'] >= 0.9),
                  'confidence_0_45': sum(row['documents'] for row in distribution if row['date_confidence'] == 0.45),
                  'distribution': distribution, 'failures': failures}
        Path('data/raw/date_report.json').write_text(json.dumps(report, indent=2))
        print(json.dumps(report, indent=2), flush=True)
    finally:
        conn.close()


if __name__ == '__main__':
    main()
