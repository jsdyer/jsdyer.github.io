from datetime import date
import json
from pathlib import Path
import re
import sys
import tempfile
import unittest
from xml.etree import ElementTree

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import crawl_study
from build import RESERVED, write_search_files
from site_pages import write_site_pages


class Study(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.stage = Path(folder.name)
        self.root = self.stage / "crawl-study"
        crawl_study.build(self.stage, date(2026, 12, 27))
        self.index = (self.root / "index.html").read_text()

    def test_finite_public_experiment(self):
        self.assertIn("crawl-study", RESERVED)
        (self.stage / "assets").mkdir()
        write_site_pages(self.stage, [])
        self.assertEqual(json.loads((self.stage / "assets/site-pages.json").read_text()), {})
        self.assertEqual({p.name for p in self.root.iterdir() if p.is_dir()}, {
            "links", "map", "both", "forward", "reverse", "changing", "stable",
            "allowed", "excluded", "html", "json"})
        self.assertEqual(len(list(self.root.rglob("*.html"))), 241)
        self.assertEqual(len(list(self.root.rglob("*.json"))), 25)
        for path in self.root.rglob("*.html"):
            page = path.read_text()
            self.assertIn('src="/assets/tool-finder.js"', page)
            self.assertNotRegex(page, r'tool-metrics|page-views|prefetch|prerender|href="/crawl-study/map/')
            if path.parent != self.root:
                self.assertLess(path.stat().st_size, 2048)
                self.assertNotRegex(page, r'href="/crawl-study/[a-z]+/\d')
                self.assertEqual("noindex" not in page, path.parent.parent.name in {"map", "both"})

    def test_discovery_routes_and_rule(self):
        write_search_files(self.stage, [])
        sitemap = ElementTree.parse(self.stage / "sitemap-pages.xml")
        site = "https://coolcode.ca"
        mapped = {el.text.removeprefix(site) for el in sitemap.findall(".//{*}loc")}
        self.assertEqual(mapped, {"/", "/crawl-study/"} | {
            f"/crawl-study/{group}/{n:02d}/" for group in ["map", "both"] for n in range(1, 25)})
        self.assertEqual((self.stage / "robots.txt").read_text().splitlines(), [
            "User-agent: *", "Allow: /", "Disallow: /crawl-study/excluded/", "Sitemap: https://coolcode.ca/sitemap.xml"])
        self.assertIn('href="/sitemap-pages.xml"', self.index)
        hrefs = re.findall('href="(/crawl-study/[^"]+)"', self.index)
        self.assertCountEqual(hrefs, ["/crawl-study/study.css"] + [
            "/" + path.relative_to(self.stage).as_posix().removesuffix("index.html")
            for path in self.root.glob("*/*/index.html") if path.parent.parent.name != "map"] +
            [f"/crawl-study/json/{n:02d}.json" for n in range(1, 25)])

    def test_source_order_and_balanced_pairs(self):
        for group in ("forward", "reverse"):
            cards = re.findall(r'href="/crawl-study/' + group + r'/(\d+)/"', self.index)
            self.assertEqual(list(map(int, cards)), list(range(1, 25))[::1 if group == "forward" else -1])
        for a, b in (("allowed", "excluded"), ("stable", "changing"), ("html", "json"), ("links", "both")):
            links = re.findall(f'href="/crawl-study/({a}|{b})/', self.index)
            self.assertEqual(links, [a, b, b, a] * 12)

    def test_html_json_parity(self):
        for n in range(1, 25):
            page = (self.root / f"html/{n:02d}/index.html").read_text()
            record = json.loads((self.root / f"json/{n:02d}.json").read_text())
            for key in ["code", "label", "meaning", "example", "fieldNote", "source"]:
                self.assertIn(str(record[key]), page)

    def test_only_weekly_cards_change(self):
        self.assertEqual(json.loads((self.root / "edition.json").read_text()), {
            "version": 1, "stable": "2026-12-14", "changing": "2026-12-21", "recordsPerGroup": 24})
        with tempfile.TemporaryDirectory() as tmp:
            crawl_study.build(Path(tmp), date(2026, 12, 28))
            new = Path(tmp) / "crawl-study"
            self.assertEqual(json.loads((new / "edition.json").read_text())["changing"], "2026-12-28")
            for path in self.root.glob("*/*/index.html"):
                old = path.read_text()
                updated = (new / path.relative_to(self.root)).read_text()
                self.assertEqual(old != updated, path.parent.parent.name == "changing")
                if old != updated:
                    self.assertIn("Mon, 28 Dec 2026", updated)
                    def timestamp(page):
                        return int(re.search(r'Unix time <b>(\d+)', page)[1])
                    self.assertEqual(timestamp(updated) - timestamp(old), 7 * 86400)
