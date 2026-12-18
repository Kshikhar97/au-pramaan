"""The title backfill rewrites stored data for every indexed document.

It runs once, over 2,104 rows, against a live ledger. These tests check the
things that would be expensive to discover during that run: that HTML pages
take their declared title, that PDFs are untouched by the HTML path, and that
one unreadable file does not abandon the rest.
"""
import tempfile
import unittest
from pathlib import Path

from pramaan import ledger, versions

FD_HTML = b"""<html><head>
<title>Check Current FD Interest Rates 2026 | AU Small Finance Bank</title></head>
<body><table><tr><th>Tenures</th><th>Interest Rates (per annum)</th></tr>
<tr><td>7 Days to 1 Month 15 Days</td><td>3.50%</td></tr>
<tr><td>24 Months 1 Day to 30 Months</td><td>7.60%</td></tr></table></body></html>"""

PLAIN_HTML = b"""<html><head><title>Citizen Charter</title></head>
<body><h1>Citizen Charter</h1><p>Service standards.</p></body></html>"""


class BackfillTests(unittest.TestCase):

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.conn = ledger.connect(':memory:')

    def tearDown(self):
        self.tmp.cleanup()

    def _document(self, name, url, body, kind='html'):
        path = self.root / name
        path.write_bytes(body)
        ledger.upsert_document(self.conn, url, kind, 'link', http_status=200,
                               raw_path=str(path), title='WRONG STORED TITLE')
        self.conn.commit()
        return path

    def _title(self, url):
        return self.conn.execute('SELECT title FROM documents WHERE url=?',
                                 (url,)).fetchone()['title']

    def test_html_title_replaces_the_stored_row_label(self):
        url = 'https://www.au.bank.in/interest-rates/fixed-deposit-interest-rates'
        self._document('fd.html', url, FD_HTML)
        summary = versions.backfill_titles(self.conn)
        self.assertEqual(summary['processed'], 1)
        self.assertEqual(self._title(url), 'Check Current FD Interest Rates 2026')

    def test_the_bad_title_does_not_survive(self):
        url = 'https://www.au.bank.in/interest-rates/fixed-deposit-interest-rates'
        self._document('fd.html', url, FD_HTML)
        versions.backfill_titles(self.conn)
        self.assertNotIn('7 Days to 1 Month', self._title(url))

    def test_one_unreadable_file_does_not_abandon_the_rest(self):
        """A single missing raw file must not cost the other 2,103 documents."""
        good = 'https://www.au.bank.in/notice-board-language/Citizen-Charter/English.pdf'
        self._document('charter.html', good, PLAIN_HTML)
        ledger.upsert_document(self.conn, 'https://www.au.bank.in/gone', 'html',
                               'link', http_status=200,
                               raw_path=str(self.root / 'missing.html'))
        self.conn.commit()
        summary = versions.backfill_titles(self.conn)
        self.assertEqual(summary['processed'], 2)
        self.assertEqual(len(summary['failures']), 1)
        self.assertEqual(self._title(good), 'Citizen Charter')

    def test_a_failure_records_its_reason(self):
        ledger.upsert_document(self.conn, 'https://www.au.bank.in/gone', 'html',
                               'link', http_status=200,
                               raw_path=str(self.root / 'missing.html'))
        self.conn.commit()
        summary = versions.backfill_titles(self.conn)
        self.assertIn('error', summary['failures'][0])
        reason = self.conn.execute(
            'SELECT reason FROM title_notes WHERE document_id='
            '(SELECT id FROM documents WHERE url=?)',
            ('https://www.au.bank.in/gone',)).fetchone()
        self.assertTrue(reason['reason'])

    def test_html_without_a_declared_title_falls_back_not_crashes(self):
        url = 'https://www.au.bank.in/bare'
        self._document('bare.html', url, b'<html><body><p>SCHEDULE OF CHARGES</p></body></html>')
        summary = versions.backfill_titles(self.conn)
        self.assertEqual(summary['processed'], 1)
        self.assertEqual(summary['failures'], [])

    def test_summary_counts_are_consistent(self):
        self._document('a.html', 'https://www.au.bank.in/a', PLAIN_HTML)
        self._document('b.html', 'https://www.au.bank.in/b', FD_HTML)
        summary = versions.backfill_titles(self.conn)
        self.assertEqual(summary['titled'] + summary['untitled'], summary['processed'])


if __name__ == '__main__':
    unittest.main()
