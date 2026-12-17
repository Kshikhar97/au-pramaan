"""Typed answers must not fall back to displaying arbitrary passages."""
import unittest
from pramaan.answering import respond
from pramaan.verify import Evidence

class AnsweringTests(unittest.TestCase):
 def test_untyped_prose_cannot_become_fact(self):
  a=respond('Which savings account is suitable for me?',[Evidence('TEST_SAVINGS features include TEST_FEATURE.','https://test.invalid','TEST_SECTION',fused_score=.1249)])
  self.assertFalse(a.verified);self.assertNotIn('TEST_FEATURE',a.text)
 def test_locator_separates_answer_and_document(self):
  a=respond('Where can I find schedule of charges?',[Evidence('TEST_SOURCE','https://test.invalid/TEST_DOCUMENT','TEST_SECTION',title='TEST_DOCUMENT Schedule of charges',fused_score=.1249)])
  self.assertTrue(a.verified);self.assertTrue(a.citations);self.assertNotIn('TEST_SOURCE',a.text)
 def test_missing_term_does_not_define_arbitrary_term(self):
  a=respond('Explain this banking term in simple language.',[])
  self.assertEqual(a.status,'clarify');self.assertFalse(a.verified);self.assertIn('tell me the banking term',a.text)
 def test_outside_score_still_refused(self):
  a=respond('TEST_QUESTION',[Evidence('TEST_TEXT','https://test.invalid','TEST_SECTION',fused_score=.0266)])
  self.assertEqual(a.status,'refused')

if __name__=='__main__':unittest.main()
