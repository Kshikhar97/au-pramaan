"""Check update-only title integration and date-aware live version reporting."""

import unittest
from unittest.mock import MagicMock, patch

from pramaan import ledger, versions
from pramaan.extract_html import extract as extract_html
from pramaan.extract_pdf import extract as extract_pdf


class VersionChecks(unittest.TestCase):
    """Use clearly fake documents and isolated ledgers."""

    def test_notice_line_followed_by_document_title(self) -> None:
        """Acceptance a: a customer notice cannot hide the following title."""
        text = ('MAGNIFYING GLASS IS AVAILABLE FOR THE USE OF CUSTOMER\n'
                'Schedule of Charges for PARYATAN CURRENT ACCOUNT')
        self.assertEqual(versions.document_title(text),
                         'Schedule of Charges for PARYATAN CURRENT ACCOUNT')

    def test_rates_title_beneath_bank_masthead(self) -> None:
        """Acceptance b: the rate-sheet title still survives masthead/date text."""
        text = ('Name of the Bank : AU Small Finance\nBank\n'
                'Rates at a Quick Glance\nEffective from\n1st October 2026')
        self.assertEqual(versions.document_title(text), 'Rates at a Quick Glance')

    def test_notice_only_page_has_no_title(self) -> None:
        """Acceptance c: a notice-only page remains honestly untitled."""
        self.assertIsNone(versions.document_title(
            'MAGNIFYING GLASS IS AVAILABLE FOR THE USE OF CUSTOMER'))
        self.assertIsNone(versions.document_title(
            'MAGNIFYING GLASS IS AVAILABLE FOR THE USE OF CUSTOMER\nON REQUEST.'))
        self.assertIsNone(versions.document_title(
            'MAGNIFYING GLASS IS AVAILABLE FOR THE USE OF CUSTOMER\n'
            'ON REQUEST.\nPLEASE CONTACT BRANCH MANAGER IN\nCASE OF REQUIREMENT'))

    def test_rejected_words_are_case_insensitive_whole_words(self) -> None:
        """Reject every requested statement marker without matching substrings."""
        for word in ('IS', 'ARE', 'WAS', 'WERE', 'WILL', 'SHALL', 'MAY', 'CAN',
                     'HAS', 'HAVE', 'PLEASE', 'AVAILABLE', 'KINDLY', 'NOTE THAT'):
            with self.subTest(word=word):
                self.assertIsNone(versions.document_title(f'TEST_PRODUCT {word.lower()} TEST_CONTENT'))
        title = 'TEST_PRODUCT ISLAND CANOPY SHAREHOLDER'
        self.assertEqual(versions.document_title(title), title)

    def test_document_type_wins_over_earlier_substantive_line(self) -> None:
        """Prefer document types only among lines that survive rejection."""
        for word in ('Schedule', 'Charges', 'Rates', 'Tariff', 'Policy', 'Charter',
                     'Terms', 'Notice', 'Guidelines', 'Agreement', 'Declaration',
                     'Loan', 'Account', 'Deposit', 'Card'):
            with self.subTest(word=word):
                title = f'{word} TEST_PRODUCT'
                self.assertEqual(versions.document_title(f'TEST_SUBSTANTIVE_HEADING\n{title}'), title)
        self.assertEqual(versions.document_title('TEST_FIRST_HEADING\nTEST_SECOND_HEADING'), 'TEST_FIRST_HEADING')
        self.assertEqual(versions.document_title('\n'.join(['TEST_FIRST_HEADING'] * 12 + ['Rates TEST_PRODUCT'])), 'TEST_FIRST_HEADING')

    def test_annexure_preamble_cannot_override_document_title(self) -> None:
        """Reject the section marker before considering type-word preference."""
        text = ('ANNEXURE\nsome preamble text here\nmore preamble words\n'
                'Schedule of Charges for Personal Loan')
        self.assertEqual(versions.document_title(text), 'Schedule of Charges for Personal Loan')

    def test_boilerplate_rejection_is_absolute_and_runs_first(self) -> None:
        """Type words cannot resurrect a header or change notice-body state."""
        for rejected in ('ANNEXURE', 'Annexure A: Charges TEST_PRODUCT',
                         'Name of the Bank: Account TEST_PRODUCT',
                         'Bank policy TEST_PRODUCT'):
            with self.subTest(rejected=rejected):
                self.assertIsNone(versions.document_title(rejected))
                self.assertEqual(versions.document_title(
                    f'{rejected}\nTEST_SUBSTANTIVE_HEADING\nRates TEST_PRODUCT'), 'Rates TEST_PRODUCT')
        self.assertEqual(versions.document_title(
            'Name of the Bank IS TEST_PRODUCT\nTEST_SUBSTANTIVE_HEADING'), 'TEST_SUBSTANTIVE_HEADING')

    def test_notice_only_documents_do_not_form_family(self) -> None:
        """Acceptance d regression: extraction clears stale notice-line titles."""
        conn = ledger.connect(':memory:')
        try:
            notice = 'MAGNIFYING GLASS IS AVAILABLE FOR THE USE OF CUSTOMER'
            for name in ('TEST_ONE', 'TEST_TWO'):
                url = f'https://example.test/{name}'
                doc = ledger.upsert_document(conn, url, 'html', 'sitemap', title=notice, http_status=200)
                extract_html(doc, f'<p>{notice}</p>'.encode(), url, conn=conn)
            self.assertEqual(conn.execute('SELECT COUNT(*) FROM documents WHERE title IS NOT NULL').fetchone()[0], 0)
            self.assertEqual(versions.report(conn)['live_families_2_plus'], 0)
        finally:
            conn.close()

    def test_generic_and_unicode_family_keys(self) -> None:
        """Generic fragments and stripped language markers cannot merge products."""
        self.assertIsNone(versions.version_key('SCHEDULE OF'))
        self.assertIsNone(versions.version_key('SERVICE FEE RECKONER'))
        self.assertIsNone(versions.version_key('ATTENTION!!'))
        self.assertIsNone(versions.version_key('2026'))
        self.assertIsNone(versions.version_key('Version – April 2026'))
        self.assertIsNone(versions.version_key('S E R V I C E F E E R E C K O N E R'))
        self.assertIsNone(versions.version_key('एयू स्मॉल फायनान्स बँक लल'))
        self.assertNotEqual(versions.version_key('TEST_PRODUCT मराठी'), versions.version_key('TEST_PRODUCT தமிழ்'))
        self.assertEqual(versions.version_key('TEST_PRODUCT: ONE'), versions.version_key('test product one'))

    def test_live_report_ignores_date_ties_undated_and_failed_members(self) -> None:
        """Only strictly older live copies count; notes supply date confidence."""
        conn = ledger.connect(':memory:')
        try:
            conn.execute('CREATE TABLE extraction_notes (document_id INTEGER PRIMARY KEY, date_confidence REAL)')
            cases = [
                ('TEST_NEW', '2026-10-01', 'current', 200),
                ('TEST_TIE', '2026-10-01', 'old', 200),
                ('TEST_OLDER', '2025-12-12', 'current', 200),
                ('TEST_UNDATED', None, 'current', 200),
                ('TEST_GONE', '2024-12-12', 'current', 404),
            ]
            for name, date, path, status in cases:
                doc = ledger.upsert_document(conn, f'https://example.test/{name}.pdf', 'pdf', 'sitemap',
                                             title='TEST_VERSION_FAMILY', effective_date=date,
                                             path_class=path, http_status=status)
                conn.execute('INSERT INTO extraction_notes VALUES (?,?)', (doc, 0.95))
            candidate_row = next(iter(versions.families(conn).values()))[0]
            self.assertEqual(versions._as_candidate(candidate_row).date_confidence, 0.95)
            report = versions.report(conn)
            self.assertEqual(report['live_families_2_plus'], 1)
            self.assertEqual(report['families_with_live_superseded_different_dates'], 1)
            self.assertEqual(report['live_superseded_versions'], 1)
            self.assertEqual(report['live_superseded_on_current_path'], 1)
            self.assertEqual(report['largest_families'][0]['member_count'], 4)
            self.assertEqual(report['largest_families'][0]['date_min'], '2025-12-12')
            self.assertEqual(report['largest_families'][0]['date_max'], '2026-10-01')
            versions.detect(conn)
            self.assertEqual(conn.execute('SELECT COUNT(*) FROM conflicts').fetchone()[0], 1)
        finally:
            conn.close()

    def test_both_extractors_store_printed_titles(self) -> None:
        """Titles come from first-page text and unknown titles become NULL."""
        conn = ledger.connect(':memory:')
        try:
            doc = ledger.upsert_document(conn, 'https://example.test/TEST_PRODUCT.pdf', 'pdf', 'sitemap')
            extract_html(doc, b'<nav>IGNORE_NAVIGATION</nav><h1>TEST_PRODUCT_TITLE</h1>',
                         'https://example.test/TEST_PRODUCT.pdf', conn=conn)
            self.assertEqual(conn.execute('SELECT title FROM documents').fetchone()[0], 'TEST_PRODUCT_TITLE')
            page = MagicMock()
            page.extract_text.return_value = 'TEST_PRINTED_TITLE\nEffective from 1st October 2026'
            page.extract_words.return_value = []
            page.find_tables.return_value = []
            document = MagicMock()
            document.__enter__.return_value.pages = [page]
            with patch('pramaan.extract_pdf.pdfplumber.open', return_value=document):
                extract_pdf(doc, b'TEST_PDF', 'https://example.test/TEST_PRODUCT.pdf', conn=conn)
            self.assertEqual(conn.execute('SELECT title FROM documents').fetchone()[0], 'TEST_PRINTED_TITLE')
            extract_html(doc, b'<p>x</p>', 'https://example.test/TEST_PRODUCT.pdf', conn=conn)
            self.assertIsNone(conn.execute('SELECT title FROM documents').fetchone()[0])
            self.assertIn('No eligible', conn.execute('SELECT reason FROM title_notes').fetchone()[0])
            self.assertEqual(conn.execute('SELECT COUNT(*) FROM documents').fetchone()[0], 1)
        finally:
            conn.close()

    def test_unknown_dates_do_not_create_superseded_versions(self) -> None:
        """Identical or unknown dates cannot establish supersession."""
        conn = ledger.connect(':memory:')
        try:
            for name in ('TEST_ONE', 'TEST_TWO'):
                ledger.upsert_document(conn, f'https://example.test/{name}.pdf', 'pdf', 'sitemap',
                                       title='TEST_UNDATED_FAMILY', http_status=200)
            result = versions.report(conn)
            self.assertEqual(result['live_families_2_plus'], 1)
            self.assertEqual(result['families_with_live_superseded_different_dates'], 0)
            self.assertIsNone(result['largest_families'][0]['date_min'])
        finally:
            conn.close()


if __name__ == '__main__':
    unittest.main()
