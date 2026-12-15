"""Behavior checks for extraction dates, headings, tables and scanned PDFs."""
import unittest
from unittest.mock import MagicMock, patch
from pramaan import ledger
from pramaan.extract_html import extract as html_extract
from pramaan.extract_pdf import extract as pdf_extract
from pramaan.extraction import insert_chunks


class ExtractionChecks(unittest.TestCase):
    """Use isolated ledger rows and clearly fake source text."""

    def setUp(self) -> None:
        """Create an isolated ledger document."""
        self.conn = ledger.connect(':memory:')
        self.doc = ledger.upsert_document(self.conn, 'https://example.test/TEST_PRODUCT', 'html', 'sitemap')

    def tearDown(self) -> None:
        """Close the isolated database."""
        self.conn.close()

    def test_html_sections_and_date_clearing(self) -> None:
        """Heading paths survive, chrome disappears, and unknown dates clear old ones."""
        source = b'<html><body><nav>IGNORE_NAV</nav><h1>TEST_PRODUCT</h1><p>Effective from 1st October 2026</p><h2>TEST_SECTION</h2><p>TEST_PARAGRAPH.</p><table><tr><th>TEST_COLUMN</th></tr><tr><td>TEST_CELL</td></tr></table><footer>IGNORE_FOOTER</footer></body></html>'
        chunks = html_extract(self.doc, source, 'https://example.test/TEST_PRODUCT', conn=self.conn)
        self.assertTrue(any(c.citation is not None and c.section is None and 'TEST_CELL' in c.text for c in chunks))
        self.assertNotIn('IGNORE_', '\n'.join(c.text for c in chunks))
        self.assertEqual(self.conn.execute('SELECT effective_date FROM documents').fetchone()[0], '2026-10-01')
        insert_chunks(self.conn, self.doc, chunks)
        html_extract(self.doc, b'<h1>TEST_PRODUCT</h1><p>Undated content.</p>', 'https://example.test/TEST_PRODUCT', conn=self.conn)
        self.assertIsNone(self.conn.execute('SELECT effective_date FROM documents').fetchone()[0])
        self.assertTrue(self.conn.execute('SELECT date_reason FROM extraction_notes').fetchone()[0])

    def test_scanned_multi_page(self) -> None:
        """Two pages with no text are flagged as untrustworthy without OCR."""
        page = MagicMock()
        page.extract_text.return_value = None
        page.extract_words.return_value = []
        page.find_tables.return_value = []
        document = MagicMock()
        document.__enter__.return_value.pages = [page, page]
        with patch('pramaan.extract_pdf.pdfplumber.open', return_value=document):
            chunks = pdf_extract(self.doc, b'TEST_PDF', 'https://example.test/TEST_PRODUCT', conn=self.conn)
        self.assertEqual(chunks, [])
        row = self.conn.execute('SELECT extraction_confidence,effective_date FROM documents').fetchone()
        self.assertEqual(row['extraction_confidence'], 0.0)
        self.assertIsNone(row['effective_date'])
        self.assertIn('no OCR', self.conn.execute('SELECT note FROM extraction_notes').fetchone()[0])

    def test_filename_date_fallback_and_printed_precedence(self) -> None:
        """Both extractors retain weak filename evidence; printed dates win."""
        url = 'https://example.test/TEST_PRODUCT-Dec2025.pdf'
        html_extract(self.doc, b'<p>TEST_PRODUCT undated content.</p>', url, conn=self.conn)
        row = self.conn.execute('SELECT effective_date,extraction_confidence FROM documents').fetchone()
        self.assertEqual(row['effective_date'], '2025-12-01')
        self.assertEqual(row['extraction_confidence'], 1.0)
        self.assertEqual(self.conn.execute('SELECT date_confidence FROM extraction_notes').fetchone()[0], 0.45)
        page = MagicMock()
        page.extract_text.return_value = 'TEST_PRODUCT undated content.'
        page.extract_words.return_value = []
        page.find_tables.return_value = []
        document = MagicMock()
        document.__enter__.return_value.pages = [page]
        with patch('pramaan.extract_pdf.pdfplumber.open', return_value=document):
            pdf_extract(self.doc, b'TEST_PDF', url, conn=self.conn)
        self.assertEqual(self.conn.execute('SELECT effective_date FROM documents').fetchone()[0], '2025-12-01')
        self.assertEqual(self.conn.execute('SELECT date_confidence FROM extraction_notes').fetchone()[0], 0.45)
        html_extract(self.doc, b'<p>Effective from 1st October 2026</p>', url, conn=self.conn)
        self.assertEqual(self.conn.execute('SELECT effective_date FROM documents').fetchone()[0], '2026-10-01')
        self.assertEqual(self.conn.execute('SELECT date_confidence FROM extraction_notes').fetchone()[0], 0.95)

    def test_ragged_table_keeps_coordinates(self) -> None:
        """Missing cells lower confidence, with geometry retained in the ledger."""
        page = MagicMock()
        page.extract_text.return_value = 'TEST_HEADING\nTEST_COLUMN TEST_COLUMN\nTEST_CELL'
        word = {'text': 'TEST_COLUMN', 'x0': 0, 'x1': 20, 'top': 20, 'bottom': 30, 'size': 10, 'fontname': 'TEST_FONT'}
        page.extract_words.return_value = [word]
        table = MagicMock()
        table.bbox = (0, 10, 100, 100)
        table.extract.return_value = [['TEST_COLUMN', 'TEST_COLUMN'], ['TEST_CELL', None]]
        page.find_tables.return_value = [table]
        document = MagicMock()
        document.__enter__.return_value.pages = [page]
        with patch('pramaan.extract_pdf.pdfplumber.open', return_value=document):
            chunks = pdf_extract(self.doc, b'TEST_PDF', 'https://example.test/TEST_PRODUCT', conn=self.conn)
        confidence = self.conn.execute('SELECT extraction_confidence FROM documents').fetchone()[0]
        self.assertGreater(confidence, 0)
        self.assertLess(confidence, 1)
        insert_chunks(self.conn, self.doc, chunks)
        self.assertIn('x0', self.conn.execute('SELECT words_json FROM chunk_layout').fetchone()[0])

    def test_well_formed_tables_and_first_page_only(self) -> None:
        """A later-page date cannot date the document; rectangular tables score 1."""
        first = MagicMock()
        first.extract_text.return_value = 'TEST_PRODUCT undated text. ' * 20
        first.extract_words.return_value = []
        table = MagicMock()
        table.bbox = (0, 10, 100, 100)
        table.extract.return_value = [['TEST_COLUMN', 'TEST_COLUMN'], ['TEST_CELL', 'TEST_CELL']]
        first.find_tables.return_value = [table]
        second = MagicMock()
        second.extract_text.return_value = 'Effective from 1st October 2026'
        second.extract_words.return_value = []
        second.find_tables.return_value = []
        document = MagicMock()
        document.__enter__.return_value.pages = [first, second]
        with patch('pramaan.extract_pdf.pdfplumber.open', return_value=document):
            pdf_extract(self.doc, b'TEST_PDF', 'https://example.test/TEST_PRODUCT', conn=self.conn)
        row = self.conn.execute('SELECT effective_date,extraction_confidence FROM documents').fetchone()
        self.assertIsNone(row['effective_date'])
        self.assertEqual(row['extraction_confidence'], 1.0)


if __name__ == '__main__':
    unittest.main()
