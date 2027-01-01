"""Check the dated marks, the two office histories and discovery links."""
import csv
from datetime import date
from html import unescape
import json
from pathlib import Path
import re
import unittest
from xml.etree import ElementTree

ROOT = Path(__file__).resolve().parents[1]
SLUG = "saskatoon-postmarks-1902"
NOTES = ROOT / "field-notes"
PAGE = (NOTES / SLUG / "index.html").read_text(encoding="utf-8")


class SaskatoonPostmarksTests(unittest.TestCase):
    def test_marks(self):
        with (NOTES / SLUG / "data.csv").open(encoding="utf-8", newline="") as source:
            envelope, nutana, stratford = csv.DictReader(source)
        self.assertEqual(nutana["piece"], stratford["piece"])
        self.assertEqual(envelope["office"], "Saskatoon")
        self.assertLess(envelope["mark_date"], "1902-01-01")
        self.assertGreater(nutana["mark_date"], "1902-01-01")
        self.assertEqual((date.fromisoformat(stratford["mark_date"]) -
                          date.fromisoformat(nutana["mark_date"])).days, 4)
        for row in envelope, nutana, stratford:
            self.assertIn(row["source"], unescape(PAGE))
            self.assertIn(f'datetime="{row["mark_date"]}"', PAGE)
        self.assertIn('href="data.csv" download', PAGE)

    def test_banks(self):
        table = PAGE.split("<tbody>")[1].split("</tbody>")[0]
        self.assertEqual(re.findall(r'#office=(\d+)">([^<]+)</a>', table), [
            ("20331", "West Saskatoon"), ("11370", "Saskatoon"),
            ("11250", "Saskatoon"), ("20064", "Nutana")])
        self.assertIn('href="/postmarkplaces/saskatoon/"', PAGE)

    def test_discovery(self):
        url = f"https://coolcode.ca/field-notes/{SLUG}/"
        rss = ElementTree.parse(NOTES / "feed.xml").findall("channel/item")
        item, = [i for i in rss if i.findtext("link") == url]
        topics = json.loads((ROOT / "data/topics.json").read_text(encoding="utf-8"))
        links = [task.get("field_note") for task in topics["newspapers-and-local-history"]["tasks"]]
        self.assertIn({"slug": SLUG, "label": item.findtext("title")}, links)
        self.assertIn(f'href="{SLUG}/#experiment"', (NOTES / "index.html").read_text(encoding="utf-8"))
