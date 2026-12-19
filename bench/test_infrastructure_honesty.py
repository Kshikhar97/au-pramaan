"""A failed request must never be dressed as a decision the system made.

Found in a clean benchmark run: one Hinglish question took 31 seconds and came
back as `status: refused, route: coverage_limit, coverage_reason: No verified
parallel fact template for this response`. The service had timed out. Nothing
in the response said so.

Three separate harms sat in that one path. The customer was told AU does not
cover their question, which is false and sends them away. `complete` was
flipped from False to True, overwriting the single field whose job is to say
"this is not a whole answer". And the benchmark counted a machine failure as a
refusal the system chose, so infrastructure noise scored as behaviour.
"""
import unittest

from bench.score import _INFRASTRUCTURE
from pramaan.translate import render_response
from pramaan.workers import busy

LANGUAGES = ('hi', 'hinglish', 'en')


class IncompleteResultTests(unittest.TestCase):
    """Whatever the language, a failure passes through as a failure."""

    def test_a_timeout_is_not_rewritten_as_a_coverage_refusal(self):
        for language in LANGUAGES:
            with self.subTest(language=language):
                rendered = render_response(busy('timeout'), language, 'koi bhi sawaal')
                self.assertEqual(rendered['status'], 'timeout')
                self.assertNotEqual(rendered.get('route'), 'coverage_limit')
                self.assertNotIn('coverage_reason', rendered)

    def test_complete_stays_false(self):
        """The one field that says 'this is not a whole answer'."""
        for language in LANGUAGES:
            with self.subTest(language=language):
                self.assertIs(render_response(busy('timeout'), language, 'q')['complete'], False)

    def test_every_busy_reason_survives_rendering(self):
        for reason in ('timeout', 'queue_full', 'unavailable'):
            for language in LANGUAGES:
                with self.subTest(reason=reason, language=language):
                    self.assertEqual(render_response(busy(reason), language, 'q')['status'], reason)

    def test_the_customer_is_not_told_the_bank_lacks_coverage(self):
        """Being sent to a support channel for a timeout wastes their time."""
        for language in ('hi', 'hinglish'):
            with self.subTest(language=language):
                answer = render_response(busy('timeout'), language, 'q')['answer']
                self.assertNotIn('coverage', answer.lower())
                self.assertIn('busy', answer.lower())

    def test_language_fields_are_still_attached(self):
        rendered = render_response(busy('timeout'), 'hi', 'q')
        self.assertEqual(rendered['answer_language'], 'hi')
        self.assertEqual(rendered['language_mode'], 'parallel_fact_templates')

    def test_a_real_coverage_limit_is_still_a_coverage_limit(self):
        """The fix must not swallow the boundary this path exists to state."""
        unsupported = {'answer': 'x', 'status': 'answered', 'verified': False,
                       'facts': [], 'complete': True}
        rendered = render_response(unsupported, 'hi', 'kuch aur')
        self.assertEqual(rendered['route'], 'coverage_limit')
        self.assertEqual(rendered['status'], 'refused')


class ScorerExclusionTests(unittest.TestCase):

    def test_every_busy_status_counts_as_infrastructure(self):
        for reason in ('timeout', 'queue_full', 'unavailable'):
            with self.subTest(reason=reason):
                self.assertIn(busy(reason)['status'], _INFRASTRUCTURE,
                              'a request the machine failed to serve is not a behaviour')

    def test_a_decision_the_system_made_is_still_scored(self):
        for status in ('answered', 'clarify', 'refused', 'escalated', 'cannot_confirm'):
            with self.subTest(status=status):
                self.assertNotIn(status, _INFRASTRUCTURE)


if __name__ == '__main__':
    unittest.main()
