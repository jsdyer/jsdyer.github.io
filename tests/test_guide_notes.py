from io import BytesIO
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import Mock, patch
from urllib.error import HTTPError

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
from build import load_catalogue, render_entry
from sync_guides import BEGIN, END, GitHubReads, guide_source, import_notes, read_note
from sync_readme import describe, markdown_text


class GuideNotesTests(unittest.TestCase):
    def test_marker_supersedes_legacy_sentence_and_preserves_accented_text(self):
        source = f'Older advice.\n\n{BEGIN}\nCompare the two years.\nMissing values stay blank.\n{END}'
        self.assertEqual(read_note(source, 'Older advice'), 'Compare the two years. Missing values stay blank.')
        for bad in [END + BEGIN, BEGIN, BEGIN + END, source + END]:
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                read_note(bad)

    def test_reworded_sentence_refreshes_and_failure_retains_last_good_note(self):
        tool = {'id':'a', 'readme':{'lead':'Missing years', 'note':'Previous note.'}}
        self.assertEqual(import_notes([tool], lambda _: 'Overview. Missing years are blank.'), [])
        self.assertEqual(tool['readme']['note'], 'Missing years are blank.')
        self.assertTrue(import_notes([tool], lambda _: 'Missing years mean A. Missing years mean B.'))
        self.assertEqual(tool['readme']['note'], 'Missing years are blank.')

    def test_directory_has_the_guide_note_and_homepage_stays_concise(self):
        categories, tools = load_catalogue()
        for tool in tools:
            with self.subTest(tool=tool['id']):
                self.assertIn(markdown_text(tool['readme']['note']), describe(tool, tool['access']))
                changed = dict(tool, readme={'note':'A unique guide-only detail.'})
                self.assertNotIn('A unique guide-only detail.', render_entry(changed, tool['access']))


class GitHubReadsTests(unittest.TestCase):
    def setUp(self):
        self.github = GitHubReads()
        self.clock = 100
        timing = patch('sync_guides.time')
        fake = timing.start()
        self.addCleanup(timing.stop)
        fake.monotonic.side_effect = lambda: self.clock
        fake.sleep.side_effect = self.advance
        fake.time.return_value = 0
        self.tool = {'id':'demo', 'source':'https://github.com/jsdyer/demo', 'readme':{'note':'Old.'}}

    def advance(self, seconds):
        self.clock += seconds

    @staticmethod
    def error(status, after='0'):
        return HTTPError('https://raw.githubusercontent.com/', status, 'Test', {'Retry-After':after}, None)

    def test_recovers_once_and_respects_retry_after(self):
        body = BytesIO(f'{BEGIN}Updated.{END}'.encode())
        with patch('sync_guides.urlopen', side_effect=[self.error(503, '8'), body]) as fetch:
            self.assertEqual(import_notes([self.tool], github=self.github), [])
        self.assertEqual((fetch.call_count, self.clock, self.github.retries), (2, 108, 1))
        self.assertEqual(self.tool['readme']['note'], 'Updated.')

    def test_failure_stays_visible_and_the_next_pool_observes_the_pause(self):
        with patch('sync_guides.urlopen', side_effect=[self.error(502), self.error(503), self.error(504)]) as fetch:
            self.assertIn('504', import_notes([self.tool], github=self.github)[0])
        self.assertEqual((fetch.call_count, self.clock), (3, 125))
        self.assertEqual(self.tool['readme']['note'], 'Old.')
        self.assertEqual(self.github.read(lambda _: self.clock, self.tool), 145)

    def test_unavailable_host_stops_within_one_budget_but_local_guides_still_load(self):
        fetch = Mock()
        with patch('sync_guides.urlopen', side_effect=[self.error(503) for _ in range(9)]) as remote:
            for _ in range(4):
                self.assertTrue(import_notes([self.tool], github=self.github))
            self.assertEqual(remote.call_count, 9)
        self.assertEqual(self.clock, 215)
        with self.assertRaises(OSError):
            self.github.read(fetch)
        fetch.assert_not_called()
        with TemporaryDirectory() as folder:
            (Path(folder) / 'demo').mkdir()
            (Path(folder) / 'demo/README.md').write_text('Local.')
            tool = {'source':'https://github.com/jsdyer/jsdyer.github.io/tree/main/demo'}
            self.assertEqual(guide_source(tool, Path(folder), github=self.github), 'Local.')

    def test_no_retry_of_permanent_errors_invalid_guide_or_long_retry_after(self):
        for failure in (self.error(403), self.error(404), self.error(429),
                        BytesIO(b'invalid'), self.error(503, 'Thu, 01 Jan 1970 00:03:00 GMT')):
            with patch('sync_guides.urlopen', side_effect=[failure]) as remote:
                self.assertTrue(import_notes([self.tool], github=self.github))
                self.assertEqual(remote.call_count, 1)
                self.assertEqual(self.tool['readme']['note'], 'Old.')
        self.assertEqual((self.clock, self.github.retries), (100.5, 0))


    def test_two_transient_failures_and_a_successful_manifest_share_the_budget(self):
        fetch = Mock(side_effect=[self.error(503), self.error(503), 'guide', 'manifest'])
        self.assertEqual(self.github.read(fetch), 'guide')
        self.assertEqual(self.github.read(fetch), 'manifest')
        self.assertEqual((self.clock, self.github.retries), (125.125, 2))
