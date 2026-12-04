"""Check that the maintained original layout follows the live catalogue."""
from html.parser import HTMLParser
from pathlib import Path
import sys
import tempfile
import unittest
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from build import RESERVED, load_catalogue, render, write_original_home, write_search_files


class Links(HTMLParser):
    def __init__(self, html):
        super().__init__()
        self.ids, self.urls, self.tools = set(), [], []
        self.feed(html)

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if "id" in attrs:
            self.ids.add(attrs["id"])
        if "data-tool-id" in attrs:
            self.tools.append(attrs["data-tool-id"])
        for name in ("href", "src", "action"):
            if name in attrs:
                self.urls.append(attrs[name])


class OriginalHomepage(unittest.TestCase):
    def test_original_layout_keeps_catalogue_and_fragment_navigation(self):
        categories, tools = load_catalogue()
        root_page = render(categories, tools, (ROOT / "templates/index.html").read_text())
        with tempfile.TemporaryDirectory() as folder:
            stage = Path(folder)
            write_original_home(stage, root_page)
            page = (stage / "v1/index.html").read_text()
            write_search_files(stage, tools)
            self.assertNotIn("https://coolcode.ca/v1/", (stage / "sitemap-pages.xml").read_text())
        self.assertIn("v1", RESERVED)
        self.assertIn('<meta name="robots" content="noindex,follow">', page)
        self.assertIn('<link rel="canonical" href="https://coolcode.ca/">', page)
        self.assertIn('<a href="/">Current homepage</a>', page)
        self.assertIn("Slackware Linux", page)
        self.assertNotIn("<base ", page)
        old, current = Links(page), Links(root_page)
        self.assertEqual(old.tools, current.tools)
        self.assertEqual(set(old.tools), {tool["id"] for tool in tools})
        self.assertEqual(old.ids, current.ids)
        for fragment in ("#install", "#workbench", "#run"):
            self.assertIn(fragment, old.urls)
        for url in old.urls:
            self.assertTrue(url.startswith(("/", "#")) or urlsplit(url).scheme, url)
            if url.startswith("#"):
                self.assertIn(url[1:], old.ids)
            elif url.startswith(("/assets/", "/favicon.svg")):
                self.assertTrue((ROOT / urlsplit(url).path.lstrip("/")).is_file(), url)
