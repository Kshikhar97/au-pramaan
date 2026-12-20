"""The rating page must show a stranger the same evidence the packet does.

It did not. The packet and the widget both surface the product page an answer
offers for a catalogue entry; this page kept only title, section and quote, so
it showed AU's fixed-deposit rates page under a savings-account question and
asked a stranger to score that link's relevance. The answer never offered it.

An untested renderer is where a fix goes to be incomplete.
"""
import json
import unittest

from bench import rating_site
from bench.test_packet import CITATION, SPEC, _report, _response

CATALOGUE = dict(
    CITATION, section=None, quote='AU Eternity Salary',
    title='Check Current FD Interest Rates 2026',
    url='https://www.au.bank.in/interest-rates/fixed-deposit-interest-rates',
    product_url='https://www.au.bank.in/personal-banking/savings-account/eternity-salary',
    row={'catalogue_entry': {'name': 'AU Eternity Salary', 'category': 'savings',
                             'page_url': 'https://www.au.bank.in/personal-banking/'
                                         'savings-account/eternity-salary'}})


def _one(citation, asked='which accounts?', answer='Options include AU Eternity Salary.'):
    return _report(('rep-fd', asked, _response(answer, citations=[citation])))


class RatingSiteTests(unittest.TestCase):

    def test_a_catalogue_entry_carries_its_product_page(self):
        data = rating_site.payload(_one(CATALOGUE), SPEC)
        cite = data[0]['citations'][0]
        self.assertTrue(cite['catalogue'])
        self.assertIn('savings-account/eternity-salary', cite['product_url'])

    def test_the_product_page_reaches_the_rendered_page(self):
        """payload carrying it is not enough; the template has to print it."""
        html = rating_site.build(_one(CATALOGUE), SPEC)
        self.assertIn('savings-account/eternity-salary', html)
        self.assertIn('product_url', html)

    def test_an_ordinary_citation_is_not_marked_as_a_product_link(self):
        cite = rating_site.payload(_one(CITATION), SPEC)[0]['citations'][0]
        self.assertFalse(cite['catalogue'])
        self.assertEqual(cite['product_url'], '')

    def test_the_quoted_passage_still_travels(self):
        """Whatever else changes, completeness is unjudgeable without the source."""
        html = rating_site.build(_one(CITATION, asked='cost?', answer='Rs 200.'), SPEC)
        self.assertIn('waived for senior citizens', html)

    def test_the_payload_is_valid_json_inside_the_page(self):
        """It is embedded in a script tag; a quote in a passage must not break it."""
        tricky = dict(CITATION, quote='He said "Rs 200" </script> and stopped.')
        html = rating_site.build(_one(tricky, asked='cost?', answer='Rs 200.'), SPEC)
        self.assertNotIn('</script> and stopped', html)
        json.dumps(rating_site.payload(_one(tricky), SPEC))


if __name__ == '__main__':
    unittest.main()
