from hashlib import sha256
from html.parser import HTMLParser
import json
from pathlib import Path
import shutil
import sys
import tempfile
import unittest
from urllib.parse import urljoin
from xml.etree import ElementTree

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from build import load_catalogue, write_search_files
from home_preview import EXHIBITS, PICKER_GROUPS, write_home_preview


class PreviewMarkup(HTMLParser):
    def __init__(self):
        super().__init__()
        self.in_directory = False
        self.in_manifest = False
        self.manifest = {}
        self.index = None
        self.robots = set()
        self.visible_panels = []
        self.selected_tabs = []
        self.assets = []
        self.nav = ""
        self.subject_links = []
        self.activity_links = []
        self.examples = []
        self.guides = []
        self.hrefs = set()
        self.question_tag = None
        self.heading_count = 0

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag == "h1":
            self.heading_count += 1
        if attrs.get("id") == "hero-title":
            self.question_tag = tag
        if tag == "nav":
            self.nav = attrs.get("aria-labelledby") or attrs.get("aria-label", "")
        if tag == "a" and attrs.get("href"):
            href = attrs["href"]
            self.hrefs.add(urljoin("https://coolcode.ca/", href))
            if self.nav.startswith("subject-"):
                self.subject_links.append((self.nav.removeprefix("subject-"), href))
            elif self.nav.startswith("activity-"):
                self.activity_links.append((self.nav.removeprefix("activity-"), href))
            elif self.nav.startswith("example-group-"):
                self.examples.append(href)
            elif self.nav == "Topic guides":
                self.guides.append(href)
        if tag == "meta" and attrs.get("name") == "robots":
            self.robots = set(attrs["content"].split(","))
        if tag == "script":
            self.in_directory = attrs.get("id") == "directory-data"
            self.in_manifest = attrs.get("id") == "visual-assets"
        if attrs.get("role") == "tabpanel" and "hidden" not in attrs:
            self.visible_panels.append(attrs["id"])
        if attrs.get("role") == "tab" and attrs.get("aria-selected") == "true":
            self.selected_tabs.append((attrs["aria-controls"], attrs["href"]))
        if tag == "script" and "src" in attrs:
            self.assets.append(attrs["src"])
        if tag == "link" and attrs.get("rel") == "stylesheet":
            self.assets.append(attrs["href"])

    def handle_endtag(self, tag):
        if tag == "nav":
            self.nav = ""
        if tag == "script":
            self.in_directory = False
            self.in_manifest = False

    def handle_data(self, text):
        if self.in_directory:
            self.index = json.loads(text)
        if self.in_manifest:
            self.manifest = json.loads(text)


class HomePreviewTests(unittest.TestCase):
    def test_home_includes_catalogue_and_keeps_visual_urls(self):
        categories, tools = load_catalogue(ROOT)
        with tempfile.TemporaryDirectory() as tmp:
            stage = Path(tmp)
            shutil.copytree(ROOT / "v2/assets", stage / "v2/assets")
            write_home_preview(stage, ROOT, categories, tools, features={"forum": True, "webring": True})
            self.assertEqual(json.loads((stage / "visuals.json").read_text()),
                             [{"id": slug, "title": label} for slug, label, *_ in EXHIBITS])
            site_map = PreviewMarkup()
            map_html = (stage / "site-map/index.html").read_text()
            site_map.feed(map_html)
            self.assertIn("noindex", site_map.robots)
            self.assertIn("follow", site_map.robots)
            self.assertNotIn("nofollow", map_html.lower())
            self.assertIn("https://coolcode.ca/connections/#together", site_map.hrefs)
            for tool in tools:
                if tool["access"] == "browser":
                    self.assertIn(urljoin("https://coolcode.ca/", tool["url"]), site_map.hrefs)
            board = (stage / "community/index.html").read_text()
            self.assertIn('content="noindex,nofollow,noarchive"', board)
            self.assertIn("connect-src 'none'", board)
            self.assertIn("form-action 'none'", board)
            self.assertNotIn("tool-metrics.js", board)
            self.assertNotIn("{{", board)
            items = json.loads(board.split('id="items">', 1)[1].split('</script>', 1)[0])
            for tool in tools:
                self.assertIn("tool:" + tool["id"], items)
            for slug, *_ in EXHIBITS:
                self.assertEqual(items["view:" + slug][1], "../" + slug + "/")
            self.assertEqual(items["fact:winterroads-dettah-rebound"][1],
                             "/facts/winterroads/#winterroads-dettah-rebound")
            markup = PreviewMarkup()
            landing = (stage / "index.html").read_text()
            markup.feed(landing)
            self.assertNotIn("noindex", markup.robots)
            self.assertEqual((markup.heading_count, markup.question_tag), (1, "h2"))
            self.assertCountEqual(markup.subject_links, [
                (item["category"], item["url"]) for item in tools if item["access"] == "browser"])
            for tool in markup.index["tools"]:
                self.assertIn(tool["url"], markup.hrefs)
                if tool.get("install"):
                    self.assertIn(tool["install"], markup.hrefs)
            guides = json.loads((ROOT / "data/topics.json").read_text())
            self.assertCountEqual(markup.guides, ["/topics/"] + [f"/topics/{slug}/" for slug in guides])
            examples = {urljoin(tool["url"], case["path"])
                        for tool in tools for case in tool.get("use_cases", [])}
            self.assertIn("/priceatlas/nunavut-food-price-survey/", markup.examples)
            self.assertEqual(len(markup.examples), len(set(markup.examples)))
            self.assertLessEqual(set(markup.examples), examples)
            self.assertIn('rel="canonical" href="https://coolcode.ca/"', landing)
            self.assertIn('href="/v1/"', landing)
            self.assertIn("location.search + location.hash", (stage / "v2/index.html").read_text())
            self.assertEqual(markup.visible_panels, ["dd-shopfronts"])
            for slug, files in markup.manifest.items():
                for kind, filename in files.items():
                    contents = (stage / "assets" / filename).read_bytes()
                    self.assertEqual(filename.split(".")[-2], sha256(contents).hexdigest()[:12])
                    if kind == "panel":
                        expected = (ROOT / "templates" / f"v2-{slug}.html").read_text()
                        if "{{EXAMPLE_DATA}}" in expected:
                            before, after = expected.split("{{EXAMPLE_DATA}}")
                            rendered = json.loads(contents)
                            self.assertTrue(rendered.startswith(before) and rendered.endswith(after))
                            embedded = rendered[len(before):-len(after)]
                            self.assertNotIn("<", embedded)
                            if slug == "archiveweight":
                                crawl = json.loads((ROOT / "facts/inputs/vancouver-web-2019.json").read_text())
                                expected_data = {key: crawl[key] for key in ("responseFormats", "responseBlockBytesByFormat")}
                                self.assertEqual(sum(expected_data["responseFormats"].values()), 18253)
                                self.assertEqual(sum(expected_data["responseBlockBytesByFormat"].values()), 8462451481)
                            else:
                                expected_data = json.loads((ROOT / "data" / f"v2-{slug}.json").read_text())
                            self.assertEqual(json.loads(embedded), expected_data)
                        else:
                            self.assertEqual(json.loads(contents), expected)
                    else:
                        self.assertEqual(contents, (ROOT / "v2/assets" / f"{slug}.{kind}").read_bytes())
            self.assertCountEqual([tool["id"] for tool in tools],
                                  [tool["id"] for tool in markup.index["tools"]])
            activities = json.loads((ROOT / "data/experiences.json").read_text())
            self.assertCountEqual(markup.activity_links, [(row["kind"], row["href"]) for row in activities])
            self.assertEqual([row["href"] for row in activities],
                             [row["href"] for row in markup.index["experiences"]])
            for row in markup.index["experiences"]:
                self.assertIn(row["kind"], markup.index["kinds"])
                self.assertNotIn("markers", row)
                self.assertNotIn("related", row)
            self.assertIn(f'Showing 1–4 of {len(tools) + len(activities)} results', landing)
            self.assertIn(f'Tools <b>{len(tools)}</b>', landing)
            self.assertIn('href="/explore/"', landing)
            for trail in markup.index["trails"]:
                self.assertIn(f'href="/explore/#trail-{trail["id"]}"', landing)
            self.assertIn('href="/topics/what-happened-to-old-websites/"', landing)
            self.assertCountEqual([row[0] for row in EXHIBITS],
                                  [slug for members in PICKER_GROUPS.values() for slug in members])
            for view, *_ in EXHIBITS:
                with self.subTest(view=view):
                    folder = stage / view
                    exhibit = PreviewMarkup()
                    exhibit.feed((folder / "index.html").read_text())
                    self.assertIn("noindex", exhibit.robots)
                    self.assertEqual((exhibit.heading_count, exhibit.question_tag), (1, "h1"))
                    self.assertFalse(exhibit.subject_links)
                    self.assertFalse(exhibit.activity_links)
                    self.assertFalse(exhibit.examples)
                    self.assertEqual(exhibit.visible_panels, ["dd-" + view])
                    [(panel, href)] = exhibit.selected_tabs
                    self.assertEqual(panel, "dd-" + view)
                    self.assertEqual((folder / href).resolve(), folder.resolve())
                    self.assertTrue(exhibit.assets)
                    for asset in exhibit.assets:
                        shared = asset.partition("?")[0]
                        if shared in ("/assets/catalogue-marks.css", "/assets/christmas-strip.css", "/assets/christmas-season.js",
                                      "/assets/community-poll.css", "/assets/community-poll.js"):
                            self.assertTrue((ROOT / shared.lstrip("/")).is_file())
                            continue
                        path = (folder / asset).resolve()
                        self.assertTrue(path.is_file(), asset)
                        name, digest, extension = path.name.rsplit(".", 2)
                        original = ROOT / "v2/assets" / f"{name}.{extension}"
                        self.assertEqual(path.read_bytes(), original.read_bytes())
                        self.assertEqual(digest, sha256(path.read_bytes()).hexdigest()[:12])
            write_search_files(stage, tools)
            for filename in ("sitemap.xml", "sitemap-pages.xml"):
                locations = ElementTree.parse(stage / filename).findall(".//{*}loc")
                self.assertFalse(any("/v2/" in loc.text for loc in locations))
                if filename == "sitemap-pages.xml":
                    self.assertIn("https://coolcode.ca/news/", [loc.text for loc in locations])
