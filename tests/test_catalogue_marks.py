"""Check the generated artwork without network access or image dependencies."""
import hashlib
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'scripts'))
from catalogue_marks import sources


class CatalogueMarks(unittest.TestCase):
    def test_directory_and_finder_share_every_mark(self):
        css = (ROOT / 'assets/catalogue-marks.css').read_text()
        image = (ROOT / 'assets/catalogue-marks.webp').read_bytes()
        self.assertEqual(image[8:12], b'WEBP')
        self.assertIn(hashlib.sha256(image).hexdigest()[:12], css)
        for key in sources():
            self.assertIn(f'[data-tool-id="{key}"]', css)
            self.assertIn(f'[data-finder-tool="{key}"]', css)
