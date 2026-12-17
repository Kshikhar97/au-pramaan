"""Covered queries share an English query; parallel frames cannot change figures."""
import unittest
from unittest.mock import patch
from pramaan.translate import normalize_query,render_response,numbers

class LanguageTests(unittest.TestCase):
 def test_debit_queries_canonicalize_identically(self):
  qs=['what does it cost to replace my debit card','मेरा डेबिट कार्ड बदलने का शुल्क कितना है','mera debit card replacement ka charge kitna hai']
  ns=[normalize_query(q) for q in qs]
  self.assertTrue(all(n.supported for n in ns));self.assertEqual(len({n.text for n in ns}),1);self.assertEqual([n.language for n in ns],['en','hi','hinglish'])
 def test_fd_queries_canonicalize_identically(self):
  ns=[normalize_query(q) for q in ["What is AU's FD rate for a 24 month deposit?",'24 महीने के एफडी की ब्याज दर क्या है','24 mahine FD ka interest rate kya hai']]
  self.assertTrue(all(n.supported for n in ns));self.assertEqual(len({n.text for n in ns}),1)
 def test_unknown_hindi_fails_coverage(self):
  self.assertFalse(normalize_query('फ्रांस की राजधानी क्या है').supported)
 def test_plus_day_survives_hinglish_normalization(self):
  q=normalize_query('24 mahine aur 1 din FD ka interest rate kya hai')
  self.assertTrue(q.supported);self.assertIn('24 months and 1 day',q.text)
 def test_unknown_numeric_constraint_is_not_dropped(self):
  self.assertFalse(normalize_query('FD rate 24 months for 2027').supported)
 def test_card_variant_is_not_dropped(self):
  self.assertIn('eternity',normalize_query('AU Eternity debit card replacement charge').text)
 def test_hindi_locator_and_process_are_covered(self):
  self.assertTrue(normalize_query('नवीनतम शुल्क सूची कहाँ मिलेगी').supported)
  self.assertEqual(normalize_query('प्रक्रिया में समस्या है').text,'I am unable to complete a process. What should I do next?')
 def test_arithmetic_is_not_answered_as_a_published_figure(self):
  self.assertFalse(normalize_query('calculate total debit card replacement charge').supported)
 def test_corrupted_parallel_figure_fails_closed(self):
  result={'answer':'Rs 200','verified':True,'facts':[{'kind':'TEST_FACT'}],'citations':[{'url':'https://test.invalid'}]}
  with patch('pramaan.translate.render_facts',return_value='Rs 250'):
   out=render_response(result,'hi','TEST_QUESTION')
  self.assertFalse(out['verified']);self.assertFalse(out['figures_preserved']);self.assertFalse(out['citations'])
 def test_dates_and_percent_literals_are_exact(self):
  self.assertNotEqual(numbers('7.60% 2026-12-16'),numbers('7.60% 2026-12-17'))
