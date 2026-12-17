"""Strict typed fields, section binding and absence of a raw-text fallback."""
from dataclasses import replace
import unittest
from pramaan.verify import Evidence,verify_facts
from pramaan.statements import extract

class FactTemplateTests(unittest.TestCase):
 def test_corrupted_value_is_rejected(self):
  e=Evidence('Replacement fee Rs 200','https://test.invalid','Debit Cards')
  fact=extract(e)[0]
  self.assertTrue(verify_facts([fact],[e]).passed)
  self.assertFalse(verify_facts([replace(fact,fields={**fact.fields,'amount':'250'})],[e]).passed)
 def test_wrong_section_and_product_are_rejected(self):
  e=Evidence('Replacement fee Rs 200','https://test.invalid','Debit Cards');f=extract(e)[0]
  self.assertFalse(verify_facts([replace(f,section='Credit Cards')],[e]).passed)
  self.assertFalse(verify_facts([replace(f,fields={**f.fields,'product':'TEST_OTHER_PRODUCT'})],[e]).passed)
 def test_navigation_is_not_a_fact(self):
  self.assertEqual(extract(Evidence('TEST_PROMO Explore More','https://test.invalid',None)),[])
 def test_unrelated_cell_amount_is_not_replacement(self):
  e=Evidence('Annual fee Rs 200; replacement fee Rs 300','https://test.invalid','Debit Cards')
  self.assertEqual(extract(e)[0].fields['amount'],'300')
