import sys, unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import apod_panel as a


class Astronomy(unittest.TestCase):
    def setUp(self):
        self.item = dict(
            date="2026-12-07",
            title="Deep Andromeda",
            credit='<a href="https://example.org">Kay Ogetay</a>',
            media_type="image",
            permalink="https://science.nasa.gov/image-article/deep/",
            url="https://science.nasa.gov/image-article/deep/",
            hdurl="https://assets.science.nasa.gov/dynamicimage/M31.jpg?w=1824",
            basic_html='<img src="wrong.jpg">',
        )

    def test_original(self):
        r = a.edition(self.item)
        self.assertIn("M31.jpg", r["photo"])
        self.assertEqual(r["credit"], "Kay Ogetay")
        html = a.render([r])
        self.assertIn("Astronomy Picture of the Day (APOD)", html)
        self.assertIn('href="' + r["page"] + '"', html)
        self.assertNotIn("wrong.jpg", html)

    def test_outbound(self):
        for attributes in [
            dict(media_type="video"),
            dict(credit=""),
            dict(hdurl="javascript:1"),
            dict(hdurl="https://nasa.gov.example.org/x.jpg"),
        ]:
            self.assertFalse(a.edition({**self.item, **attributes})["photo"])
        with self.assertRaises(ValueError):
            a.edition(dict(self.item, permalink="javascript:1"))
        self.assertNotIn(
            "<script>", a.render([a.edition(dict(self.item, title="&lt;script&gt;"))])
        )

    def test_keep_previous(self):
        with patch.object(a, "urlopen", side_effect=OSError("offline")):
            self.assertEqual(a.refresh([self.item]), [self.item])
