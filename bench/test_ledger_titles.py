"""Verify title updates cannot invent documents or disturb source evidence."""

import unittest

from pramaan import ledger


class TitleChecks(unittest.TestCase):
    """Exercise the title-only ledger contract in an isolated database."""

    def test_title_updates_only_existing_row(self) -> None:
        """Changing or clearing a title preserves every other field."""
        conn = ledger.connect(':memory:')
        try:
            document_id = ledger.upsert_document(
                conn, 'https://example.test/TEST_PRODUCT.pdf', 'pdf', 'sitemap',
                effective_date='2026-01-01', http_status=200,
            )
            before = dict(conn.execute('SELECT * FROM documents').fetchone())
            self.assertTrue(ledger.record_title(conn, document_id, 'TEST_PRODUCT'))
            after = dict(conn.execute('SELECT * FROM documents').fetchone())
            self.assertEqual(after.pop('title'), 'TEST_PRODUCT')
            before.pop('title')
            self.assertEqual(before, after)
            self.assertTrue(ledger.record_title(conn, document_id, None))
            self.assertIsNone(conn.execute('SELECT title FROM documents').fetchone()[0])
            self.assertFalse(ledger.record_title(conn, document_id + 1, 'TEST_PRODUCT'))
            self.assertEqual(conn.execute('SELECT COUNT(*) FROM documents').fetchone()[0], 1)
        finally:
            conn.close()


if __name__ == '__main__':
    unittest.main()
