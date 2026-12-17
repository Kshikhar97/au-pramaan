"""An HTML page's title comes from the page, not from its first table row.

The defect this guards against shipped into live citations: every Fixed Deposit
answer cited a document called "7 Days to 1 Month 15 Days > Interest Rates
(per annum) / Annualized Yield", which is a row label from the first table on
the page, displayed to the customer as the document's name.
"""
import unittest

from pramaan.extract_html import page_title

FD_PAGE = b"""<html><head>
<title>Check Current FD Interest Rates 2026 | AU Small Finance Bank</title></head>
<body><table><tr><th>Tenures</th><th>Interest Rates (per annum)</th></tr>
<tr><td>7 Days to 1 Month 15 Days</td><td>3.50%</td></tr></table></body></html>"""


class PageTitleTests(unittest.TestCase):

    def test_reads_the_declared_title(self):
        self.assertEqual(page_title(FD_PAGE), 'Check Current FD Interest Rates 2026')

    def test_strips_the_site_name_suffix(self):
        for raw, want in [
            (b'<title>Schedule of Charges | AU Small Finance Bank</title>', 'Schedule of Charges'),
            (b'<title>Savings Account - AU Bank</title>', 'Savings Account'),
            (b'<title>Citizen Charter</title>', 'Citizen Charter'),
        ]:
            self.assertEqual(page_title(b'<html><head>' + raw + b'</head><body></body></html>'), want)

    def test_falls_back_to_h1(self):
        html = b'<html><head></head><body><h1>Customer Grievance Policy</h1></body></html>'
        self.assertEqual(page_title(html), 'Customer Grievance Policy')

    def test_returns_none_when_the_page_declares_nothing(self):
        self.assertIsNone(page_title(b'<html><body><p>text</p></body></html>'))

    def test_never_returns_a_table_row_label(self):
        self.assertNotIn('7 Days to 1 Month', page_title(FD_PAGE) or '')
