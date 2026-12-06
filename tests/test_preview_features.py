from pathlib import Path
import shutil
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from build import load_catalogue
from home_preview import write_home_preview


class OptionalFeatures(unittest.TestCase):
    def test_features_are_independent_and_poll_remains(self):
        categories, tools = load_catalogue(ROOT)
        for forum, ring in ((False, False), (True, False), (False, True), (True, True)):
            with self.subTest(forum=forum, ring=ring), tempfile.TemporaryDirectory() as tmp:
                stage = Path(tmp)
                preview = stage / "v2"
                for name in ("assets", "indie", "link", "webring"):
                    shutil.copytree(ROOT / "v2" / name, preview / name)
                write_home_preview(stage, ROOT, categories, tools, features={"forum": forum, "webring": ring})
                self.assertEqual((preview / "community/index.html").exists(), forum)
                self.assertEqual((preview / "webring/index.html").exists(), ring)
                for name in ("index.html", "v2/orbit/index.html"):
                    html = (stage / name).read_text()
                    self.assertIn("data-featured-poll", html)
                    self.assertIn('href="/directory/"', html)
                    self.assertEqual('id="discuss-view"' in html, forum)
                    self.assertEqual('href="/v2/webring/"' in html, ring)
                for path in preview.rglob("*.html"):
                    html = path.read_text()
                    self.assertNotIn("<!-- optional:", html)
                    for enabled, slug in ((forum, "community"), (ring, "webring")):
                        if not enabled:
                            for prefix in ("../", "/v2/"):
                                self.assertNotIn(f'href="{prefix}{slug}/', html)
