import json
from pathlib import Path
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'scripts'))
from measurement import measurement_ids, unlisted_tools


class UnlistedMeasurementTests(unittest.TestCase):
    def test_promoted_gallery_retains_one_measurement_id(self):
        public = json.loads((ROOT / 'data/tools.json').read_text())
        self.assertIn('townheritage', {t['id'] for t in public})
        self.assertEqual(measurement_ids(ROOT, public).count('townheritage'), 1)

    def test_unlisted_id_is_measured_without_becoming_public(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / 'data').mkdir()
            row = {'id': 'review', 'title': 'Review', 'source': 'https://github.com/jsdyer/review'}
            (root / 'data/unlisted-tools.json').write_text(json.dumps([row]))
            public = [{'id': 'public'}]
            self.assertEqual(measurement_ids(root, public), ['public', 'review'])
            self.assertEqual(public, [{'id': 'public'}])

    def test_duplicate_or_public_identity_is_rejected(self):
        row = {'id': 'review', 'title': 'Review prototype', 'source': 'https://github.com/jsdyer/review'}
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory); (root / 'data').mkdir()
            path = root / 'data/unlisted-tools.json'
            path.write_text(json.dumps([row, row]))
            with self.assertRaises(ValueError): unlisted_tools(root, [])
            path.write_text(json.dumps([row]))
            with self.assertRaises(ValueError): unlisted_tools(root, [{'id': 'review'}])

    def test_empty_unlisted_registry_is_supported(self):
        with tempfile.TemporaryDirectory() as directory:
            self.assertEqual(measurement_ids(Path(directory), [{'id': 'public'}]), ['public'])


class TrafficSectionTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        (self.root / 'data').mkdir()
        self.path = self.root / 'data/traffic-sections.json'
        self.section = dict(id='border-daily', title='Daily crossings', parent='borderpulse', path='crossings/daily/')
        self.tools = [dict(id='borderpulse', access='browser'), dict(id='cli', access='install')]

    def test_extra_counters_have_no_repository_or_alias(self):
        self.path.write_text(json.dumps([self.section]))
        self.assertEqual(measurement_ids(self.root, self.tools), ['border-daily', 'borderpulse', 'cli'])
        self.assertEqual(unlisted_tools(self.root, self.tools), [])

    def test_reject_bad_names_overlapping_paths_and_ineligible_owners(self):
        for change in [dict(id='site'),dict(parent='cli'),dict(id='borderpulse'),dict(parent='missing'),
                       dict(path='/'),dict(path='../other/'),dict(path='a/?q=private'),dict(id='border-other'),
                       dict(id='other',path='crossings/'),dict(id='other',path='crossings/daily/a/')]:
            with self.subTest(change=change):
                self.path.write_text(json.dumps([self.section, self.section | change]))
                with self.assertRaises(ValueError):
                    measurement_ids(self.root, self.tools)

    def test_overlaps_with_merged_routes_are_rejected(self):
        alias=dict(id='crossings',parent='borderpulse',title='Earlier',source='https://github.com/jsdyer/crossings')
        (self.root/'data/unlisted-tools.json').write_text(json.dumps([alias]))
        self.path.write_text(json.dumps([self.section]))
        with self.assertRaises(ValueError):
            measurement_ids(self.root, self.tools)
