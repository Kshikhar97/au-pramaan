"""A skipped row is a blank, not a zero, and must survive the conversion as one.

The form stores only the rows a rater touched. If conversion turned absence
into a score, a rater who did eight answers would look like a rater who gave
thirty-six zeroes, and the evaluation would report a number nobody chose.
"""
import json
import unittest

from bench import tally_ratings

ROWS = {'r1f': (1, 'faithfulness'), 'r1c': (1, 'completeness'),
        'r1u': (1, 'usefulness'), 'r1r': (1, 'relevance'),
        'r2f': (2, 'faithfulness'), 'r2c': (2, 'completeness'),
        'r2u': (2, 'usefulness')}
ORDER = {1: {'n': 1, 'id': 'rep-debit-replacement', 'category': 'representative'},
         2: {'n': 2, 'id': 'turn-2-narrow', 'category': 'multi_turn'}}


def _payload(responses, sub_id='S1', questions=None):
    return {'data': {
        'questions': questions or [
            {'id': 'name', 'type': 'INPUT_TEXT', 'label': 'Your name'},
            {'id': 'fam', 'type': 'MULTIPLE_CHOICE',
             'label': 'How familiar are you with Indian retail banking?'},
            {'id': 'm1', 'type': 'MATRIX', 'label': 'Answer 01 — your scores'},
            {'id': 'n1', 'type': 'TEXTAREA',
             'label': 'Answer 01 — anything you want to add (optional)'},
            {'id': 'm2', 'type': 'MATRIX', 'label': 'Answer 02 — your scores'}],
        'submissions': [{'id': sub_id, 'isCompleted': True,
                         'submittedAt': '2026-12-20T09:09:31.000Z',
                         'responses': responses}]}}


class ConvertTests(unittest.TestCase):

    def test_a_row_the_rater_skipped_stays_absent(self):
        payload = _payload([{'questionId': 'm1',
                             'answer': {'r1f': ['2'], 'r1u': ['1']}}])
        scores = tally_ratings.convert(payload, ROWS, ORDER)[0]['scores'][1]
        self.assertEqual(scores['faithfulness'], 2)
        self.assertEqual(scores['usefulness'], 1)
        self.assertNotIn('completeness', scores)
        self.assertNotIn('relevance', scores)

    def test_a_zero_is_kept_and_not_mistaken_for_an_empty_answer(self):
        """'0' is falsy in several languages; losing it would flatter the result."""
        payload = _payload([{'questionId': 'm1', 'answer': {'r1f': ['0'], 'r1c': ['0']}}])
        scores = tally_ratings.convert(payload, ROWS, ORDER)[0]['scores'][1]
        self.assertEqual(scores['faithfulness'], 0)
        self.assertEqual(scores['completeness'], 0)

    def test_an_unnamed_rater_is_identified_by_submission(self):
        """Blocks must stay separable, or agreement between raters is unmeasurable."""
        block = tally_ratings.convert(
            _payload([{'questionId': 'm1', 'answer': {'r1f': ['2']}}], sub_id='8N0VYMY'),
            ROWS, ORDER)[0]
        self.assertIn('8N0VYMY', block['rater'])

    def test_the_name_and_familiarity_travel_when_given(self):
        block = tally_ratings.convert(_payload([
            {'questionId': 'name', 'answer': 'R. Mehta'},
            {'questionId': 'fam', 'answer': 'Well — I work in or near banking'},
            {'questionId': 'm1', 'answer': {'r1f': ['2']}}]), ROWS, ORDER)[0]
        self.assertEqual(block['rater'], 'R. Mehta')
        self.assertIn('work in or near banking', block['familiarity'])

    def test_the_rendered_table_is_what_manual_parses(self):
        from bench import manual
        payload = _payload([
            {'questionId': 'name', 'answer': 'R. Mehta'},
            {'questionId': 'm1', 'answer': {'r1f': ['2'], 'r1c': ['1'], 'r1u': ['2'],
                                            'r1r': ['2']}},
            {'questionId': 'n1', 'answer': 'The two figures were both shown.'},
            {'questionId': 'm2', 'answer': {'r2f': ['0'], 'r2c': ['0'], 'r2u': ['1']}}])
        text = tally_ratings.render(tally_ratings.convert(payload, ROWS, ORDER), ORDER)
        by_rater = manual.parse_raters(text)
        self.assertIn('R. Mehta', by_rater)
        rows = {r['id']: r for r in by_rater['R. Mehta']}
        self.assertEqual(rows['rep-debit-replacement']['scores']['completeness'], 1)
        self.assertIsNone(rows['turn-2-narrow']['scores']['relevance'])

    def test_a_note_containing_a_pipe_cannot_break_the_table(self):
        payload = _payload([
            {'questionId': 'm1', 'answer': {'r1f': ['2']}},
            {'questionId': 'n1', 'answer': 'Rs 300 | Rs 200\nboth shown'}])
        text = tally_ratings.render(tally_ratings.convert(payload, ROWS, ORDER), ORDER)
        body = [l for l in text.splitlines() if l.startswith('| rep-debit')][0]
        self.assertEqual(body.count('|'), 8)

    def test_the_committed_maps_cover_every_answer_on_the_form(self):
        """155 rows: 23 cited answers with four axes, 21 without relevance."""
        rows = json.loads(tally_ratings.ROWS.read_text(encoding='utf-8'))
        order = json.loads(tally_ratings.ORDER.read_text(encoding='utf-8'))
        self.assertEqual(len(order), 44)
        self.assertEqual(len(rows), 155)
        cited = sum(1 for e in order if e['citations'])
        self.assertEqual(cited * 4 + (len(order) - cited) * 3, len(rows))
        numbered = {n for n, _ in rows.values()}
        self.assertEqual(numbered, {e['n'] for e in order})


if __name__ == '__main__':
    unittest.main()
