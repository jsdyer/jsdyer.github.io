"""Check the generated artwork without network access or image dependencies."""
import hashlib
import json
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'scripts'))
from mark_registry import sources, GROUPS, group_icon
from catalogue_marks import previous_keys, stylesheet


class CatalogueMarks(unittest.TestCase):
    def test_directory_and_finder_share_every_mark(self):
        css = (ROOT / 'assets/catalogue-marks.css').read_text()
        image = (ROOT / 'assets/catalogue-marks.webp').read_bytes()
        self.assertEqual(image[8:12], b'WEBP')
        self.assertIn(hashlib.sha256(image).hexdigest()[:12], css)
        tools = json.loads((ROOT / 'data/tools.json').read_text())
        self.assertEqual(set(sources()), {t['id'] for t in tools if t['access'] == 'browser'})
        for kind in GROUPS:
            self.assertTrue((ROOT / group_icon(kind).lstrip('/')).is_file())
            self.assertIn(f'[data-finder-kind="{kind}"]', css)
        for key in sources():
            self.assertIn(f'[data-tool-id="{key}"]', css)
            self.assertIn(f'[data-finder-tool="{key}"]', css)

    def test_append_preserves_layout_across_releases_and_rejects_stale_inputs(self):
        keys = ["one", "two", *("@" + kind for kind in (*GROUPS, "site")), "added-later"]
        css = stylesheet(keys, b"sheet")
        self.assertEqual(previous_keys(css, b"sheet", [*keys, "another"]), keys)
        with self.assertRaises(ValueError):
            previous_keys(css, b"different sheet", keys)
        with self.assertRaises(ValueError):
            previous_keys(css, b"sheet", keys[1:])
