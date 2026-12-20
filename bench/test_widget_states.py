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

    def test_a_catalogue_url_is_labelled_as_where_the_link_was_found(self):
        """Its url is the discovery page, and the product page is a separate row.

        Eleven savings-account entries share AU's fixed-deposit rates page as
        their url. Labelling that 'Document' reads as a mis-citation the answer
        did not make: the answer offers each product's own page alongside it.
        """
        self.assertIn("catalogue?'Found on':'Document'", self.source)
        self.assertNotIn("text('dt','Document',dl)", self.source)
        self.assertIn('product_url', self.source)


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


class AnswerStateLabelTests(unittest.TestCase):
    """The state must be on the screen, not only in the JSON.

    render() used to distinguish states by prose, the presence of chips and a
    rail colour, so a verified clarification looked like a settled answer and a
    refusal looked like a service failure. The deck claims four honest states;
    the interface has to show which one the customer is in.
    """

    def setUp(self):
        self.source = WIDGET.read_text(encoding='utf-8')
        self.table = self.source[self.source.index('const STATE='):
                                 self.source.index('const stateOf=')]
        self.resolver = self.source[self.source.index('const stateOf='):
                                    self.source.index('const text=')]

    def test_every_status_the_api_returns_has_a_label(self):
        for status in ('clarify', 'cannot_confirm', 'escalated', 'refused',
                       'warming_up', 'unavailable', 'queue_full', 'timeout'):
            with self.subTest(status=status):
                self.assertIn(status + ':', self.table)

    def test_an_unknown_status_still_renders_rather_than_crashing(self):
        self.assertIn("STATE[data.status] || [data.status || 'Response'", self.resolver)

    def test_a_verified_answer_is_the_only_green_state(self):
        self.assertIn("data.verified?['Verified','']", self.resolver)
        self.assertNotIn("''", self.table, 'no table entry may claim the verified tone')

    def test_an_unverified_answer_does_not_borrow_the_verified_tone(self):
        self.assertIn("['Answer — not verified','is-unknown']", self.resolver)

    def test_a_conflict_outranks_the_status(self):
        """A conflict arrives as a clarification; the panel is the real state."""
        self.assertRegex(self.resolver, r"if\(conflict\)return \['Conflict disclosed'")

    def test_refusal_is_never_an_error_colour(self):
        self.assertNotIn('is-error', self.source)
        self.assertNotIn('danger', self.source)
        for status in ('refused', 'cannot_confirm'):
            entry = next(l for l in self.table.splitlines() if l.strip().startswith(status + ':'))
            self.assertIn('is-unknown', entry, 'declining to guess is not an error')

    def test_the_label_is_rendered_before_the_answer_text(self):
        render = self.source[self.source.index(' render(data){'):]
        self.assertLess(render.index("'stamp"), render.index("text('p',data.answer"))

    def test_the_label_uses_a_class_both_stylesheets_already_define(self):
        for page in ('web/index.html', 'design/index.html'):
            with self.subTest(page=page):
                self.assertIn('.stamp {',
                              (WIDGET.parent.parent / page).read_text(encoding='utf-8'))
