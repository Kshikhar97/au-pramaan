"""Published FD boundaries and annual-rate columns, never yield or approximations."""
from dataclasses import replace
import unittest
from pramaan.statements import extract,tenure_matches
from pramaan.verify import Evidence,verify_facts

class FDRateTests(unittest.TestCase):
 def test_exact_month_is_not_month_plus_day(self):
  self.assertTrue(tenure_matches('18 months 1 days to 24 months','FD rate for 24 month deposit'))
  self.assertFalse(tenure_matches('24 Months 1 Day to 30 Months','FD rate for 24 month deposit'))
  self.assertTrue(tenure_matches('24 Months 1 Day to 30 Months','FD rate for 24 months and 1 day'))
 def test_rate_is_not_annualized_yield(self):
  row={'label':'24 Months 1 Day to 30 Months','table_context':'1.a) Domestic, NRE & NRO Retail Fixed Deposit Interest Rates (for amounts less than INR 3 Crore)','cells':[{'column':'Interest Rates (per annum)','value':'7.60%'},{'column':'Annualized Yield','value':'7.82%'}]}
  text=row['table_context']+'\n'+row['label']+'\nInterest Rates (per annum): 7.60%\nAnnualized Yield: 7.82%'
  e=Evidence(text,'https://test.invalid','TEST_SECTION','2026-12-16',row=row)
  facts=extract(e);self.assertEqual(len(facts),1);self.assertEqual(facts[0].fields['rate'],'7.60%')
  self.assertFalse(verify_facts([replace(facts[0],fields={**facts[0].fields,'rate':'7.82%'})],[e]).passed)
