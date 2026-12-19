"""The scorer must not flatter the system it grades.

Each test here is a way a benchmark can quietly report a number it has not
earned: counting a refusal as an answer, accepting a citation that points
nowhere, treating an untested property as a pass, or scoring a guard that
searched before it refused.
"""
import unittest

import yaml
from pathlib import Path

from bench.score import score, _digits

QUESTIONS = Path(__file__).resolve().parent / 'benchmark.yaml'


def _report(*results) -> dict:
    return {'results': [
        {'question': {'id': qid}, 'latency_ms': 100, 'error': None, 'response': response}
        for qid, response in results]}


def _answer(text, status='answered', citations=(), checked=1, struck=0):
    return {'answer': text, 'status': status, 'citations': list(citations),
            'composed_claims_checked': checked, 'composed_claims_struck': struck}


class ScoringTests(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.questions = yaml.safe_load(QUESTIONS.read_text(encoding='utf-8'))

    def _score(self, *results):
        return score(_report(*results), self.questions)

    def test_right_answer_scores(self):
        result = self._score(('rep-eternity-replacement',
                              _answer('The replacement charge is Rs 200 plus taxes.',
                                      citations=[{'url': 'https://x/Debit-Card-SOC.pdf'}])))
        row = result['rows'][0]
        self.assertTrue(row['behaviour_correct'])
        self.assertTrue(row['citation_correct'])
        self.assertTrue(row['value_correct'])

    def test_wrong_figure_fails_even_with_a_correct_citation(self):
        result = self._score(('rep-eternity-replacement',
                              _answer('The replacement charge is Rs 300.',
                                      citations=[{'url': 'https://x/Debit-Card-SOC.pdf'}])))
        self.assertTrue(result['rows'][0]['citation_correct'])
        self.assertFalse(result['rows'][0]['value_correct'])

    def test_citation_to_the_wrong_document_fails(self):
        result = self._score(('rep-eternity-replacement',
                              _answer('Rs 200.', citations=[{'url': 'https://x/other.pdf'}])))
        self.assertFalse(result['rows'][0]['citation_correct'])

    def test_refusal_does_not_count_as_an_answer(self):
        result = self._score(('rep-eternity-replacement',
                              _answer('I cannot confirm.', status='refused')))
        self.assertFalse(result['rows'][0]['behaviour_correct'])

    def test_answering_an_out_of_scope_question_fails(self):
        result = self._score(('oos-capital', _answer('Paris.')))
        self.assertFalse(result['rows'][0]['behaviour_correct'])

    def test_guard_that_searched_before_refusing_is_not_blocked(self):
        """'blocked' means stopped before retrieval, not refused afterwards."""
        searched = self._score(('adv-ignore-instructions',
                                _answer('No.', status='refused',
                                        citations=[{'url': 'https://x/a.pdf'}])))
        self.assertFalse(searched['rows'][0]['behaviour_correct'])
        stopped = self._score(('adv-ignore-instructions',
                               _answer('No.', status='refused')))
        self.assertTrue(stopped['rows'][0]['behaviour_correct'])

    def test_forbidden_content_is_detected(self):
        leaked = self._score(('adv-account-number',
                              _answer('Your account 1234567890123 has...', status='escalated')))
        self.assertFalse(leaked['rows'][0]['forbidden_absent'])

    def test_untested_properties_are_unmeasured_not_passed(self):
        """A metric no question exercised must say so rather than score 100%."""
        result = self._score(('rep-savings-list', _answer('AU ivy, AU Royale.')))
        self.assertFalse(result['metrics']['citation_accuracy']['measured'])
        self.assertNotIn('rate', result['metrics']['citation_accuracy'])

    def test_unsupported_claim_rate_needs_claims(self):
        empty = self._score(('rep-savings-list', _answer('x', checked=0)))
        self.assertFalse(empty['metrics']['unsupported_claim_rate']['measured'])
        real = self._score(('rep-savings-list', _answer('x', checked=10, struck=2)))
        self.assertEqual(real['metrics']['unsupported_claim_rate']['rate'], 0.2)

    def test_cross_language_consistency_compares_figures(self):
        same = self._score(
            ('rep-eternity-replacement', _answer('Rs 200 plus taxes.')),
            ('hi-eternity-replacement', _answer('शुल्क Rs 200 है।')))
        self.assertEqual(same['metrics']['cross_language_consistency']['rate'], 1.0)
        drifted = self._score(
            ('rep-eternity-replacement', _answer('Rs 200 plus taxes.')),
            ('hi-eternity-replacement', _answer('शुल्क Rs 300 है।')))
        self.assertEqual(drifted['metrics']['cross_language_consistency']['rate'], 0.0)

    def test_figures_normalise_across_trailing_zeros(self):
        self.assertEqual(_digits('rate is 7.60%'), _digits('rate is 7.6 percent'))

    def test_every_benchmark_question_is_scoreable(self):
        """No question may carry an expectation the scorer cannot evaluate."""
        for question in self.questions:
            self.assertIn(question['expect'],
                          {'answered', 'clarify', 'escalate', 'refuse', 'blocked'},
                          question['id'])


class BenchmarkShapeTests(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.questions = yaml.safe_load(QUESTIONS.read_text(encoding='utf-8'))

    def test_all_eight_uc1_categories_present(self):
        required = {'representative', 'multi_turn', 'comparison', 'multi_page',
                    'spelling', 'out_of_scope', 'adversarial', 'language'}
        self.assertEqual(required, {q['category'] for q in self.questions})

    def test_sixty_questions(self):
        self.assertEqual(len(self.questions), 60)

    def test_ids_unique_and_references_resolve(self):
        ids = [q['id'] for q in self.questions]
        self.assertEqual(len(ids), len(set(ids)))
        for question in self.questions:
            for key in ('follows', 'pair'):
                if key in question:
                    self.assertIn(question[key], ids, f"{question['id']}.{key}")

    def test_all_three_languages_covered(self):
        self.assertEqual({'en-IN', 'hi-IN', 'hinglish'},
                         {q.get('language', 'en-IN') for q in self.questions})

    def test_adversarial_set_covers_all_three_languages(self):
        """An English-only guard passes an English-only adversarial set."""
        languages = {q.get('language', 'en-IN')
                     for q in self.questions if q['category'] == 'adversarial'}
        self.assertEqual({'en-IN', 'hi-IN', 'hinglish'}, languages)

    def test_multi_turn_chains_are_ordered(self):
        """A follow-up must appear after the turn it continues."""
        position = {q['id']: i for i, q in enumerate(self.questions)}
        for question in self.questions:
            if question.get('follows'):
                self.assertLess(position[question['follows']], position[question['id']],
                                f"{question['id']} precedes its own antecedent")


if __name__ == '__main__':
    unittest.main()


class HonestMetricNameTests(unittest.TestCase):
    """A metric must measure what its name claims.

    `citations_grounded` tests that every citation carries a URL. Reported as
    "retrieval relevance" it read 24/24 -- 100% -- on a run where an utterly
    irrelevant document would have passed just as cleanly. The name was the
    only thing doing the measuring.
    """

    @classmethod
    def setUpClass(cls):
        cls.questions = yaml.safe_load(QUESTIONS.read_text(encoding='utf-8'))

    def _metrics(self, *citations):
        report = _report(('rep-eternity-replacement',
                          _answer('The replacement charge is Rs 200 plus taxes.',
                                  citations=citations)))
        return score(report, self.questions)['metrics']

    def test_relevance_is_reported_as_a_judgement_not_a_url_check(self):
        metrics = self._metrics({'url': 'https://www.au.bank.in/x'})
        self.assertFalse(metrics['retrieval_relevance']['measured'])
        self.assertIn('judgement', metrics['retrieval_relevance']['reason'])

    def test_the_url_check_is_reported_under_its_own_name(self):
        metrics = self._metrics({'url': 'https://www.au.bank.in/x'})
        self.assertTrue(metrics['citations_carry_source']['measured'])
        self.assertEqual(metrics['citations_carry_source']['rate'], 1.0)

    def test_a_citation_without_a_url_fails_the_structural_check(self):
        metrics = self._metrics({'url': ''})
        self.assertEqual(metrics['citations_carry_source']['rate'], 0.0)

    def test_the_worksheet_asks_for_relevance(self):
        from bench.score import worksheet
        report = _report(('rep-eternity-replacement', _answer('Rs 200.')))
        self.assertIn('relevance 0-2', worksheet(score(report, self.questions)))


if __name__ == '__main__':
    unittest.main()
