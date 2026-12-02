import json
from pathlib import Path
import re
import unittest
from urllib.parse import urlsplit


class FieldNoteImageTests(unittest.TestCase):
    def test_buffett_portrait_attribution_matches_visible_photo_and_source(self):
        directory = Path(__file__).resolve().parents[1] / "field-notes/warren-buffett-letters"
        page = (directory / "index.html").read_text(encoding="utf-8")
        blocks = re.findall(r'<script type="application/ld\+json">(.*?)</script>', page, re.S)
        article = next(block for block in map(json.loads, blocks) if block.get("@type") == "BlogPosting")
        image = article["image"]
        caption = re.search(r"<figcaption>(.*?)</figcaption>", page, re.S).group(1)

        self.assertEqual(image["creator"], {"@type": "Person", "name": "Mark Hirschey"})
        self.assertIn("Mark Hirschey", image["copyrightNotice"])
        self.assertIn("CC BY-SA 2.0", image["copyrightNotice"])
        self.assertIn("Mark Hirschey", caption)
        self.assertIn("Peteforsyth", caption)
        self.assertIn(image["license"], caption)
        self.assertIn(image["acquireLicensePage"], caption)

        filename = Path(urlsplit(image["contentUrl"]).path).name
        self.assertIn(f'src="{filename}"', page)
        self.assertTrue((directory / filename).is_file())
