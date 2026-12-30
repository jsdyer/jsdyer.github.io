"""Keep the interactive Field Notes, their downloads and their discovery links together."""
import json
from pathlib import Path
import re
import struct
import unittest
from xml.etree import ElementTree

ROOT = Path(__file__).resolve().parents[1]
NOTES = ROOT / "field-notes"
CASES = {
    "vancouver-richards-parking-tickets": 12,
    "translink-new-years-eve-tap-out": 4,
    "canadian-payphone-revenue": 26,
    "fireballs-eight-minutes-apart": 4,
    "toronto-warming-centres-83": 7,
    "ottawa-reddit-x-advertising": 10,
    "route-555-crowded-direction": 173,
    "counterfeit-toonies-29-coins": 3,
    "dettah-ice-road-three-winters": 33,
    "willoughby-active-map": 6,
    "ottawa-halifax-freenets": 3,
}


class DataNotesTests(unittest.TestCase):
    def test_links_and_sources(self):
        topics = json.loads((ROOT / "data/topics.json").read_text(encoding="utf-8"))
        links = [task["field_note"] for topic in topics.values()
                 for task in topic["tasks"] if "field_note" in task]
        rss = ElementTree.parse(NOTES / "feed.xml").findall("channel/item")
        index = (NOTES / "index.html").read_text(encoding="utf-8")
        for slug in CASES:
            with self.subTest(slug=slug):
                url = f"https://coolcode.ca/field-notes/{slug}/"
                page = (NOTES / slug / "index.html").read_text(encoding="utf-8")
                item, = [i for i in rss if i.findtext("link") == url]
                title = item.findtext("title")
                self.assertIn({"slug": slug, "label": title}, links)
                self.assertEqual(index.count(f'href="{slug}/"'), 1)
                self.assertIn(f'href="{slug}/#experiment"', index)
                self.assertIn(f'rel="canonical" href="{url}"', page)
                self.assertIn(f'content="{url}share.png"', page)
                article, crumbs = json.loads(re.search(r'application/ld\+json">(.*?)</script>', page)[1])
                self.assertEqual((article["url"], article["headline"]), (url, title))
                self.assertEqual(crumbs["itemListElement"][-1]["item"], url)
                self.assertTrue(article["citation"])
                self.assertTrue(all(s.startswith("https://") for s in article["citation"]))
                self.assertNotIn("mail.google.com", page)
                self.assertNotIn("@gmail.com", page)
                self.assertNotIn("2026/617", page)
                png = (NOTES / slug / "share.png").read_bytes()
                self.assertEqual(png[:8], b"\x89PNG\r\n\x1a\n")
                self.assertEqual(struct.unpack(">II", png[16:24]), (1200, 630))

    def test_local_variants_and_downloads(self):
        for slug, count in CASES.items():
            with self.subTest(slug=slug):
                folder = NOTES / slug
                page = (folder / "index.html").read_text(encoding="utf-8")
                self.assertEqual(page.count('id="experiment"'), 1)
                self.assertEqual(page.count('id="sources"'), 1)
                self.assertIn('src="../records.js"', page)
                self.assertIn('<div class="actions" hidden>', page)
                keys = re.findall(r'<template data-key="([^"]+)">', page)
                self.assertEqual(len(keys), count)
                self.assertEqual(len(set(keys)), count)
                initial = page.split('aria-atomic="true">')[1].split('</div>\n <figcaption>')[0]
                self.assertIn(initial, re.findall(r'<template data-key="[^"]+">(.*?)</template>', page, re.S))
                downloads = re.findall(r'href="([^"]+\.csv)" download', page)
                self.assertIn("data.csv", downloads)
                self.assertCountEqual(downloads, [path.name for path in folder.glob("*.csv")])

    def test_round_payphone_revenue_only_once(self):
        page = (NOTES / "canadian-payphone-revenue/index.html").read_text(encoding="utf-8")
        self.assertIn("2015 · 113.18¢", page)
        self.assertIn("2021 · 56.61¢", page)
