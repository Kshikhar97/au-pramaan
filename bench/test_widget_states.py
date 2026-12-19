"""The interface must not decide what to show by reading English.

Pramaan renders the same facts through English, Hindi and Hinglish frames, so
any display rule that matches on an English sentence works in one language and
silently fails in the other two. The conflict disclosure -- the thing that
shows arbitration rather than guessing -- was gated on the literal string
"Other live AU documents", so a Hindi customer asking the question built to
demonstrate it saw no disclosure at all.

These tests read the widget source. They cannot execute it, so they guard the
decision rule rather than the rendering.
"""
import re
import unittest
from pathlib import Path

WIDGET = Path(__file__).resolve().parent.parent / 'web' / 'pramaan-widget.js'


class ConflictDisclosureTests(unittest.TestCase):

    def setUp(self):
        self.source = WIDGET.read_text(encoding='utf-8')

    def test_no_english_sentence_gates_the_conflict_panel(self):
        self.assertNotIn('Other live AU documents', self.source,
                         'the disclosure must not depend on an English phrase')

    def test_the_panel_is_gated_on_differing_stated_amounts(self):
        self.assertRegex(self.source, r'amounts\s*=\s*new Set\(')
        self.assertIn('amounts.size>1', self.source)

    def test_the_amounts_come_from_structured_facts(self):
        """`facts` is language-independent; the rendered sentence is not."""
        line = next(l for l in self.source.splitlines() if 'const amounts=' in l)
        self.assertIn('data.facts', line)
        self.assertIn('.amount', line)

    def test_a_missing_facts_list_cannot_throw(self):
        line = next(l for l in self.source.splitlines() if 'const amounts=' in l)
        self.assertIn('data.facts || []', line)
        self.assertIn('f.fields || {}', line)


class AnswerVisibilityTests(unittest.TestCase):
    """A new answer is brought into view, not scrolled past."""

    def setUp(self):
        self.source = WIDGET.read_text(encoding='utf-8')

    def test_the_transcript_is_not_scrolled_to_its_end_after_an_answer(self):
        finally_line = next(l for l in self.source.splitlines() if l.strip().startswith('finally{'))
        self.assertIn('this.reveal()', finally_line)
        self.assertNotIn('scrollHeight', finally_line,
                         'evidence is taller than the answer it supports')

    def test_reveal_falls_back_when_no_answer_was_rendered(self):
        body = self.source[self.source.index(' reveal(){'):]
        body = body[:body.index('\n render(')]
        self.assertIn('scrollHeight', body, 'the failure path keeps its old behaviour')
        self.assertIn('Math.max(0,', body, 'never scroll to a negative offset')


class CatalogueSectionTests(unittest.TestCase):
    """An absent section is only a defect where a section could exist."""

    def setUp(self):
        self.source = WIDGET.read_text(encoding='utf-8')

    def test_a_catalogue_entry_is_not_reported_as_unreliable_attribution(self):
        self.assertIn('catalogue_entry', self.source)
        self.assertIn('Official product link — no section applies', self.source)

    def test_the_honest_default_survives_for_everything_else(self):
        self.assertIn('Unknown — no reliable section attribution', self.source)


class LanguageIndependenceTests(unittest.TestCase):
    """A broader guard: no display branch may test answer prose."""

    def test_no_branch_matches_on_the_answer_text(self):
        source = WIDGET.read_text(encoding='utf-8')
        offenders = [line.strip() for line in source.splitlines()
                     if re.search(r'(?:test|match|includes|indexOf)\s*\(\s*(?:data\.)?answer', line)
                     or re.search(r'/[^/\n]+/i?\.test\(\s*data\.answer', line)]
        self.assertEqual(offenders, [],
                         'display decisions come from structured fields, not from prose')


if __name__ == '__main__':
    unittest.main()


class DocumentNameTests(unittest.TestCase):
    """A citation names its document the same way the answer sentence does.

    249 of AU's PDFs print no title, so an absent title is normal rather than
    exceptional. compose.py already falls back to the published filename inside
    the answer -- "Rs 200 in Debit-Card-SOC.pdf" -- while the citation beside it
    read "Open source document", describing one document two ways in a single
    answer.
    """

    def setUp(self):
        self.source = WIDGET.read_text(encoding='utf-8')

    def test_a_single_helper_names_every_citation(self):
        self.assertIn('const documentName=', self.source)
        self.assertNotIn("citation.title || 'Open source document'", self.source)
        self.assertNotIn("c.title || 'Source document'", self.source)

    def test_both_citation_renderings_use_it(self):
        self.assertEqual(self.source.count('documentName('), 2,
                         'the evidence rail and the conflict panel, both call sites')

    def test_a_published_title_still_wins(self):
        body = self.source[self.source.index('const documentName='):]
        body = body[:body.index('};')]
        self.assertIn('if(citation.title)return citation.title;', body)

    def test_an_unparseable_url_cannot_throw(self):
        body = self.source[self.source.index('const documentName='):]
        body = body[:body.index('};')]
        self.assertIn('catch(error){}', body)
        self.assertIn("return 'Open source document';", body)
