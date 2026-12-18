"""The baseline comparison must not overstate our own advantage.

This produces the submission's most persuasive number, which is exactly why it
needs to be conservative: a URL the ledger does not know about must not be
counted as unreachable, and a question with any sitemap-reachable evidence must
not be counted as impossible.
"""
import unittest

from bench.baseline import compare, corpus_shape, discovery_map
from pramaan import ledger

SOC = 'https://www.au.bank.in/content-fragmnets/pdf/service-fees/debit-card/Debit-Card-SOC.pdf'
RATES = 'https://www.au.bank.in/notice-board-language/rates-at-a-quick-glance/English.pdf'
PAGE = 'https://www.au.bank.in/personal-banking/savings-account/ivy-salary'

QUESTIONS = [
    {'id': 'q-fee', 'category': 'representative', 'expect': 'answered'},
    {'id': 'q-mixed', 'category': 'representative', 'expect': 'answered'},
    {'id': 'q-page', 'category': 'comparison', 'expect': 'answered'},
    {'id': 'q-refused', 'category': 'out_of_scope', 'expect': 'refuse'},
]


def _ledger():
    conn = ledger.connect(':memory:')
    ledger.upsert_document(conn, SOC, 'pdf', 'link', http_status=200)
    ledger.upsert_document(conn, RATES, 'pdf', 'link', http_status=200)
    ledger.upsert_document(conn, PAGE, 'html', 'sitemap', http_status=200)
    conn.commit()
    return conn


def _report(*entries):
    results = []
    for qid, status, urls in entries:
        results.append({'question': {'id': qid},
                        'response': {'status': status,
                                     'citations': [{'url': u} for u in urls]}})
    return {'results': results}


class BaselineTests(unittest.TestCase):

    def setUp(self):
        self.conn = _ledger()
        self.discovery = discovery_map(self.conn)

    def tearDown(self):
        self.conn.close()

    def _compare(self, *entries):
        return compare(_report(*entries), self.discovery, QUESTIONS)

    def test_all_link_only_is_impossible_without_links(self):
        result = self._compare(('q-fee', 'answered', [SOC, RATES]))
        self.assertEqual(result['impossible_without_links'], 1)
        self.assertEqual(result['depends_on_link_only'], 1)

    def test_any_sitemap_evidence_is_not_impossible(self):
        """Mixed evidence counts as dependent, never as impossible."""
        result = self._compare(('q-mixed', 'answered', [SOC, PAGE]))
        self.assertEqual(result['depends_on_link_only'], 1)
        self.assertEqual(result['impossible_without_links'], 0)

    def test_sitemap_only_evidence_counts_for_neither(self):
        result = self._compare(('q-page', 'answered', [PAGE]))
        self.assertEqual(result['depends_on_link_only'], 0)
        self.assertEqual(result['impossible_without_links'], 0)

    def test_unknown_urls_are_not_counted_as_unreachable(self):
        """A URL absent from the ledger must not inflate the claim."""
        result = self._compare(('q-fee', 'answered', ['https://elsewhere/x.pdf']))
        self.assertEqual(result['depends_on_link_only'], 0)
        self.assertEqual(result['rows'][0]['unknown_citations'], 1)
        # No sitemap-reachable citation either, so it is not claimed as answered
        # evidence we uniquely had: it is simply unknown.
        self.assertEqual(result['rows'][0]['link_only_citations'], 0)

    def test_refusals_and_uncited_answers_are_excluded(self):
        result = self._compare(('q-refused', 'refused', []),
                               ('q-page', 'answered', []))
        self.assertEqual(result['answered_with_citations'], 0)
        self.assertIsNone(result['share_impossible'])

    def test_share_is_computed_over_cited_answers_only(self):
        result = self._compare(('q-fee', 'answered', [SOC]),
                               ('q-page', 'answered', [PAGE]),
                               ('q-refused', 'refused', []))
        self.assertEqual(result['answered_with_citations'], 2)
        self.assertEqual(result['share_impossible'], 0.5)

    def test_by_category_breakdown(self):
        result = self._compare(('q-fee', 'answered', [SOC]),
                               ('q-page', 'answered', [PAGE]))
        self.assertEqual(result['by_category']['representative']['impossible_without_links'], 1)
        self.assertEqual(result['by_category']['comparison']['impossible_without_links'], 0)

    def test_corpus_shape_counts_pdfs_by_route(self):
        shape = corpus_shape(self.conn)
        self.assertEqual(shape['documents_total'], 3)
        self.assertEqual(shape['documents_link_only'], 2)
        self.assertEqual(shape['pdfs_link_only'], 2)
        self.assertEqual(shape['documents_sitemap_reachable'], 1)

    def test_failed_fetches_are_not_counted_in_the_corpus(self):
        ledger.upsert_document(self.conn, 'https://www.au.bank.in/gone', 'pdf',
                               'link', http_status=404)
        self.conn.commit()
        self.assertEqual(corpus_shape(self.conn)['documents_total'], 3)


if __name__ == '__main__':
    unittest.main()
