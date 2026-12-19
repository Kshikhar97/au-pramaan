"""HTML prose must reach the index, and containers must not duplicate it.

The bug these guard against: `node.css('p,table')` matches the node against
its own selector, so the container test was always true for a <p>, every HTML
paragraph fell through to the container branch, and no prose from any web page
ever became a chunk. Only tables survived -- which is why answers drawn from
web pages read as table fragments.
"""
import unittest
from unittest import mock

from pramaan import html_chrome
from pramaan.extract_html import _nests_block, _parse
from selectolax.lexbor import LexborHTMLParser

SENTENCE = ('Senior citizens earn an additional 0.50% per annum on deposits below '
            'three crore rupees, effective 16 December 2026.')
SECOND = ('Premature withdrawal of a fixed deposit attracts a penalty of 1.00% on the '
          'rate applicable for the period the deposit was actually held.')


def _chunks(body: bytes, *, chrome: set[str] | None = None):
    """Extract with an explicit chrome vocabulary.

    These tests must not read whatever html_chrome.json happens to sit in the
    data directory: a filter trained on a handful of pages marks real headings
    as boilerplate, and a test that silently inherits it reports a bug in the
    extractor that is really a bug in the training set.
    """
    with mock.patch.object(html_chrome, 'load', return_value=chrome or set()):
        return _parse(b'<html><body>' + body + b'</body></html>', 'https://b.in/x')[0]


class NestingTests(unittest.TestCase):

    def test_a_plain_paragraph_nests_nothing(self):
        node = LexborHTMLParser(b'<html><body><p>Hello there.</p></body></html>').css_first('p')
        self.assertFalse(_nests_block(node),
                         'selectolax matches a node against its own selector')

    def test_a_list_item_wrapping_a_paragraph_is_a_container(self):
        """<p> inside <p> is auto-closed by any parser; <li><p> is the real case."""
        node = LexborHTMLParser(
            b'<html><body><li><p>inner</p></li></body></html>').css_first('li')
        self.assertTrue(_nests_block(node))

    def test_nesting_is_found_at_any_depth(self):
        node = LexborHTMLParser(
            b'<html><body><li><span><div><table><tr><td>x</td></tr></table>'
            b'</div></span></li></body></html>').css_first('li')
        self.assertTrue(_nests_block(node))


class ParagraphExtractionTests(unittest.TestCase):

    def test_a_paragraph_becomes_a_chunk(self):
        chunks = _chunks(b'<p>' + SENTENCE.encode() + b'</p>')
        self.assertEqual(len(chunks), 1)
        self.assertEqual(chunks[0].text, SENTENCE)

    def test_a_paragraph_carries_its_heading_as_its_section(self):
        chunks = _chunks(b'<h1>Fixed Deposits</h1><h2>Senior Citizens</h2><p>'
                         + SENTENCE.encode() + b'</p>')
        self.assertEqual(chunks[0].section, 'Fixed Deposits > Senior Citizens')

    def test_neighbouring_paragraphs_pack_together(self):
        chunks = _chunks(b'<p>' + SENTENCE.encode() + b'</p><p>' + SECOND.encode() + b'</p>')
        self.assertEqual(len(chunks), 1, 'short neighbours in one section are packed')
        self.assertIn(SENTENCE, chunks[0].text)
        self.assertIn(SECOND, chunks[0].text)

    def test_a_wrapping_div_does_not_duplicate_its_paragraphs(self):
        """The container branch exists to avoid emitting a passage twice."""
        chunks = _chunks(b'<div><p>' + SENTENCE.encode() + b'</p></div>')
        self.assertEqual(len(chunks), 1)
        self.assertEqual(chunks[0].text.count(SENTENCE), 1)

    def test_short_labels_are_still_not_passages(self):
        """The length and punctuation rule must survive the fix."""
        self.assertEqual(_chunks(b'<p>Apply now</p>'), [])

    def test_list_items_and_quotes_also_reach_the_index(self):
        chunks = _chunks(b'<ul><li>' + SENTENCE.encode() + b'</li></ul>')
        self.assertEqual(len(chunks), 1)

    def test_a_link_is_navigation_not_a_passage(self):
        self.assertEqual(_chunks(b'<a href="/x">' + SENTENCE.encode() + b'</a>'), [])


class ChromeFilterTests(unittest.TestCase):
    """A learned block must suppress content, never destroy the document.

    These guard a crash found on Windows against a filter trained on two
    pages: a page whose entire text matched a learned block reached
    `node.decompose()` on the root and raised SelectolaxError, losing the page.
    """

    def test_a_page_that_is_entirely_chrome_yields_nothing_and_does_not_raise(self):
        self.assertEqual(_chunks(b'<p>Apply now</p>', chrome={'apply now'}), [])

    def test_a_learned_block_is_removed_without_taking_the_page_with_it(self):
        chunks = _chunks(b'<p>Apply now</p><p>' + SENTENCE.encode() + b'</p>',
                         chrome={'apply now'})
        self.assertEqual(len(chunks), 1)
        self.assertEqual(chunks[0].text, SENTENCE)

    def test_an_over_broad_filter_cannot_silently_empty_a_real_page(self):
        """Training on too few pages marks headings as chrome; it must not crash."""
        chunks = _chunks(b'<h1>Fixed Deposits</h1><p>' + SENTENCE.encode() + b'</p>',
                         chrome={'fixed deposits'})
        self.assertEqual(len(chunks), 1)
        self.assertIsNone(chunks[0].section, 'the heading was filtered, not the page')


if __name__ == '__main__':
    unittest.main()
