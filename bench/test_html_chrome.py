"""Frequency detection learns new repeated text without site-specific words."""
import unittest
from pramaan.html_chrome import learn,normalize

class ChromeTests(unittest.TestCase):
 def test_cross_page_not_within_page(self):
  pages=[b'<main><p>TEST_SHARED_PROMO</p><p>TEST_UNIQUE_A</p></main>',b'<main><p>TEST_SHARED_PROMO</p><p>TEST_UNIQUE_B</p></main>',b'<p>TEST_SHARED_PROMO</p>']
  result=learn(pages)
  self.assertIn(normalize('TEST_SHARED_PROMO'),result['blocks'])
  self.assertNotIn(normalize('TEST_UNIQUE_A'),result['blocks'])
 def test_single_page_cannot_train(self):
  self.assertFalse(learn([b'<p>TEST_PROMO</p><p>TEST_PROMO</p>'])['blocks'])
