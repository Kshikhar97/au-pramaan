"""Escalation destinations must come from the corpus or not exist at all.

The failure these guard against: a support URL assembled in code reads as
authoritative because it carries the bank's domain, and nothing in the pipeline
distinguishes it from a page we actually fetched.
"""
import sqlite3
import unittest

from pramaan import contacts, ledger, routing


def _corpus(*documents) -> sqlite3.Connection:
    conn = ledger.connect(':memory:')
    for url, title, status in documents:
        ledger.upsert_document(conn, url, 'html', 'link', title=title,
                               http_status=status)
    conn.commit()
    return conn


GRIEVANCE = ('https://www.au.bank.in/notice-board-language/'
             'customer-grievance-redressal-policy/English.pdf')
CHARTER = 'https://www.au.bank.in/notice-board-language/Citizen-Charter/English.pdf'


class ContactResolutionTests(unittest.TestCase):

    def test_resolves_only_fetched_documents(self):
        conn = _corpus((GRIEVANCE, 'Customer Grievance Redressal Policy', 200))
        found = contacts.resolve(conn, 'human_help')
        self.assertIsNotNone(found)
        self.assertEqual(found['url'], GRIEVANCE)

    def test_returns_none_when_nothing_published(self):
        """An empty corpus yields no destination rather than a plausible path."""
        conn = _corpus()
        self.assertIsNone(contacts.resolve(conn, 'human_help'))
        self.assertIsNone(contacts.origin(conn))

    def test_ignores_documents_that_failed_to_fetch(self):
        conn = _corpus((GRIEVANCE, 'Customer Grievance Redressal Policy', 404))
        self.assertIsNone(contacts.resolve(conn, 'human_help'))

    def test_prefers_the_more_specific_pattern(self):
        conn = _corpus((CHARTER, 'Citizen Charter', 200),
                       (GRIEVANCE, 'Customer Grievance Redressal Policy', 200))
        self.assertEqual(contacts.resolve(conn, 'human_help')['url'], GRIEVANCE)

    def test_no_module_constructs_a_support_path(self):
        """The specific invented URL must not reappear anywhere in the package."""
        from pathlib import Path
        root = Path(contacts.__file__).parent
        for module in root.glob('*.py'):
            # Explicit encoding: the package carries Devanagari in its Hindi
            # templates, and Windows defaults read_text() to cp1252.
            self.assertNotIn('/support/contact-us', module.read_text(encoding='utf-8'),
                             f'{module.name} constructs a support URL')


class RouteDestinationTests(unittest.TestCase):

    def test_classify_never_returns_a_url(self):
        """Routing names a category; the caller cites the destination."""
        for question in ['I am unable to complete a process', 'show my balance',
                         'What about OTP?', 'capital of France',
                         'Who is the Assistant Vice President of Marketing at AU?']:
            self.assertIsNone(routing.classify(question).url,
                              f'classify invented a URL for: {question}')


if __name__ == '__main__':
    unittest.main()


class DiagnosticTests(unittest.TestCase):
    """A lookup that finds nothing must explain itself, not just return None."""

    def test_diagnose_lists_real_candidates(self):
        conn = _corpus((CHARTER, 'Citizen Charter', 200),
                       ('https://www.au.bank.in/x/nodal-officer', 'Nodal Officer', 200))
        report = contacts.diagnose(conn)
        urls = {c['url'] for c in report['candidates']}
        self.assertIn(CHARTER, urls)
        self.assertIn('https://www.au.bank.in/x/nodal-officer', urls)

    def test_diagnose_reports_unresolved_categories(self):
        report = contacts.diagnose(_corpus())
        self.assertTrue(all(v is None for v in report['resolved'].values()))
        self.assertEqual(report['candidates'], [])

    def test_matches_on_title_when_the_url_is_opaque(self):
        conn = _corpus(('https://www.au.bank.in/pdf/doc-8821.pdf',
                        'Customer Grievance Redressal Policy', 200))
        self.assertIsNotNone(contacts.resolve(conn, 'human_help'))
