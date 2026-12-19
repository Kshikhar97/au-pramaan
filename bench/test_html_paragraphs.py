"""HTML prose must reach the index, and containers must not duplicate it.

The bug these guard against: `node.css('p,table')` matches the node against
its own selector, so the container test was always true for a <p>, every HTML
paragraph fell through to the container branch, and no prose from any web page
ever became a chunk. Only tables survived -- which is why answers drawn from
web pages read as table fragments.
"""
import unittest

from pramaan.extract_html import _nests_block, _parse
from selectolax.lexbor import LexborHTMLParser

SENTENCE = ('Senior citizens earn an additional 0.50% per annum on deposits below '
            'three crore rupees, effective 16 December 2026.')
SECOND = ('Premature withdrawal of a fixed deposit attracts a penalty of 1.00% on the '
          'rate applicable for the period the deposit was actually held.')


def _chunks(body: bytes):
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


if __name__ == '__main__':
    unittest.main()
