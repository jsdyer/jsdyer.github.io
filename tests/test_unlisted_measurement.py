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
