"""Check that the maintained original layout follows the live catalogue."""
from html.parser import HTMLParser
from pathlib import Path
import sys
import tempfile
import unittest
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from fact_pages import write_fact_pages
from tool_layout import write_layout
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
        rendered = render(categories, tools, (ROOT / "templates/index.html").read_text())
        with tempfile.TemporaryDirectory() as folder:
            stage = Path(folder)
            write_original_home(stage, rendered)
            # Check the generated script references against actual build output.
            write_fact_pages(stage, ROOT)
            assets = stage / "assets"
            assets.mkdir(exist_ok=True)
            (assets / "tool-metrics.js").write_bytes((ROOT / "assets/tool-metrics.js").read_bytes())
            write_layout(stage, ROOT, tools)
            generated = {path.name for path in assets.glob("*.js") if path.stat().st_size}
            self.assertTrue({"tool-layout.js", "page-views.js"} <= generated)
            page = (stage / "v1/index.html").read_text()
            write_search_files(stage, tools)
            self.assertIn("https://coolcode.ca/v1/", (stage / "sitemap-pages.xml").read_text())
        self.assertIn("v1", RESERVED)
        self.assertNotIn("noindex", page)
        self.assertIn('<link rel="canonical" href="https://coolcode.ca/v1/">', page)
        self.assertIn('<a href="/">Current homepage</a>', page)
        self.assertIn("Slackware Linux", page)
        self.assertNotIn("<base ", page)
        self.assertIn('<meta property="og:url" content="https://coolcode.ca/v1/">', page)
        self.assertEqual(page.count('>Current homepage</a>'), 1)
        old = Links(page)
        self.assertEqual(set(old.tools), {tool["id"] for tool in tools})
        for fragment in ("#install", "#workbench", "#run"):
            self.assertIn(fragment, old.urls)
        for url in old.urls:
            self.assertTrue(url.startswith(("/", "#")) or urlsplit(url).scheme, url)
            if url.startswith("#"):
                self.assertIn(url[1:], old.ids)
            elif url.startswith(("/assets/", "/favicon.svg")):
                path = Path(urlsplit(url).path.lstrip("/"))
                self.assertTrue((ROOT / path).is_file() or
                                (path.parent == Path("assets") and path.name in generated), url)
