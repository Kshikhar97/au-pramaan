"""Live fetch and provenance checks; synthetic discovery stays in memory."""

import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

import httpx

from pramaan import ledger
from pramaan.fetch import fetch, fetch_all


def main() -> None:
    """Check live bytes, update-only provenance, run counts and cache behavior."""
    conn = ledger.connect()
    try:
        before = conn.execute('SELECT COUNT(*) FROM documents').fetchone()[0]
        html = conn.execute("SELECT url FROM documents WHERE kind='html' ORDER BY LENGTH(url) LIMIT 1").fetchone()[0]
        pdf_row = conn.execute("SELECT url FROM documents WHERE kind='pdf' ORDER BY LENGTH(url) LIMIT 1").fetchone()
        assert pdf_row, 'Live discovery must find a PDF before this check can pass'
        pdf = pdf_row[0]
        unknown = 'https://www.au.bank.in/TEST_PRODUCT-pramaan-known-missing-404'
        assert conn.execute('SELECT 1 FROM documents WHERE url=?', (unknown,)).fetchone() is None
        with patch('httpx.Client', side_effect=AssertionError('Unknown URL must not use network')):
            rejected = fetch(unknown, conn=conn)
        assert rejected.error and 'never discovered' in rejected.error
        logs_before = conn.execute('SELECT COUNT(*) FROM crawl_log').fetchone()[0]
        results = fetch_all([html, pdf, unknown], force=True, conn=conn)
        assert results[html].status == 200 and results[html].error is None, results[html].error
        assert results[pdf].status == 200 and results[pdf].body.startswith(b'%PDF-'), results[pdf].error
        assert results[unknown].error and results[unknown].body is None
        with patch('httpx.Client', side_effect=AssertionError('Cache must not use network')):
            for url in (html, pdf):
                cached = fetch(url, conn=conn)
                assert cached.from_cache and cached.body == results[url].body
        assert conn.execute('SELECT COUNT(*) FROM documents').fetchone()[0] == before
        assert conn.execute('SELECT COUNT(*) FROM crawl_log').fetchone()[0] == logs_before + 1
        run = dict(conn.execute('SELECT * FROM crawl_log ORDER BY id DESC LIMIT 1').fetchone())
        assert (run['found'], run['fetched'], run['failed']) == (3, 2, 1) and run['finished_at']
        for url in (html, pdf):
            print(json.dumps(dict(conn.execute('SELECT * FROM documents WHERE url=?', (url,)).fetchone())), flush=True)
        print(json.dumps(run), flush=True)
        assert conn.execute("SELECT COUNT(*) FROM documents WHERE discovered_via='link' AND (kind!='pdf' OR url NOT LIKE '%.pdf')").fetchone()[0] == 0
        conn.commit()
    finally:
        conn.close()

    # Test-only discovery fixtures never enter the real ledger.
    isolated = ledger.connect(':memory:')
    try:
        ledger.upsert_document(isolated, unknown, 'html', 'sitemap')
        missing = fetch(unknown, force=True, conn=isolated)
        assert missing.status == 404 and missing.error and missing.body is None, missing.error
        row = dict(isolated.execute('SELECT * FROM documents').fetchone())
        assert row['http_status'] == 404 and row['raw_path'] is None and row['fetch_error']
        print('Isolated live 404:', json.dumps(row), flush=True)
        with TemporaryDirectory() as directory, patch('pramaan.fetch.RAW_DIR', Path(directory)):
            start = 'https://example.test/TEST_PRODUCT'
            final = 'https://example.test/TEST_PRODUCT-final'
            ledger.upsert_document(isolated, start, 'html', 'llms_txt')
            transport = httpx.MockTransport(lambda request: httpx.Response(200, headers={'content-type': 'text/html'}, content=b'<html>TEST_PRODUCT</html>') if str(request.url) == final else httpx.Response(302, headers={'location': final}))
            client = httpx.Client(transport=transport, follow_redirects=True)
            with patch('httpx.Client', return_value=client):
                result = fetch(start, force=True, conn=isolated)
            assert result.url == final and result.error is None
            row = isolated.execute('SELECT * FROM documents WHERE url=?', (start,)).fetchone()
            assert row['final_url'] == final and row['discovered_via'] == 'llms_txt'
            assert isolated.execute('SELECT 1 FROM documents WHERE url=?', (final,)).fetchone() is None
            with patch('httpx.Client', side_effect=AssertionError('No network')):
                assert fetch(start, conn=isolated).url == final
            failed_client = httpx.Client(transport=httpx.MockTransport(lambda request: httpx.Response(404)))
            with patch('httpx.Client', return_value=failed_client):
                failed = fetch(start, force=True, conn=isolated)
            row = isolated.execute('SELECT * FROM documents WHERE url=?', (start,)).fetchone()
            assert failed.error and all(row[k] is None for k in ('raw_path', 'content_hash', 'fetched_at'))
            assert row['fetch_error'] and row['discovered_via'] == 'llms_txt'
    finally:
        isolated.close()
    print('PASS: live HTML/PDF/404, cache, undiscovered rejection, run counts, redirects, stale-byte clearing and provenance', flush=True)


if __name__ == '__main__':
    main()
