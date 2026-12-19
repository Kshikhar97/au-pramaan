"""A tenure written in words must match the same bracket as one in digits.

The failure these guard against was measured, not imagined: "What FD rate do
senior citizens get for 24 months and one day?" was answered 7.25%/7.75% from
the bracket ending at 24 months, while the identical question with "1 day"
was answered 7.60%/8.10% from the correct bracket. The day was not
misread -- it was invisible to a `(\\d+)` pattern, so the point collapsed to
(24, 0). The answer carried citations and no hedge, which is the worst shape
this system can fail in.
"""
import unittest

from pramaan.statements import tenure_matches
from pramaan.translate import digits, normalize_query

SHORT = '18 months 1 days to 24 months'
LONG = '24 Months 1 Day to 30 Months'


class DigitTests(unittest.TestCase):

    def test_units_and_tens(self):
        self.assertEqual(digits('one day'), '1 day')
        self.assertEqual(digits('eighteen months'), '18 months')
        self.assertEqual(digits('sixty months'), '60 months')

    def test_compounds_in_both_spellings(self):
        self.assertEqual(digits('twenty-four months'), '24 months')
        self.assertEqual(digits('thirty six months'), '36 months')

    def test_an_article_counts_as_one(self):
        self.assertEqual(digits('24 months and a day'), '24 months and 1 day')

    def test_digits_are_left_alone(self):
        self.assertEqual(digits('24 months and 1 day'), '24 months and 1 day')

    def test_unrelated_words_are_untouched(self):
        self.assertEqual(digits('What is the rate for a fixed deposit'),
                         'What is the rate for a fixed deposit')


class TenureMatchingTests(unittest.TestCase):

    def test_the_measured_failure(self):
        question = 'What FD rate do senior citizens get for 24 months and one day?'
        self.assertTrue(tenure_matches(LONG, question))
        self.assertFalse(tenure_matches(SHORT, question),
                         'the day must not be dropped back into the 24-month bracket')

    def test_words_and_digits_select_the_same_bracket(self):
        for written, numeric in (('24 months and one day', '24 months and 1 day'),
                                 ('twenty-four months and a day', '24 months and 1 day')):
            with self.subTest(written=written):
                self.assertEqual(tenure_matches(LONG, written), tenure_matches(LONG, numeric))
                self.assertEqual(tenure_matches(SHORT, written), tenure_matches(SHORT, numeric))

    def test_a_plain_tenure_still_matches_the_bracket_that_ends_on_it(self):
        self.assertTrue(tenure_matches(SHORT, 'What is the rate for 24 months?'))
        self.assertFalse(tenure_matches(LONG, 'What is the rate for 24 months?'))

    def test_a_tenure_written_entirely_in_words(self):
        self.assertTrue(tenure_matches(SHORT, 'rate for twenty four months'))


if __name__ == '__main__':
    unittest.main()


class QueryRewriteTests(unittest.TestCase):
    """The canonical rewrite must not quietly become a different question.

    normalize_query collapses a covered question to a stable English form. It
    parsed the tenure with the same digits-only pattern, so "24 months and one
    day" was rewritten to "What is AU's FD rate for 24 months?" -- and the
    guard meant to catch a dropped figure compared digit counts, which were
    equal before and after, so it passed.
    """

    def test_a_word_written_day_survives_the_rewrite(self):
        query = normalize_query('What FD rate do senior citizens get for 24 months and one day?')
        self.assertTrue(query.supported, query.reason)
        self.assertIn('1 day', query.text)
        self.assertNotEqual(query.text, "What is AU's FD rate for 24 months?")

    def test_words_and_digits_produce_the_same_canonical_question(self):
        self.assertEqual(normalize_query('FD rate for 24 months and one day').text,
                         normalize_query('FD rate for 24 months and 1 day').text)

    def test_a_plain_tenure_is_unchanged(self):
        self.assertEqual(normalize_query('What is AU FD rate for 24 months?').text,
                         "What is AU's FD rate for 24 months?")

    def test_a_count_that_is_not_a_period_is_left_alone(self):
        """'The ivy one' is a follow-up, not a quantity."""
        self.assertEqual(digits('the ivy one'), 'the ivy one')
        self.assertEqual(digits('which one is cheaper'), 'which one is cheaper')
