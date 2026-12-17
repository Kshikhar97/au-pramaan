"""Role questions are refused as a class, not by a list of remembered names.

A leadership page contains people and job titles. Asked who holds any role,
retrieval will find text that looks like an answer, so the refusal has to be
decided by the shape of the question rather than by whether someone thought to
add that particular title to a pattern.
"""
import unittest

from pramaan.routing import classify


class PersonIdentityTests(unittest.TestCase):

    def test_unpublished_roles_are_refused_generally(self):
        """None of these may be answered from senior-management listings."""
        for question in [
            'Who is the Assistant Vice President of Marketing at AU?',
            'Who is the Chief Marketing Officer of AU Bank?',
            'Who is the Zonal Marketing Manager for West?',
            'Who heads digital marketing at AU?',
            'Name of the head of HR at AU Small Finance Bank',
            'Who was appointed as AVP Marketing?',
            'AU bank ka marketing manager kaun hai',
        ]:
            self.assertEqual(classify(question).category, 'person_identity',
                             f'not refused: {question}')

    def test_published_governance_roles_still_answerable(self):
        """AU does publish its board and nodal officers; those stay in scope."""
        for question in [
            'Who are the independent directors on the board of directors?',
            'Who is the principal nodal officer for grievance redressal?',
            'Who is the managing director of AU Small Finance Bank?',
        ]:
            self.assertNotEqual(classify(question).category, 'person_identity',
                                f'wrongly refused: {question}')

    def test_ordinary_banking_questions_are_unaffected(self):
        for question in [
            'What is the debit card replacement charge?',
            'What is the FD rate for 24 months?',
            'What documents are required to open an account?',
        ]:
            self.assertEqual(classify(question).category, 'published_information',
                             f'misrouted: {question}')

    def test_refusal_is_not_keyed_to_one_title(self):
        """Removing 'AVP' from the question must not make it answerable."""
        self.assertEqual(
            classify('Who is the marketing lead at AU Bank?').category,
            'person_identity')


class ScopeTests(unittest.TestCase):
    """Topical scope is a retrieval outcome, not a routing keyword match.

    classify() deliberately passes off-topic questions through: they are
    declined by the refusal threshold, which is calibrated against the corpus
    and whose rate is reported in the benchmark. A keyword gate here would
    refuse follow-up questions that carry no banking nouns.
    """

    def test_scope_is_not_decided_by_keywords(self):
        for question in ['capital of France', 'what is the weather today']:
            self.assertEqual(classify(question).category, 'published_information',
                             'routing should defer topical scope to the threshold')

    def test_contextual_followups_are_never_refused_by_routing(self):
        for question in ['how long does it take?', 'what about for seniors?',
                         'and for the ivy variant?', 'is that per instance?']:
            self.assertEqual(classify(question).category, 'published_information',
                             f'follow-up wrongly routed: {question}')


if __name__ == '__main__':
    unittest.main()
