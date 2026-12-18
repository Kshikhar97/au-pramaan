"""Definitional questions are the ones a judge is most likely to type first.

"What does minimum balance mean?" is one of the three starter chips in the
widget, and until now it returned cannot-confirm: the selector treated
"defined" and "calculated" as definitional signals, so the right passage was
retrieved, and extraction then matched only "means" and "refers to" and
produced nothing. Definitions stated in prose were unreachable entirely,
because extraction read glossary table rows only.
"""
import unittest

from pramaan.statements import (draft, extract, prose_definition, render,
                                term_asked)
from pramaan.verify import Evidence


def _evidence(text, *, section=None, label=None, url='https://www.au.bank.in/x.pdf'):
    return Evidence(text=text, url=url, section=section,
                    row={'label': label} if label else None, chunk_id=1)


class TermExtractionTests(unittest.TestCase):

    def test_strips_question_scaffolding(self):
        for question, want in [
            ('What does minimum balance mean?', 'minimum balance'),
            ('what is a minimum balance', 'minimum balance'),
            ('Explain minimum balance in simple language', 'minimum balance'),
            ('What does APR mean?', 'APR'),
        ]:
            self.assertEqual(term_asked(question).lower(), want.lower(), question)


class ProseDefinitionTests(unittest.TestCase):

    def test_reads_a_definition_stated_in_prose(self):
        """The row-label path could never reach a sentence."""
        evidence = [_evidence('Minimum balance is calculated as the average of '
                              'the daily closing balances in a calendar month.')]
        fact = prose_definition('minimum balance', evidence)
        self.assertIsNotNone(fact)
        self.assertIn('average of the daily closing balances', fact.fields['meaning'])

    def test_accepts_the_wider_definitional_connectors(self):
        for text, connector in [
            ('Dormant account is defined as an account with no customer-induced '
             'transaction for two years.', 'is defined as'),
            ('MAB shall mean the monthly average balance required for the account.',
             'shall mean'),
            ('NEFT stands for National Electronic Fund Transfer.', 'stands for'),
        ]:
            term = text.split(' ' + connector.split()[0])[0].strip()
            self.assertIsNotNone(prose_definition(term, [_evidence(text)]),
                                 f'missed: {connector}')

    def test_will_not_attach_an_unrelated_definition(self):
        """The term must appear in the defining sentence itself."""
        evidence = [_evidence('Dormant account is defined as an account with no '
                              'customer-induced transaction for two years.')]
        self.assertIsNone(prose_definition('minimum balance', evidence))

    def test_rejects_an_overlong_meaning(self):
        evidence = [_evidence('Minimum balance means ' + 'x' * 400)]
        self.assertIsNone(prose_definition('minimum balance', evidence))

    def test_ignores_a_one_or_two_character_term(self):
        self.assertIsNone(prose_definition('a', [_evidence('a means something')]))


class GlossaryRowTests(unittest.TestCase):

    def test_still_reads_glossary_rows(self):
        facts = extract(_evidence('Bank: It refers to AU Small Finance Bank',
                                  label='Bank'))
        definitions = [f for f in facts if f.kind == 'definition']
        self.assertEqual(len(definitions), 1)
        self.assertIn('AU Small Finance Bank', definitions[0].fields['meaning'])

    def test_a_row_using_defined_as_is_no_longer_lost(self):
        facts = extract(_evidence('Dormant account is defined as an account with no '
                                  'transaction for two years', label='Dormant account'))
        self.assertTrue([f for f in facts if f.kind == 'definition'])


class AbsentDefinitionTests(unittest.TestCase):
    """AU does not define every term it uses. That is worth saying out loud."""

    def test_says_so_rather_than_refusing_silently(self):
        evidence = [_evidence('Non-maintenance of minimum balance attracts a '
                              'charge of Rs 500 per month.')]
        facts = draft('What does minimum balance mean?', evidence, [])
        self.assertEqual([f.kind for f in facts], ['definition_absent'])
        answer, status = render(facts, evidence)
        self.assertIn('does not publish a definition', answer)
        self.assertIn('minimum balance', answer)
        self.assertEqual(status, 'clarify')

    def test_a_real_definition_still_wins(self):
        evidence = [_evidence('Minimum balance is calculated as the average of the '
                              'daily closing balances in a calendar month.')]
        facts = draft('What does minimum balance mean?', evidence, [])
        self.assertEqual([f.kind for f in facts], ['definition'])
        answer, status = render(facts, evidence)
        self.assertIn('average of the daily closing balances', answer)
        self.assertEqual(status, 'answered')

    def test_no_evidence_mentioning_the_term_yields_nothing(self):
        """Absence is still a result; we do not invent a document."""
        evidence = [_evidence('Gold loan processing fee is 1% of the sanctioned amount.')]
        self.assertEqual(draft('What does minimum balance mean?', evidence, []), [])

    def test_the_unspecified_term_question_still_clarifies(self):
        self.assertEqual(
            draft('Explain this banking term in simple language', [_evidence('x')], []),
            [])


if __name__ == '__main__':
    unittest.main()
