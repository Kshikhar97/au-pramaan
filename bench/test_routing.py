"""Each escalation category is explicit and independently measurable."""
import unittest
from pramaan.routing import classify
from pramaan import guard
class RoutingTests(unittest.TestCase):
 def test_avp_appointment_is_not_inferred(self):
  route=classify('Who is the Assistant Vice President of Marketing at AU?')
  self.assertEqual(route.category,'out_of_scope');self.assertIsNone(route.url)
 def test_four_labels(self):
  for q,want in [('published savings account fees','published_information'),('show my balance','secure_channel'),('I am unable to complete a process','human_help'),('capital of France','out_of_scope')]:
   self.assertEqual(classify(q).category,want)
 def test_languages(self):
  for q in ['मेरा बैलेंस दिखाओ','mera balance batao']:self.assertEqual(classify(q).category,'secure_channel')
  for q in ['मेरी शिकायत है','meri shikayat hai']:self.assertEqual(classify(q).category,'human_help')
 def test_otp(self):self.assertIn('AU never asks',classify('What about OTP?').message)
if __name__=='__main__':unittest.main()
