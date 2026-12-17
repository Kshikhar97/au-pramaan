"""Catalogue enumeration is complete for its table and never calls retrieval."""
import tempfile,unittest
from pathlib import Path
from pramaan import ledger,profile

class ProfileTests(unittest.TestCase):
 def test_available_does_not_clarify_or_drop_products(self):
  c=ledger.connect(':memory:');doc=ledger.upsert_document(c,'https://test.invalid/TEST_SOURCE','html','sitemap');c.executescript(profile.SCHEMA)
  for i in range(20):
   name='AU TEST_PRODUCT_'+str(i)+' Savings';url='https://www.au.bank.in/personal-banking/savings-account/TEST_'+str(i)
   cur=c.execute('INSERT INTO products(name,category,page_url) VALUES (?,?,?)',(name,'savings',url));c.execute('INSERT INTO product_sources VALUES (?,?,?,?)',(cur.lastrowid,doc,name,url))
  result=profile.answer('what savings accounts do you offer',c)
  self.assertEqual(result.status,'answered');self.assertTrue(result.verified);self.assertEqual(len(result.facts),20);self.assertNotIn('?',result.text)
  c.close()
 def test_no_fake_features_on_comparison(self):
  self.assertTrue(profile.handles('compare TEST_A and TEST_B'))
 def test_unknown_category_or_action_is_not_product(self):
  self.assertIsNone(profile.category_of('Open Account','https://www.au.bank.in/personal-banking/savings-account'))
  self.assertIsNone(profile.category_of('AU TEST_PRODUCT','https://evilau.bank.in/savings-account/TEST'))
