import json
from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from site_pages import write_site_pages


class SitePages(unittest.TestCase):
    def test_only_public_catalogue_documents_get_stable_ids(self):
        with tempfile.TemporaryDirectory() as tmp:
            stage = Path(tmp)
            (stage / "assets").mkdir()
            for route, meta in {"": "", "v1": "", "field-notes/example": "", "news": "",
                                "facts/questions/example": "", "api": "", "admin": "", "example-tool": "",
                                "v2/preview": '<meta name="robots" content="noindex">',
                                "topics/redirect": '<meta http-equiv="refresh" content="0;url=/">'}.items():
                file = stage / route / "index.html"
                file.parent.mkdir(parents=True, exist_ok=True)
                file.write_text('<head><title>Fish &amp; chips · CoolCode</title>' + meta + '</head>')
            write_site_pages(stage, [{"id": "example-tool"}])
            pages = json.loads((stage / "assets/site-pages.json").read_text())
            self.assertEqual(sorted(pages), json.loads((stage / "assets/site-page-ids.json").read_text()))
            self.assertEqual({row["path"] for row in pages.values()},
                             {"/", "/v1/", "/field-notes/example/", "/facts/questions/example/", "/news/"})
            self.assertEqual(pages["8a5edab282632443"]["path"], "/")
            self.assertEqual(pages["4d90f9eae384bff7"]["path"], "/news/")
            for key, row in pages.items():
                html = (stage / row["path"].lstrip("/") / "index.html").read_text()
                self.assertIn(f'content="{key}"', html)
                self.assertEqual(html.count("page-views.js"), 1)
            self.assertIn("Fish & chips", [row["title"] for row in pages.values()])
            for path in ["api", "admin", "example-tool", "v2/preview", "topics/redirect"]:
                self.assertNotIn("coolcode-page", (stage / path / "index.html").read_text())
