"""Verify extraction on live rate sheets and all locally fetched PDFs."""
import json
from pathlib import Path
from pramaan import ledger
from pramaan.fetch import fetch
from pramaan.extract_pdf import extract as extract_pdf, insert_chunks
from pramaan.extract_html import extract as extract_html


def main() -> None:
    """Fetch the supplied references, extract cached documents and report dates."""
    paths = [
        '/notice-board-language/rates-at-a-quick-glance/English.pdf',
        '/content-fragmnets/pdf/service-fees/Rates-at-a-Glance.pdf',
        '/content-fragmnets/pdf/service-fees/old/Rates-at-a-Glance.pdf',
    ]
    expected = ['2026-10-01', '2026-01-12', '2025-12-12']
    conn = ledger.connect()
    try:
        # These URLs were explicitly supplied by the user in the brief. Record
        # that discovery separately; the fetcher itself can never insert rows.
        for path in paths:
            url = 'https://www.au.bank.in' + path
            if conn.execute('SELECT 1 FROM documents WHERE url=?', (url,)).fetchone() is None:
                ledger.upsert_document(conn, url, 'pdf', 'link')
                run = ledger.start_crawl(conn, 'Explicit user-provided library PDF reference: ' + url)
                ledger.finish_crawl(conn, run, found=1)
        conn.commit()
        for path in paths:
            result = fetch('https://www.au.bank.in' + path, conn=conn)
            assert result.error is None, result.error
        conn.commit()
        rows = conn.execute("SELECT * FROM documents WHERE kind='pdf' AND raw_path IS NOT NULL AND http_status BETWEEN 200 AND 299").fetchall()
        for row in rows:
            chunks = extract_pdf(row['id'], Path(row['raw_path']).read_bytes(), row['url'], conn=conn)
            insert_chunks(conn, row['id'], chunks)
            assert all(w.get('x0') is not None and w.get('top') is not None for c in chunks for w in c.words)
            conn.commit()
        for path, value in zip(paths, expected):
            row = dict(conn.execute('SELECT url,effective_date,effective_date_raw,extraction_confidence FROM documents WHERE url=?', ('https://www.au.bank.in' + path,)).fetchone())
            print(json.dumps(row), flush=True)
            assert row['effective_date'] == value, row
        count = conn.execute("SELECT COUNT(*) FROM documents WHERE kind='pdf' AND raw_path IS NOT NULL AND http_status BETWEEN 200 AND 299 AND extraction_confidence=0.0").fetchone()[0]
        print(json.dumps({'fetched_pdfs': len(rows), 'extraction_confidence_zero': count}), flush=True)
        html = conn.execute("SELECT * FROM documents WHERE kind='html' AND raw_path IS NOT NULL LIMIT 1").fetchone()
        if html:
            chunks = extract_html(html['id'], Path(html['raw_path']).read_bytes(), html['url'], conn=conn)
            insert_chunks(conn, html['id'], chunks)
            conn.commit()
            print('Live HTML chunks:', len(chunks), flush=True)
    finally:
        conn.close()


if __name__ == '__main__':
    main()
