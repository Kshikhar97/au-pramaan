"""The supplied CSS remains unchanged and mock conversations are not served."""
import re,unittest
from pathlib import Path
class DesignTests(unittest.TestCase):
 def test_exact_stylesheets(self):
  for name in ['index.html','admin.html']:
   original=Path('design',name).read_text(encoding='utf-8');live=Path('web',name).read_text(encoding='utf-8')
   self.assertEqual(re.findall(r'<style>([\s\S]*?)</style>',original),re.findall(r'<style>([\s\S]*?)</style>',live))
 def test_no_mock_conversation(self):
  self.assertNotIn('Checked 14 minutes ago',Path('web/index.html').read_text(encoding='utf-8'))
  self.assertNotIn('Today, 04:12',Path('web/admin.html').read_text(encoding='utf-8'))
if __name__=='__main__':unittest.main()
