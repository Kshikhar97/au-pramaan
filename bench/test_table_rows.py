"""Row citations use printed labels and headers, never guessed products."""
import unittest
from pramaan.table_rows import records,markdown_rows
from pramaan.versions import document_title


class RowChecks(unittest.TestCase):
    """Check row boundaries, unknown sections and wrapped cells."""

    def test_header_context(self) -> None:
        """A row cites its own label and the value's column header."""
        result=records([['Debit Card Variant','Annual Fee/Renewal Fee','Replacement Charges'],['TEST_PRODUCT','TEST_ANNUAL','TEST_REPLACEMENT']])
        self.assertEqual(len(result),1)
        self.assertIn('TEST_PRODUCT',result[0]['section'])
        self.assertIn('Replacement Charges',result[0]['section'])
        self.assertEqual(result[0]['cells'][1]['column'],'Replacement Charges')

    def test_unknown(self) -> None:
        """Unidentified columns cannot fabricate a section."""
        result=records([['TEST_LABEL','TEST_VALUE']])
        self.assertIsNone(result[0]['section'])
        self.assertTrue(result[0]['reason'])

    def test_repeated_values_keep_their_own_columns(self) -> None:
        """Repeated cell contents cannot be assigned to the first matching column."""
        result=records([['S.No.','Name','Location','Status','RTO Status'],
                        ['1','TEST_PERSON','TEST_LOCATION','TEST_ACTIVE','TEST_ACTIVE']])
        self.assertEqual([cell['column'] for cell in result[0]['cells']],['Location','Status','RTO Status'])

    def test_section_and_continuation(self) -> None:
        """An in-table marker governs rows; wrapped cell text is kept."""
        rows=markdown_rows('| TEST_SECTION | |\n| --- | --- |\n| TEST_LABEL | TEST_FIRST\nTEST_LAST |')
        result=records(rows)
        self.assertEqual(len(result),1)
        self.assertEqual(result[0]['section'],'TEST_SECTION')
        self.assertIn('TEST_LAST',result[0]['text'])

    def test_column_labels_not_title(self) -> None:
        """Flattened short column labels are rejected as document titles."""
        self.assertIsNone(document_title('Debit Card Variant Annual Fee/Renewal Fee Replacement Charges'))
        self.assertEqual(document_title('Schedule of Charges TEST_PRODUCT\nDebit Card Variant Annual Fee/Renewal Fee Replacement Charges'),'Schedule of Charges TEST_PRODUCT')
        self.assertIsNone(document_title('Debit Card Variant Annual Fee/Renewal Fee Replacement Charges\nTEST_PRODUCT Debit Card'))


if __name__=='__main__': unittest.main()
