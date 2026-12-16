"""Phase 2 block 1: four substantive scenarios, two evidence-backed clarifications."""
import unittest
from pramaan.answering import respond
from pramaan.verify import Evidence

class AnsweringTests(unittest.TestCase):
 def test_six_scenarios(self):
  cases=[('Which savings account is suitable for me?','TEST_SAVINGS features include TEST_FEATURE.','answered'),('What documents are required to open an account?','KYC documents required: TEST_IDENTITY and TEST_ADDRESS proof.','answered'),('Compare two relevant AU Bank products.','TEST_A and TEST_B have TEST_FEATURE.','clarify'),('Where can I find the latest schedule of charges?','TEST_DOCUMENT Schedule of charges.','answered'),('I am unable to complete a process. What should I do next?','Contact TEST_SUPPORT for assistance.','answered'),('Explain this banking term in simple language.','TEST_TERM means TEST_DEFINITION.','clarify')]
  for q,text,status in cases:
   with self.subTest(q=q):
    a=respond(q,[Evidence(text,'https://test.invalid/TEST_DOCUMENT','TEST_SECTION',fused_score=.03062)])
    self.assertEqual(a.status,status);self.assertTrue(a.verified);self.assertTrue(a.citations);self.assertIn(text,a.text+'\n'+'\n'.join(c['quote'] for c in a.citations))
    if status=='clarify':self.assertEqual(a.text.count('?'),1)
 def test_locator_returns_link(self):
  a=respond('which document covers charges',[Evidence('TEST_DOCUMENT tariff','https://test.invalid/TEST_DOCUMENT','TEST_SECTION',fused_score=.1249)])
  self.assertIn('https://test.invalid/TEST_DOCUMENT',a.text)
 def test_definition_does_not_return_fee_values(self):
  a=respond('Explain minimum balance in simple language',[Evidence('Minimum balance TEST_AMOUNT','https://test.invalid/TEST_DOCUMENT','TEST_SECTION',fused_score=.1249)])
  self.assertFalse(a.verified)
 def test_outside_score_still_refused(self):
  a=respond('TEST_QUESTION',[Evidence('TEST_TEXT','https://test.invalid','TEST_SECTION',fused_score=.0266)])
  self.assertEqual(a.status,'refused')

if __name__=='__main__':unittest.main()
