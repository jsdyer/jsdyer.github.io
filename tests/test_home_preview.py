from html.parser import HTMLParser
import json
from pathlib import Path
import sys
import tempfile
import unittest
from xml.etree import ElementTree

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from build import load_catalogue, write_search_files
from home_preview import write_home_preview


class PreviewMarkup(HTMLParser):
    def __init__(self):
        super().__init__()
        self.in_directory = False
        self.index = None
        self.robots = set()

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag == "meta" and attrs.get("name") == "robots":
            self.robots = set(attrs["content"].split(","))
        if tag == "script":
            self.in_directory = attrs.get("id") == "directory-data"

    def handle_endtag(self, tag):
        if tag == "script":
            self.in_directory = False

    def handle_data(self, text):
        if self.in_directory:
            self.index = json.loads(text)


class HomePreviewTests(unittest.TestCase):
    def test_preview_includes_the_catalogue_and_stays_out_of_discovery(self):
        categories, tools = load_catalogue(ROOT)
        with tempfile.TemporaryDirectory() as tmp:
            stage = Path(tmp)
            (stage / "v2").mkdir()
            write_home_preview(stage, ROOT, categories, tools)
            markup = PreviewMarkup()
            markup.feed((stage / "v2/index.html").read_text())
            self.assertIn("noindex", markup.robots)
            self.assertCountEqual([tool["id"] for tool in tools],
                                  [tool["id"] for tool in markup.index["tools"]])
            write_search_files(stage, tools)
            for filename in ("sitemap.xml", "sitemap-pages.xml"):
                locations = ElementTree.parse(stage / filename).findall(".//{*}loc")
                self.assertFalse(any("/v2/" in loc.text for loc in locations))
