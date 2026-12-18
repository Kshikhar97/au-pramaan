"""Clarifying must be bounded, and the bound must not fire on the wrong turns.

Asking a question back carries no claim and can never be marked wrong, so an
unsure system left unbounded will ask forever. The policy: clarify while the
customer is narrowing, and after three consecutive clarifications that still
produced no answer, route to a person.

The failure modes worth testing are at both ends — escalating too early on a
customer who is making progress, and never escalating at all.
"""
import unittest

from pramaan.api import MAX_CLARIFICATIONS, exhausted_clarification
from pramaan.context import Conversations


class CounterTests(unittest.TestCase):

    def setUp(self):
        self.conversations = Conversations()

    def _turn(self, session_id, question, status):
        session_id, resolved, _ = self.conversations.prepare(session_id, question)
        self.conversations.finish(session_id, question, {'status': status}, resolved)
        return session_id

    def test_counts_consecutive_clarifications(self):
        sid = self._turn(None, 'What are the charges?', 'clarify')
        self.assertEqual(self.conversations.clarification_rounds(sid), 1)
        self._turn(sid, 'savings', 'clarify')
        self._turn(sid, 'the ivy one', 'clarify')
        self.assertEqual(self.conversations.clarification_rounds(sid), 3)

    def test_an_answer_resets_the_count(self):
        """A customer who gets an answer and asks something new starts over."""
        sid = self._turn(None, 'What are the charges?', 'clarify')
        self._turn(sid, 'savings', 'clarify')
        self._turn(sid, 'the ivy one', 'answered')
        self.assertEqual(self.conversations.clarification_rounds(sid), 0)

    def test_escalation_also_resets(self):
        sid = self._turn(None, 'What are the charges?', 'clarify')
        self._turn(sid, 'I have a complaint', 'escalated')
        self.assertEqual(self.conversations.clarification_rounds(sid), 0)

    def test_sessions_do_not_share_a_count(self):
        first = self._turn(None, 'What are the charges?', 'clarify')
        self._turn(first, 'again', 'clarify')
        second = self._turn(None, 'What are the charges?', 'clarify')
        self.assertEqual(self.conversations.clarification_rounds(second), 1)
        self.assertEqual(self.conversations.clarification_rounds(first), 2)

    def test_unknown_session_counts_zero(self):
        self.assertEqual(self.conversations.clarification_rounds('no-such-session'), 0)


class BoundTests(unittest.TestCase):
    """The conversion itself, independent of how the count was reached."""

    class _Rounds:
        def __init__(self, n): self.n = n
        def clarification_rounds(self, session_id): return self.n

    def test_below_the_bound_the_clarification_stands(self):
        for rounds in range(MAX_CLARIFICATIONS):
            result = exhausted_clarification(
                {'status': 'clarify', 'answer': 'Which account?', 'chips': ['a', 'b']},
                self._Rounds(rounds), 's')
            self.assertEqual(result['status'], 'clarify', f'rounds={rounds}')

    def test_at_the_bound_it_becomes_an_escalation(self):
        result = exhausted_clarification(
            {'status': 'clarify', 'answer': 'Which account?', 'chips': ['a', 'b']},
            self._Rounds(MAX_CLARIFICATIONS), 's')
        self.assertEqual(result['status'], 'escalated')
        self.assertEqual(result['route'], 'human_help')
        self.assertTrue(result['clarification_exhausted'])
        self.assertEqual(result['chips'], [])

    def test_the_escalation_warns_against_sharing_credentials(self):
        result = exhausted_clarification(
            {'status': 'clarify', 'answer': 'Which account?'},
            self._Rounds(MAX_CLARIFICATIONS), 's')
        self.assertIn('OTP', result['answer'])

    def test_it_never_invents_a_destination(self):
        """With no published contact in the corpus, there is simply no link."""
        result = exhausted_clarification(
            {'status': 'clarify', 'answer': 'Which account?'},
            self._Rounds(MAX_CLARIFICATIONS), 's')
        self.assertNotIn('/support/contact-us', str(result))

    def test_answers_and_refusals_pass_through_untouched(self):
        for status in ('answered', 'refused', 'escalated', 'warming_up'):
            original = {'status': status, 'answer': 'text'}
            self.assertIs(exhausted_clarification(original, self._Rounds(99), 's'),
                          original, status)

    def test_the_original_result_is_not_mutated(self):
        original = {'status': 'clarify', 'answer': 'Which account?'}
        exhausted_clarification(original, self._Rounds(MAX_CLARIFICATIONS), 's')
        self.assertEqual(original['status'], 'clarify')


if __name__ == '__main__':
    unittest.main()
