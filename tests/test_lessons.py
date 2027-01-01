from pathlib import Path
import json
import sys
import tempfile
import unittest
from xml.etree import ElementTree

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import lessons


class ProjectNotebook(unittest.TestCase):
    def test_readable_without_scripts_and_feed_links(self):
        rows = lessons.load(ROOT)
        with tempfile.TemporaryDirectory() as scratch:
            folder = Path(scratch)
            lessons.build(folder, ROOT)
            page = (folder / "lessons/index.html").read_text()
            items = ElementTree.parse(folder / "lessons/feed.xml").findall("channel/item")
            self.assertEqual(len(items), len(rows))
            self.assertEqual({item.findtext("guid") for item in items},
                             {lessons.URL + "#" + r["id"] for r in rows})
            self.assertNotIn("{{", page)
            for entry in rows:
                self.assertEqual(page.count(f'<article id="{entry["id"]}"'), 1)
                self.assertIn(f'href="#{entry["id"]}"', page)
                self.assertIn(entry["check"].split()[0], page)

    def test_validation_and_escaping(self):
        entry = lessons.load(ROOT)[0]
        html = lessons.article(dict(entry, story='A <script> & "quotes"'), 1)
        self.assertIn('A &lt;script&gt; &amp; &quot;quotes&quot;', html)
        with tempfile.TemporaryDirectory() as scratch:
            root = Path(scratch)
            (root / "data").mkdir()
            for rows in [[entry, entry], [dict(entry, updated="2026-12-32")],
                         [dict(entry, links=[["Bad", "javascript:alert(1)"]])],
                         [dict(entry, links=[])], [dict(entry, check="")]]:
                (root / "data/lessons.json").write_text(json.dumps(rows))
                with self.assertRaises(ValueError):
                    lessons.load(root)
