"""The packet must present every answer fairly, and the reader must not invent.

A scoring packet is where a benchmark becomes dishonest most easily: choose the
fifteen best answers, put the source text only where it flatters, average over
the rows someone had time for, and the numbers are indefensible while every
individual judgement was made in good faith.
"""
import unittest

from bench import manual, packet

SPEC = {
    'rep-fd': {'id': 'rep-fd', 'category': 'representative', 'expect': 'answered',
               'language': 'en-IN'},
    'cmp-fail': {'id': 'cmp-fail', 'category': 'comparison', 'expect': 'answered',
                 'language': 'en-IN', 'note': 'known weak case'},
    'oos-capital': {'id': 'oos-capital', 'category': 'out_of_scope', 'expect': 'refuse',
                    'language': 'en-IN'},
}


def _report(*results):
    return {'started_at': '2026-12-19T10:00:00Z', 'count': len(results),
            'results': [{'question': {'id': qid, 'question': asked}, 'error': None,
                         'response': response} for qid, asked, response in results]}


def _response(answer, status='answered', citations=()):
    return {'answer': answer, 'status': status, 'citations': list(citations)}


CITATION = {'url': 'https://www.au.bank.in/x.pdf', 'title': 'Schedule of Charges',
            'section': 'Debit Cards', 'effective_date': '2026-10-01',
            'last_checked': '2026-12-13T14:26:57+00:00',
            'quote': 'Replacement charge Rs 200, waived for senior citizens.'}


class PacketTests(unittest.TestCase):

    def test_only_answerable_questions_are_scored(self):
        report = _report(('rep-fd', 'rate?', _response('7.60%')),
                         ('oos-capital', 'capital?', _response('No.', 'refused')))
        self.assertEqual([r['id'] for r in packet.rows(report, SPEC)], ['rep-fd'])

    def test_every_answerable_question_is_included_not_a_sample(self):
        report = _report(('rep-fd', 'rate?', _response('7.60%')),
                         ('cmp-fail', 'difference?', _response('I cannot confirm.',
                                                               'cannot_confirm')))
        built = packet.build(report, SPEC)
        self.assertIn('rep-fd', built)
        self.assertIn('cmp-fail', built,
                      'a failure must not be left out of the packet')
        self.assertIn('None was selected, sampled or set aside', built,
                      'the packet states its own selection rule')

    def test_the_cited_passage_travels_with_the_answer(self):
        """Completeness is unjudgeable without the source text."""
        report = _report(('rep-fd', 'cost?', _response('Rs 200.', citations=[CITATION])))
        built = packet.build(report, SPEC)
        self.assertIn('waived for senior citizens', built)
        self.assertIn('Schedule of Charges', built)
        self.assertIn('2026-10-01', built)

    def test_a_catalogue_entry_shows_the_product_page_the_answer_offers(self):
        """The url of a catalogue entry is where the link was found, not its subject.

        Eleven savings-account entries all carry AU's fixed-deposit rates page as
        their url, because that page is where AU's product links were discovered.
        The answer hands the reader each product's own page in product_url. A
        packet printing url alone shows a rates page beside a savings-account
        question and asks a stranger to score its relevance, which measures the
        packet rather than the answer.
        """
        entry = dict(CITATION, section=None, quote='AU Eternity Salary',
                     url='https://www.au.bank.in/interest-rates/fixed-deposit-interest-rates',
                     product_url='https://www.au.bank.in/personal-banking/savings-account/eternity-salary',
                     row={'catalogue_entry': {'name': 'AU Eternity Salary',
                                              'category': 'savings',
                                              'page_url': 'https://www.au.bank.in/personal-banking/'
                                                          'savings-account/eternity-salary'}})
        built = packet.build(_report(('rep-fd', 'which accounts?',
                                      _response('Options include AU Eternity Salary.',
                                                citations=[entry]))), SPEC)
        self.assertIn('savings-account/eternity-salary', built)
        self.assertIn('where the product link was found', built)

    def test_a_catalogue_entry_is_not_reported_as_a_missing_section(self):
        """It matches the widget: an official product link has no section to cite."""
        entry = dict(CITATION, section=None, product_url='https://www.au.bank.in/p',
                     row={'catalogue_entry': {'name': 'AU ivy Savings', 'category': 'savings',
                                              'page_url': 'https://www.au.bank.in/p'}})
        built = packet.build(_report(('rep-fd', 'which accounts?',
                                      _response('Options include AU ivy Savings.',
                                                citations=[entry]))), SPEC)
        self.assertIn('official product link — no section applies', built)

    def test_an_ordinary_citation_gains_no_product_page_line(self):
        """Only catalogue entries carry a second link; every other passage is one."""
        built = packet.build(_report(('rep-fd', 'cost?',
                                      _response('Rs 200.', citations=[CITATION]))), SPEC)
        self.assertNotIn('product page the answer offers', built)
        self.assertNotIn('where the product link was found', built)

    def test_an_answer_without_citations_says_to_leave_relevance_blank(self):
        report = _report(('rep-fd', 'cost?', _response('I cannot confirm.')))
        self.assertIn('Leave relevance blank', packet.build(report, SPEC))

    def test_a_long_passage_is_marked_where_it_was_trimmed(self):
        long_quote = dict(CITATION, quote='x' * 2000)
        report = _report(('rep-fd', 'cost?', _response('Rs 200.', citations=[long_quote])))
        built = packet.build(report, SPEC)
        self.assertIn('further characters in the source', built)

    def test_the_score_table_is_emitted_empty(self):
        report = _report(('rep-fd', 'rate?', _response('7.60%')))
        built = packet.build(report, SPEC)
        row = next(l for l in built.splitlines() if l.startswith('| rep-fd '))
        self.assertEqual(row.count('|'), 8)
        self.assertNotRegex(row, r'\|\s*[012]\s*\|', 'an agent must not pre-score')

    def test_the_benchmark_note_is_shown_so_a_grader_sees_known_weakness(self):
        report = _report(('cmp-fail', 'difference?', _response('I cannot confirm.')))
        self.assertIn('known weak case', packet.build(report, SPEC))


class ManualReaderTests(unittest.TestCase):

    def _table(self, *rows):
        head = ('| id | category | faithfulness 0-2 | completeness 0-2 | usefulness 0-2 '
                '| relevance 0-2 | note |\n| --- | --- | --- | --- | --- | --- | --- |')
        return head + '\n' + '\n'.join(rows)

    def test_blank_cells_are_not_scores(self):
        rows = manual.parse(self._table('| rep-fd | representative | 2 |  | 1 |  |  |'))
        self.assertEqual(rows[0]['scores'],
                         {'faithfulness': 2, 'completeness': None,
                          'usefulness': 1, 'relevance': None})

    def test_a_partial_fill_is_reported_as_partial(self):
        rows = manual.parse(self._table(
            '| a | representative | 2 | 2 | 2 | 2 |  |',
            '| b | comparison |  |  |  |  |  |'))
        result = manual.metrics(rows)
        self.assertEqual(result['completeness']['scored'], 1)
        self.assertEqual(result['completeness']['of'], 2)

    def test_the_denominator_is_the_packet_not_the_rows_handed_in(self):
        """Rating blocks hold only rows a rater touched, so counting them lies.

        A rater who scored eight of forty-four submits eight rows. Taking the
        denominator from those rows reports eight of eight, which reads as
        complete coverage of the benchmark, and every partial set would report
        as total. The packet decides how many could have been scored.
        """
        rows = manual.parse(self._table('| a | representative | 2 | 2 | 2 | 2 |  |'))
        result = manual.metrics(rows, total=44)
        self.assertEqual(result['faithfulness_to_cited_evidence']['scored'], 1)
        self.assertEqual(result['faithfulness_to_cited_evidence']['of'], 44)
        self.assertEqual(result['human_evaluation']['rows_in_packet'], 44)

    def test_several_raters_on_one_answer_is_one_answer_scored(self):
        """Judgements and answers are different counts; mixing them printed 68 of 44.

        Three people scoring the same answer make three judgements of one
        answer. Reporting the judgement count against the packet size put the
        numerator above the denominator.
        """
        text = ('# Ratings by: A\n' + self._table('| a | representative | 2 | 2 | 2 | 2 |  |') +
                '\n# Ratings by: B\n' + self._table('| a | representative | 0 | 0 | 0 | 0 |  |'))
        rows = [r for rated in manual.parse_raters(text).values() for r in rated]
        axis = manual.metrics(rows, total=44)['faithfulness_to_cited_evidence']
        self.assertEqual(axis['scored'], 1)
        self.assertEqual(axis['judgements'], 2)
        self.assertEqual(axis['of'], 44)
        self.assertLessEqual(axis['scored'], axis['of'])

    def test_without_a_total_the_rows_themselves_are_the_denominator(self):
        """The packet path is unchanged: its table already carries every row."""
        rows = manual.parse(self._table(
            '| a | representative | 2 | 2 | 2 | 2 |  |',
            '| b | comparison |  |  |  |  |  |'))
        self.assertEqual(manual.metrics(rows)['completeness']['of'], 2)

    def test_an_unscored_axis_is_unmeasured_not_zero(self):
        rows = manual.parse(self._table('| a | representative | 2 | 2 | 2 |  |  |'))
        result = manual.metrics(rows)
        self.assertFalse(result['retrieval_relevance']['measured'])
        self.assertIn('no row was scored', result['retrieval_relevance']['reason'])

    def test_an_entirely_empty_table_is_refused(self):
        rows = manual.parse(self._table('| a | representative |  |  |  |  |  |'))
        with self.assertRaises(manual.NothingScored):
            manual.metrics(rows)

    def test_a_score_outside_the_scale_is_rejected(self):
        with self.assertRaises(ValueError):
            manual.parse(self._table('| a | representative | 5 | 2 | 2 | 2 |  |'))

    def test_failures_are_named_so_they_cannot_be_averaged_away(self):
        rows = manual.parse(self._table(
            '| a | representative | 2 | 2 | 2 | 2 |  |',
            '| b | multi_page | 2 | 0 | 1 | 2 | dropped the penalty |'))
        result = manual.metrics(rows)
        self.assertEqual(result['human_evaluation']['rows_scoring_zero_on_any_axis'], ['b'])

    def test_the_selection_rule_is_stated_in_the_output(self):
        rows = manual.parse(self._table('| a | representative | 2 | 2 | 2 | 2 |  |'))
        self.assertIn('none sampled',
                      manual.metrics(rows)['human_evaluation']['selection'])

    def test_grader_count_and_absent_agreement_are_always_reported(self):
        rows = manual.parse(self._table('| a | representative | 2 | 2 | 2 | 2 |  |'))
        result = manual.metrics(rows)
        self.assertEqual(result['completeness']['graders'], 1)
        self.assertIsNone(result['completeness']['inter_rater_agreement'])


class RoundTripTests(unittest.TestCase):

    def test_a_packet_this_tool_emits_can_be_read_back_once_filled(self):
        report = _report(('rep-fd', 'rate?', _response('7.60%', citations=[CITATION])),
                         ('cmp-fail', 'difference?', _response('I cannot confirm.')))
        built = packet.build(report, SPEC)
        filled = built.replace('| rep-fd | representative |  |  |  |  |  |',
                               '| rep-fd | representative | 2 | 1 | 2 | 2 |条件 dropped |')
        result = manual.metrics(manual.parse(filled))
        self.assertEqual(result['completeness']['scored'], 1)
        self.assertEqual(result['completeness']['of'], 2)
        self.assertEqual(result['faithfulness_to_cited_evidence']['mean'], 2.0)


if __name__ == '__main__':
    unittest.main()


class ScopeStatementTests(unittest.TestCase):
    """A metric states what it measured, in its own output.

    The project has already shipped one metric whose name was broader than its
    implementation: a URL-presence check reported as retrieval relevance, at
    100%. These scores are judged against the passage printed in the packet, so
    they establish faithfulness to cited evidence and not ground truth, and the
    output has to say so without anyone remembering to.
    """

    def test_the_packet_tells_the_grader_not_to_open_the_sources(self):
        built = packet.build(_report(('rep-fd', 'rate?', _response('7.60%'))), SPEC)
        self.assertIn('Do not open the source PDFs', built)

    def test_the_packet_separates_faithfulness_from_truth(self):
        built = packet.build(_report(('rep-fd', 'rate?', _response('7.60%'))), SPEC)
        self.assertIn('does **not** establish ground truth', built)
        self.assertIn('faithfulness to the evidence actually cited', built)

    def test_every_scored_axis_reports_what_it_measured(self):
        rows = manual.parse(
            '| id | category | faithfulness 0-2 | completeness 0-2 | usefulness 0-2 '
            '| relevance 0-2 | note |\n| --- | --- | --- | --- | --- | --- | --- |\n'
            '| a | representative | 2 | 1 | 2 | 2 |  |')
        result = manual.metrics(rows)
        for metric in ('faithfulness_to_cited_evidence', 'completeness',
                       'human_usefulness', 'retrieval_relevance'):
            with self.subTest(metric=metric):
                self.assertIn('measures', result[metric])
                self.assertTrue(result[metric]['measures'])

    def test_faithfulness_disclaims_ground_truth_in_its_own_description(self):
        rows = manual.parse(
            '| id | category | faithfulness 0-2 | completeness 0-2 | usefulness 0-2 '
            '| relevance 0-2 | note |\n| --- | --- | --- | --- | --- | --- | --- |\n'
            '| a | representative | 2 | 1 | 2 | 2 |  |')
        measures = manual.metrics(rows)['faithfulness_to_cited_evidence']['measures']
        self.assertIn('not whether', measures)

    def test_the_summary_states_what_the_exercise_establishes(self):
        rows = manual.parse(
            '| id | category | faithfulness 0-2 | completeness 0-2 | usefulness 0-2 '
            '| relevance 0-2 | note |\n| --- | --- | --- | --- | --- | --- | --- |\n'
            '| a | representative | 2 | 1 | 2 | 2 |  |')
        self.assertIn('not ground truth',
                      manual.metrics(rows)['human_evaluation']['establishes'])


class GraderLabellingTests(unittest.TestCase):
    """An automated pass must not be able to become human evaluation.

    The requirement is "human evaluation results". A language-model agent
    scoring the output of a system it helped build is a different thing with a
    different weight, and the difference cannot depend on whoever writes the
    deck remembering it. It is enforced in the shape of the output.
    """

    TABLE = ('| id | category | faithfulness 0-2 | completeness 0-2 | usefulness 0-2 '
             '| relevance 0-2 | note |\n| --- | --- | --- | --- | --- | --- | --- |\n'
             '| a | representative | 2 | 1 | 2 | 2 |  |')

    def test_an_automated_pass_leaves_human_evaluation_unmeasured(self):
        result = manual.metrics(manual.parse(self.TABLE), 'automated')
        self.assertFalse(result['human_evaluation']['measured'])
        self.assertIn('not a person', result['human_evaluation']['reason'])

    def test_automated_scores_carry_their_own_metric_names(self):
        result = manual.metrics(manual.parse(self.TABLE), 'automated')
        self.assertIn('automated_completeness', result)
        self.assertNotIn('completeness', result)

    def test_a_human_pass_keeps_the_required_metric_names(self):
        result = manual.metrics(manual.parse(self.TABLE), 'human')
        self.assertIn('completeness', result)
        self.assertNotIn('automated_completeness', result)
        self.assertTrue(result['human_evaluation']['measured'])

    def test_every_score_states_who_graded_it(self):
        for grader in ('human', 'automated'):
            with self.subTest(grader=grader):
                result = manual.metrics(manual.parse(self.TABLE), grader)
                key = 'automated_completeness' if grader == 'automated' else 'completeness'
                self.assertIn('graded_by', result[key])
                self.assertTrue(result[key]['graded_by'])

    def test_the_automated_conflict_of_interest_is_stated(self):
        result = manual.metrics(manual.parse(self.TABLE), 'automated')
        self.assertIn('helped build the system',
                      result['automated_completeness']['graded_by'])


class IndependentRaterTests(unittest.TestCase):
    """Several people's blocks stay separable, so agreement is measurable.

    Pooling judgements and reporting one mean hides the most informative thing
    a multi-rater exercise produces: whether people who saw the same answer
    reached the same verdict.
    """

    BLOCKS = ('# Ratings by: A. Sharma\n'
              '| a | representative | 2 | 1 | 2 | 2 |  |\n'
              '| b | comparison | 1 | 0 | 1 |  | thin |\n'
              '# Ratings by: R. Iyer\n'
              '| a | representative | 2 | 2 | 2 | 2 |  |\n'
              '| b | comparison | 0 | 0 | 1 |  |  |\n')

    def test_blocks_are_attributed_to_their_rater(self):
        by_rater = manual.parse_raters(self.BLOCKS)
        self.assertEqual(sorted(by_rater), ['A. Sharma', 'R. Iyer'])
        self.assertEqual(len(by_rater['A. Sharma']), 2)

    def test_a_file_without_a_heading_is_one_unnamed_grader(self):
        by_rater = manual.parse_raters('| a | representative | 2 | 2 | 2 | 2 |  |')
        self.assertEqual(list(by_rater), ['(unnamed)'])

    def test_agreement_separates_exact_from_close(self):
        result = manual.agreement(manual.parse_raters(self.BLOCKS))
        self.assertTrue(result['measured'])
        # a: faith 2/2 agree, complete 1/2 close, useful 2/2 agree, relevance 2/2 agree
        # b: faith 1/0 close, complete 0/0 agree, useful 1/1 agree
        self.assertEqual(result['compared'], 7)
        self.assertEqual(result['exact'], 5)
        self.assertEqual(result['within_one'], 7,
                         'scoring 1 and 2 is not a disagreement that matters')

    def test_one_rater_cannot_agree_with_themselves(self):
        single = manual.parse_raters('# Ratings by: Solo\n| a | rep | 2 | 2 | 2 | 2 |  |')
        self.assertFalse(manual.agreement(single)['measured'])

    def test_raters_who_share_no_rows_report_nothing_to_compare(self):
        apart = manual.parse_raters('# Ratings by: A\n| a | rep | 2 | 2 | 2 | 2 |  |\n'
                                    '# Ratings by: B\n| b | rep | 1 | 1 | 1 | 1 |  |')
        result = manual.agreement(apart)
        self.assertFalse(result['measured'])
        self.assertIn('more than one rater', result['reason'])

    def test_a_blank_cell_is_not_compared(self):
        """Relevance is left blank where an answer cited nothing."""
        blocks = manual.parse_raters('# Ratings by: A\n| a | rep | 2 | 2 | 2 |  |  |\n'
                                     '# Ratings by: B\n| a | rep | 2 | 2 | 2 |  |  |')
        self.assertEqual(manual.agreement(blocks)['compared'], 3)
