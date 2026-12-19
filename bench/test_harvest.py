"""The harvest step must be additive, resumable and survive a bad page.

The failure these guard against is the one that produced this command: a
ledger that reports thousands of discovered documents while holding the bytes
of a few hundred, with nothing in the pipeline that notices the difference.
The second failure is subtler -- a crawl that dies on page 40 of 1,400 and
leaves the ledger in a state nobody can resume from.
"""
import json
import sqlite3
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import mock

from bench import harvest
from pramaan import ledger

PAGE = (b"<html><head><title>Fixed Deposit Interest Rates - AU Small Finance Bank</title>"
        b"</head><body><h1>Fixed Deposit Interest Rates</h1>"
        b"<p>Senior citizens earn an additional 0.50% per annum on deposits "
        b"below three crore rupees, effective 16 December 2026.</p></body></html>")


def _ledger(*documents) -> sqlite3.Connection:
    conn = ledger.connect(':memory:')
    for url, kind, status in documents:
        ledger.upsert_document(conn, url, kind, 'sitemap', http_status=status)
    conn.commit()
    return conn


class SelectionTests(unittest.TestCase):
    """What gets fetched is exactly what has never been fetched."""

    def test_pending_is_what_discovery_recorded_but_never_fetched(self):
        conn = _ledger(('https://b.in/a', 'html', None),
                       ('https://b.in/b', 'html', 200),
                       ('https://b.in/c', 'pdf', None))
        self.assertEqual({d['url'] for d in harvest.pending(conn)},
                         {'https://b.in/a', 'https://b.in/c'})

    def test_kind_and_limit_narrow_the_run(self):
        conn = _ledger(('https://b.in/a', 'html', None), ('https://b.in/c', 'pdf', None))
        self.assertEqual([d['url'] for d in harvest.pending(conn, kind='pdf')],
                         ['https://b.in/c'])
        self.assertEqual(len(harvest.pending(conn, limit=1)), 1)

    def test_a_sample_spreads_across_the_site_where_a_limit_does_not(self):
        """Discovery order follows the sitemap, so the first N are neighbours."""
        conn = _ledger(*[(f'https://b.in/{"support" if n < 40 else "loans"}/{n}', 'html', None)
                         for n in range(80)])
        first = {harvest.section_of(d['url']) for d in harvest.pending(conn, limit=20)}
        spread = {harvest.section_of(d['url']) for d in harvest.pending(conn, sample=20)}
        self.assertEqual(first, {'support'}, 'a limit measures one corner of the site')
        self.assertEqual(spread, {'support', 'loans'})

    def test_a_sample_is_seeded_so_a_rerun_measures_the_same_pages(self):
        conn = _ledger(*[(f'https://b.in/{n}', 'html', None) for n in range(50)])
        self.assertEqual([d['url'] for d in harvest.pending(conn, sample=10)],
                         [d['url'] for d in harvest.pending(conn, sample=10)])


class RefusalTests(unittest.TestCase):
    """A 403 is retriable with a browser; other failures are not worth a pass."""

    def test_refused_selects_only_bot_blocked_pages_holding_no_bytes(self):
        conn = _ledger(('https://b.in/blocked', 'html', 403), ('https://b.in/gone', 'html', 404),
                       ('https://b.in/ok', 'html', 200), ('https://b.in/new', 'html', None))
        self.assertEqual([d['url'] for d in harvest.refused(conn)], ['https://b.in/blocked'])

    def test_a_rescued_page_leaves_the_retry_queue(self):
        conn = _ledger(('https://b.in/blocked', 'html', 403))
        self.assertEqual(len(harvest.refused(conn)), 1)
        conn.execute("UPDATE documents SET http_status=200, raw_path='/tmp/x.html'")
        self.assertEqual(harvest.refused(conn), [],
                         'a page with bytes is not awaiting a browser')

    def test_refusals_are_counted_apart_from_other_failures(self):
        conn = _ledger(('https://b.in/a', 'html', None), ('https://b.in/b', 'html', None))
        results = [mock.Mock(error='HTTP 403 fetching', status=403),
                   mock.Mock(error='HTTP 404 fetching', status=404)]
        with mock.patch.object(harvest, 'fetch', side_effect=results):
            counts = harvest.harvest(conn, harvest.pending(conn), report_every=1000)
        self.assertEqual((counts['failed'], counts['refused_403']), (2, 1))

    def test_a_failed_fetch_stays_pending_so_a_rerun_retries_it(self):
        """Resumability: nothing marks a page done that did not succeed."""
        conn = _ledger(('https://b.in/a', 'html', None))
        self.assertEqual(len(harvest.pending(conn)), 1)
        conn.execute("UPDATE documents SET http_status=503 WHERE url='https://b.in/a'")
        self.assertEqual(harvest.pending(conn), [],
                         'a recorded status means the attempt happened')


class HarvestLoopTests(unittest.TestCase):
    """One bad page costs that page and nothing else."""

    def _run(self, side_effect):
        conn = _ledger(('https://b.in/a', 'html', None), ('https://b.in/b', 'html', None),
                       ('https://b.in/c', 'html', None))
        with mock.patch.object(harvest, 'fetch', side_effect=side_effect) as fetcher:
            counts = harvest.harvest(conn, harvest.pending(conn), report_every=1000)
        return counts, fetcher

    def test_counts_successes_and_failures(self):
        ok = mock.Mock(error=None)
        counts, fetcher = self._run([ok, mock.Mock(error='HTTP 404'), ok])
        self.assertEqual((counts['fetched'], counts['failed']), (2, 1))
        self.assertEqual(fetcher.call_count, 3)

    def test_an_exception_does_not_stop_the_crawl(self):
        ok = mock.Mock(error=None)
        counts, fetcher = self._run([ok, RuntimeError('socket exploded'), ok])
        self.assertEqual(fetcher.call_count, 3, 'the run continued past the exception')
        self.assertEqual((counts['fetched'], counts['failed']), (2, 1))
        self.assertIn('socket exploded', counts['failures'][0]['error'])

    def test_failures_are_capped_so_a_dead_host_cannot_fill_memory(self):
        conn = _ledger(*[(f'https://b.in/{n}', 'html', None) for n in range(60)])
        with mock.patch.object(harvest, 'fetch', return_value=mock.Mock(error='HTTP 503')):
            counts = harvest.harvest(conn, harvest.pending(conn), report_every=1000)
        self.assertEqual(counts['failed'], 60)
        self.assertEqual(len(counts['failures']), 25)


class ExtractionTests(unittest.TestCase):

    def test_extractable_skips_documents_that_already_have_chunks(self):
        conn = _ledger(('https://b.in/a', 'html', 200))
        conn.execute("UPDATE documents SET raw_path='/tmp/a.html'")
        self.assertEqual(len(harvest.extractable(conn)), 1)
        document_id = conn.execute('SELECT id FROM documents').fetchone()['id']
        conn.execute('INSERT INTO chunks (document_id,section,ordinal,text,char_start) '
                     'VALUES (?,?,?,?,?)', (document_id, None, 0, 'text', 0))
        self.assertEqual(harvest.extractable(conn), [])
        self.assertEqual(len(harvest.extractable(conn, reextract=True)), 1,
                         'reextract reads bytes already held')

    def test_a_failed_refresh_does_not_hide_good_cached_bytes(self):
        """fetch_error describes the last attempt, not the bytes on disk.

        `_record` keeps a good cached copy when a refresh fails, writing the
        failure to fetch_error and last_http_status while http_status and
        raw_path still describe what was successfully fetched. Testing
        fetch_error here dropped the FD rates page from re-extraction because
        a later refresh had been refused.
        """
        conn = _ledger(('https://b.in/a', 'html', 200))
        conn.execute("UPDATE documents SET raw_path='/tmp/a.html', fetch_error="
                     "'Page.goto: net::ERR_ABORTED', last_http_status=403")
        self.assertEqual([d['url'] for d in harvest.extractable(conn)], ['https://b.in/a'])

    def test_extractable_ignores_documents_that_hold_no_bytes(self):
        conn = _ledger(('https://b.in/a', 'html', 403))
        conn.execute("UPDATE documents SET fetch_error='HTTP 403'")
        self.assertEqual(harvest.extractable(conn), [],
                         'a refused page has no raw_path and nothing to extract')

    def test_extraction_reads_the_title_from_the_page_not_the_first_row(self):
        """The FD page was titled '7 Days to 1 Month 15 Days > ...' for this reason."""
        with TemporaryDirectory() as directory:
            raw = Path(directory) / 'a.html'
            raw.write_bytes(PAGE)
            conn = _ledger(('https://b.in/interest-rates/fixed-deposit', 'html', 200))
            conn.execute('UPDATE documents SET raw_path=?', (str(raw),))
            counts = harvest.extract_all(conn, harvest.extractable(conn), report_every=1000)
            self.assertEqual(counts['failed'], 0, counts['failures'])
            self.assertEqual(counts['extracted'], 1)
            title = conn.execute('SELECT title FROM documents').fetchone()['title']
            self.assertEqual(title, 'Fixed Deposit Interest Rates')

    def test_one_corrupt_file_does_not_stop_extraction(self):
        with TemporaryDirectory() as directory:
            good = Path(directory) / 'good.html'
            good.write_bytes(PAGE)
            conn = _ledger(('https://b.in/good', 'html', 200), ('https://b.in/gone', 'html', 200))
            conn.execute("UPDATE documents SET raw_path=? WHERE url='https://b.in/good'",
                         (str(good),))
            conn.execute("UPDATE documents SET raw_path=? WHERE url='https://b.in/gone'",
                         (str(Path(directory) / 'absent.html'),))
            counts = harvest.extract_all(conn, harvest.extractable(conn), report_every=1000)
            self.assertEqual((counts['extracted'], counts['failed']), (1, 1))


class ChromeTrainingTests(unittest.TestCase):
    """A boilerplate filter trained on two pages learns whatever those two share."""

    def _pages(self, directory: str, count: int):
        conn = ledger.connect(':memory:')
        for n in range(count):
            raw = Path(directory) / f'{n}.html'
            raw.write_bytes(b'<html><body><p>Shared footer</p><p>Unique ' +
                            str(n).encode() + b'</p></body></html>')
            ledger.upsert_document(conn, f'https://b.in/{n}', 'html', 'sitemap',
                                   http_status=200, raw_path=str(raw))
        conn.commit()
        return conn

    def test_refuses_to_train_on_too_few_pages(self):
        """Two pages taught the live filter that 'Fixed Deposits' was boilerplate."""
        with TemporaryDirectory() as directory:
            conn = self._pages(directory, 2)
            result = harvest.learn_chrome(conn)
        self.assertFalse(result['trained'])
        self.assertEqual(result['pages'], 2)
        self.assertIn('boilerplate', result['reason'])

    def test_a_declined_training_run_does_not_write_a_filter(self):
        with TemporaryDirectory() as directory:
            conn = self._pages(directory, 2)
            path = Path(directory) / 'chrome.json'
            with mock.patch.object(harvest.html_chrome, 'PATH', path):
                harvest.learn_chrome(conn)
            self.assertFalse(path.exists())

    def test_trains_once_there_are_enough_pages(self):
        with TemporaryDirectory() as directory:
            conn = self._pages(directory, harvest.MINIMUM_TRAINING_PAGES)
            path = Path(directory) / 'chrome.json'
            with mock.patch.object(harvest.html_chrome, 'PATH', path):
                result = harvest.learn_chrome(conn)
            self.assertTrue(result['trained'])
            self.assertEqual(result['pages'], harvest.MINIMUM_TRAINING_PAGES)
            self.assertTrue(path.exists())
            self.assertIn('shared footer', json.loads(path.read_text(encoding='utf-8'))['blocks'],
                          'the block every page repeats is what should be learned')


class CorpusReportTests(unittest.TestCase):

    def test_report_separates_fetched_from_merely_discovered(self):
        """The number that hid this bug was a document count that mixed the two."""
        conn = _ledger(('https://b.in/a', 'html', 200), ('https://b.in/b', 'html', None),
                       ('https://b.in/c', 'html', None))
        report = harvest.corpus(conn)
        self.assertEqual(report['documents'], 3)
        self.assertEqual(report['still_unfetched'], 2)
        self.assertEqual(report['fetched'], {'sitemap/html': 1})


if __name__ == '__main__':
    unittest.main()


class SectionBreakdownTests(unittest.TestCase):
    """Which parts of a site a plain fetch can read is a per-template fact."""

    def test_section_is_the_first_path_segment(self):
        self.assertEqual(harvest.section_of('https://b.in/support/contact-us/x'), 'support')
        self.assertEqual(harvest.section_of('https://b.in/'), '(root)')

    def test_outcomes_are_tallied_per_section(self):
        with TemporaryDirectory() as directory:
            rich = Path(directory) / 'rich.html'
            rich.write_bytes(PAGE)
            bare = Path(directory) / 'bare.html'
            bare.write_bytes(b'<html><body><p>Apply now</p></body></html>')
            conn = ledger.connect(':memory:')
            for url, raw in (('https://b.in/tnc/a', rich), ('https://b.in/support/b', bare)):
                ledger.upsert_document(conn, url, 'html', 'sitemap',
                                       http_status=200, raw_path=str(raw))
            conn.commit()
            counts = harvest.extract_all(conn, harvest.extractable(conn), report_every=1000)
        self.assertEqual(counts['by_section']['tnc']['pages_with_content'], 1)
        self.assertEqual(counts['by_section']['support']['pages_with_nothing'], 1)
