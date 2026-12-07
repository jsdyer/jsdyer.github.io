"""Keep published homepage routes clean and old addresses safe to open."""
from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from home_routes import publish_home


class HomeRoutes(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.stage = Path(tmp.name)
        self.old = self.stage / "v2"
        (self.old / "news").mkdir(parents=True)
        (self.old / "index.html").write_text("<title>Home</title>")
        (self.old / "news/index.html").write_text('<meta property="og:title" content="News">')
        (self.old / "news/feed.xml").write_bytes(b"<rss/>")

    def test_only_html_forwards(self):
        self.assertEqual(publish_home(self.stage, []), {"news"})
        for path, url in [("index.html", "/"), ("news/index.html", "/news/")]:
            old = (self.old / path).read_text()
            self.assertIn(f'href="https://coolcode.ca{url}"', old)
            self.assertIn("location.search + location.hash", old)
            self.assertIn(f'content="0;url={url}"', old)
            self.assertIn("noindex", old)
            self.assertNotIn("page-views.js", old)
            self.assertNotIn("location.replace", (self.stage / path).read_text())
        self.assertIn('property="og:title"', (self.old / "news/index.html").read_text())
        for base in (self.stage, self.old):
            self.assertEqual((base / "news/feed.xml").read_bytes(), b"<rss/>")

    def test_new_section_cannot_hide_project_or_existing_file(self):
        with self.assertRaisesRegex(ValueError, "existing destination"):
            publish_home(self.stage, [{"url": "/news/"}])
        (self.stage / "news").mkdir()
        with self.assertRaisesRegex(ValueError, "existing destination"):
            publish_home(self.stage, [])
