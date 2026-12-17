"""Fixture-only composition: threshold, clarification, conflicts and bounded retry."""
from dataclasses import replace
import unittest
from pramaan.compose import compose,REFUSAL_THRESHOLD
from pramaan.verify import Evidence,Claim


def source():
    """Use only explicit TEST product names and the user-provided fixture amount."""
    return Evidence('Replacement fee Rs 200','https://test.invalid/current','Debit Cards','2026-10-01','2026-12-13',
                    'TEST_DOCUMENT','TEST_PRODUCT','replacement','200',.1249,True)


class ComposeTests(unittest.TestCase):
    """Exercise composition without an API, a ledger, a model or retrieval."""
    def test_answer_provenance(self):
        e=source();r=compose('replacement fee',[e])
        self.assertTrue(r.verified);self.assertEqual(r.citations[0]['last_checked'],e.last_checked)
        self.assertEqual(r.citations[0]['section'],'Debit Cards')
        self.assertNotEqual(r.text,e.text);self.assertIn("Rs 200",r.text)
    def test_refusal_threshold(self):
        self.assertLess(.0266,REFUSAL_THRESHOLD);self.assertGreater(.1249,REFUSAL_THRESHOLD)
        self.assertEqual(compose('TEST_QUESTION',[replace(source(),fused_score=.0266)]).status,'refused')
    def test_one_clarifying_question(self):
        r=compose('replacement fee',[source(),replace(source(),product='TEST_OTHER_PRODUCT')])
        self.assertEqual(r.status,'clarify');self.assertEqual(r.text.count('?'),1);self.assertTrue(r.citations)
    def test_conflict_disclosed(self):
        current=source();old=replace(current,text='Replacement fee Rs 300',value='300',url='https://test.invalid/old',effective_date='2026-01-12',title='TEST_OLDER_DOCUMENT')
        r=compose('replacement fee',[old,current],product='TEST_PRODUCT')
        self.assertTrue(r.verified);self.assertIn('Other live AU documents',r.text)
        self.assertIn('TEST_OLDER_DOCUMENT (effective 2026-01-12)',r.text)
        self.assertIn('Rs 200',r.text)
    def test_failed_retry_no_partial_answer(self):
        calls=[]
        def bad(question,evidence,forbidden):
            calls.append(forbidden)
            return [Claim('Rs 500',evidence[0].url,evidence[0].section)]
        r=compose('TEST_QUESTION',[source()],recompose=bad)
        self.assertEqual(r.status,'cannot_confirm');self.assertEqual(len(calls),2)
        self.assertTrue(any('500' in text for text in calls[1]));self.assertNotIn('500',r.text)
        self.assertIn(source().url,r.text);self.assertFalse(r.citations)
    def test_retry_can_recover(self):
        calls=[]
        def retry(question,evidence,forbidden):
            from pramaan.statements import draft
            facts=draft(question,evidence,[]);calls.append(forbidden)
            return [replace(f,fields={**f.fields,'amount':'500'}) for f in facts] if not forbidden else facts
        r=compose('replacement fee',[source()],recompose=retry)
        self.assertTrue(r.verified);self.assertEqual(r.attempts,2)
    def test_unknown_dates_not_today(self):
        r=compose('replacement fee',[replace(source(),effective_date=None,last_checked=None)])
        self.assertIsNone(r.citations[0]['effective_date']);self.assertIsNone(r.citations[0]['last_checked'])


if __name__=='__main__': unittest.main(verbosity=2)
