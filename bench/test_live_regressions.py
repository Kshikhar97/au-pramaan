"""Regressions observed in the limited live refresh, tested without network."""
from datetime import date
import unittest
from pramaan.effective_date import find

class LiveRegressions(unittest.TestCase):
 def test_split_html_ordinal(self):
  guess=find('Applicable Interest Rates on Fixed Deposits w.e.f. 16\n\nth\n\nDecember, 2026\nEffective from 8th June 2024',today=date(2026,12,17))
  self.assertEqual(guess.value,date(2026,12,16))
