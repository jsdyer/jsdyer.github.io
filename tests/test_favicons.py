from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from audit_favicons import audit


class TabIcons(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        (self.root / "mark.svg").write_text('<svg xmlns="http://www.w3.org/2000/svg"/>')
        (self.root / "index.html").write_text('<link rel="icon" href="./mark.svg?v=2">')
        self.record = self.root / "records" / "index.html"
        self.record.parent.mkdir()

    def test_nested_pages_and_cache_versions(self):
        self.record.write_text('<link href="../mark.svg" rel="shortcut ICON">')
        self.assertEqual(audit(self.root), 2)

    def test_missing_generic_broken_and_different_icons(self):
        (self.record.parent / "other.svg").write_text('<svg xmlns="http://www.w3.org/2000/svg"/>')
        for href in [None, "/favicon.svg", "./mark.svg", "./other.svg", "../../mark.svg"]:
            with self.subTest(href=href):
                self.record.write_text('<link rel="apple-touch-icon" href="../mark.svg">' if href is None
                                       else f'<link rel="icon" href="{href}">')
                with self.assertRaisesRegex(ValueError, "records/index.html"):
                    audit(self.root)
