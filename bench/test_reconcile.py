"""Three slides quoted three corpus totals and no two of them agreed.

736 fetched, 567 indexed, 226 with no text layer. 736 minus 567 is 169. The gap
was not a wrong query; it was three queries over three different populations,
each reported as though it described the corpus. These tests pin the buckets so
a figure on a slide has one meaning.
"""
import sqlite3
import unittest

from bench import reconcile


def _ledger(documents, chunked=(), text='Replacement charge Rs 200.'):
    """A ledger holding just enough for the counts: documents and their chunks.

    Each document is (id, kind, http_status, extraction_confidence) and may carry
    a fifth element, discovered_via, defaulting to 'link'.
    """
    conn = sqlite3.connect(':memory:')
    conn.row_factory = sqlite3.Row
    conn.execute('CREATE TABLE documents (id INTEGER PRIMARY KEY, kind TEXT, '
                 'http_status INTEGER, extraction_confidence REAL, '
                 "discovered_via TEXT NOT NULL DEFAULT 'link', effective_date TEXT)")
    conn.execute('CREATE TABLE chunks (id INTEGER PRIMARY KEY, document_id INTEGER, '
                 'text TEXT, embedding BLOB)')
    conn.executemany(
        'INSERT INTO documents (id,kind,http_status,extraction_confidence,discovered_via) '
        'VALUES (?,?,?,?,?)',
        [(d + ('link',))[:5] for d in documents])
    conn.executemany('INSERT INTO chunks (document_id,text,embedding) VALUES (?,?,?)',
                     [(doc_id, text, b'x') for doc_id in chunked])
    return conn


class ReconcileTests(unittest.TestCase):

    def test_fetched_minus_indexed_is_accounted_for(self):
        """The whole point: no document falls out of the sum unexplained."""
        conn = _ledger([(1, 'pdf', 200, 1.0), (2, 'pdf', 200, 0.0),
                        (3, 'pdf', 200, 0.0), (4, 'pdf', None, 0.0)], chunked=[1])
        c = reconcile.counts(conn)
        self.assertEqual(c['fetched'], 3)
        self.assertEqual(c['indexed'], 1)
        self.assertEqual(c['fetched_without_a_chunk'], 2)
        self.assertTrue(c['reconciles'])

    def test_an_unfetched_pdf_is_not_evidence_about_its_text_layer(self):
        """Document 4 was never opened, so it cannot be counted as scanned.

        This is the discrepancy itself: the admin page's counter has no
        http_status filter, so it reported documents nobody had looked inside.
        """
        conn = _ledger([(1, 'pdf', 200, 0.0), (2, 'pdf', None, 0.0),
                        (3, 'pdf', None, 0.0), (4, 'pdf', 403, 0.0)])
        c = reconcile.counts(conn)
        self.assertEqual(c['confidence_zero_pdfs_any_state'], 4)
        self.assertEqual(c['confidence_zero_pdfs_fetched'], 1)

    def test_a_refused_page_is_counted_as_refused_not_as_empty(self):
        conn = _ledger([(1, 'pdf', 403, 0.0), (2, 'html', 200, 1.0)], chunked=[2])
        c = reconcile.counts(conn)
        self.assertEqual(c['refused'], 1)
        self.assertEqual(c['fetched'], 1)
        self.assertEqual(c['fetched_without_a_chunk'], 0)

    def test_the_no_chunk_split_names_kind_and_confidence(self):
        """Scanned images and extraction failures are different problems."""
        conn = _ledger([(1, 'pdf', 200, 0.0), (2, 'pdf', 200, 0.0),
                        (3, 'html', 200, 0.9)])
        split = reconcile.counts(conn)['by_kind_without_a_chunk']
        self.assertEqual(split['pdf/confidence 0'], 2)
        self.assertEqual(split['html/confidence above 0'], 1)

    def test_the_report_marks_which_figure_each_slide_quoted(self):
        conn = _ledger([(1, 'pdf', 200, 1.0)], chunked=[1])
        text = reconcile.report(reconcile.counts(conn))
        self.assertIn("the deck's corpus figure", text)
        self.assertIn("the admin page's figure", text)
        self.assertIn('reconciles: yes', text)

    def test_devanagari_is_matched_by_codepoint_not_by_a_glob(self):
        """SQLite has no unicode ranges, so a GLOB would quietly count the wrong rows."""
        conn = _ledger([(1, 'pdf', 200, 1.0)], chunked=[1],
                       text='डेबिट कार्ड बदलने का शुल्क')
        self.assertEqual(reconcile.counts(conn)['devanagari_documents'], 1)
        roman = _ledger([(1, 'pdf', 200, 1.0)], chunked=[1],
                        text='debit card replacement charge')
        self.assertEqual(reconcile.counts(roman)['devanagari_documents'], 0)

    def test_the_discovery_route_split_separates_sitemap_from_link(self):
        """732 link-found PDFs is the claim the sitemap slide rests on."""
        conn = _ledger([(1, 'pdf', 200, 1.0, 'link'), (2, 'pdf', 200, 1.0, 'link'),
                        (3, 'html', 200, 1.0, 'sitemap')])
        route = reconcile.counts(conn)['fetched_by_route']
        self.assertEqual(route['link/pdf'], 2)
        self.assertEqual(route['sitemap/html'], 1)

    def test_the_admin_counter_counts_documents_that_yielded_no_text(self):
        """The page labels this "No text layer", so neither condition is optional.

        Zero extraction confidence is not the same as no text: 59 of the 226
        zero-confidence PDFs produced indexed passages, and the old count called
        them unreadable while the system answered from them.
        """
        from pathlib import Path
        source = Path(__file__).resolve().parent.parent / 'pramaan' / 'api.py'
        line = next(l for l in source.read_text(encoding='utf-8').splitlines()
                    if "result['scanned_documents']" in l)
        self.assertIn('http_status BETWEEN 200 AND 299', line)
        self.assertIn('NOT EXISTS', line)
        self.assertIn('FROM chunks', line)

    def test_zero_confidence_is_not_by_itself_evidence_of_no_text(self):
        """Document 1 extracted at zero confidence and produced a passage anyway."""
        conn = _ledger([(1, 'pdf', 200, 0.0), (2, 'pdf', 200, 0.0)], chunked=[1])
        c = reconcile.counts(conn)
        self.assertEqual(c['confidence_zero_pdfs_fetched'], 2)
        self.assertEqual(c['confidence_zero_pdfs_with_chunks'], 1)
        self.assertEqual(c['fetched_without_a_chunk'], 1)

    def test_a_broken_bucket_is_reported_rather_than_printed_as_a_total(self):
        """If the arithmetic stops holding, the report must say so, not round."""
        conn = _ledger([(1, 'pdf', 200, 1.0)], chunked=[1])
        c = reconcile.counts(conn)
        c['fetched_without_a_chunk'] = 99
        self.assertIn('reconciles: NO', reconcile.report(c))


if __name__ == '__main__':
    unittest.main()
