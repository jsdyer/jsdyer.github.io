"""Offline checks for project-owned sitemaps and directory shapes."""
from contextlib import redirect_stdout
from io import BytesIO, StringIO
from email.message import Message
import gzip
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import audit_links
from audit_result_maps import audit, project_urls, result_sample


HOME = "https://coolcode.ca/example/"
TOOL = dict(url="/example/", source="https://github.com/jsdyer/example", project_sitemap=True,
            use_cases=[dict(path="guide.html")])


def document(*urls):
    entries = "".join(f"<url><loc>{url}</loc></url>" for url in urls)
    return f'<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">{entries}</urlset>'.encode()


def response(xml, url=HOME + "sitemap.xml"):
    stream = BytesIO(xml)
    stream.url = url
    stream.headers = Message()
    return stream


class ProjectSitemapTests(unittest.TestCase):
    def test_single_page_directory_requires_explicit_registration(self):
        directory = dict(path="models/", single_page=True)
        pages = [HOME, HOME+"models/"]
        xml = document(*pages)
        self.assertEqual(result_sample(xml, HOME, directory, []), (pages, set(pages)))
        with self.assertRaises(ValueError):
            result_sample(xml, HOME, dict(path="models/"), [])
        for bad in (document(HOME), document(HOME, HOME+"other/"),
                    document(*pages, HOME+"models/?choice=one"),
                    document(*pages, HOME+"models/one/")):
            with self.assertRaises(ValueError):
                result_sample(bad, HOME, directory, [])

    def test_nested_and_html_pages_allow_dates_and_arbitrary_order(self):
        pages = [HOME, HOME+"guide.html", HOME+"regions/ab/"]
        xml = document(*reversed(pages)).replace(b"</url>", b"<lastmod>2026-12-04</lastmod></url>")
        self.assertEqual(project_urls(xml, HOME, ["guide.html"]), pages)

    def test_rejects_unscoped_paths_duplicates_and_missing_examples(self):
        for path in ("../other/", "%2e%2e/other/", "guide/?q=1", "guide/#section", "data.json", "/"):
            with self.subTest(path=path), self.assertRaises(ValueError):
                project_urls(document(HOME, HOME+path), HOME)
        for xml in (
            document(HOME), document(HOME, HOME), document(HOME, "https://coolcode.ca/other/"),
            document(HOME+"one/", HOME+"two/"), document(HOME, HOME+"one/").replace(b"xmlns=", b"bad="),
            document(HOME, HOME+"one/").replace(b"</url>", b"<loc>second</loc></url>"),
            document(HOME, HOME+"one/").replace(b"</urlset>", b"<url/></urlset>"),
        ):
            with self.subTest(xml=xml), self.assertRaises(ValueError):
                project_urls(xml, HOME)
        with self.assertRaisesRegex(ValueError, "guide.html"):
            project_urls(document(HOME, HOME+"one/"), HOME, ["guide.html"])

    def test_samples_home_and_outer_pages_and_propagates_canonical_failure(self):
        xml = document(HOME, HOME+"guide.html", HOME+"a/", HOME+"z/")
        with patch("audit_result_maps.urlopen", return_value=response(xml)):
            result = audit(TOOL, lambda url, canonical: dict(url=url, ok=canonical and url!=HOME+"z/"))
        self.assertEqual([s["url"] for s in result["samples"]], [HOME, HOME+"a/", HOME+"z/"])
        self.assertEqual(result["url_count"], 4)
        self.assertFalse(result["ok"])

    def test_compressed_sitemaps_and_canonical_pages_are_checked(self):
        xml = document(HOME, HOME+"guide.html")
        source = response(gzip.compress(xml))
        source.headers['Content-Encoding'] = 'gzip'
        with patch("audit_result_maps.urlopen", return_value=source):
            self.assertTrue(audit(TOOL, lambda *_: {"ok": True})["ok"])
        for link in (HOME, HOME+"other/"):
            source = response(gzip.compress(f'<link rel="canonical" href="{link}">'.encode()), HOME)
            source.headers['Content-Encoding'] = 'gzip'
            source.status = 200
            with patch.object(audit_links, "urlopen", return_value=source):
                self.assertEqual(audit_links.check(HOME, True)["ok"], link == HOME)

    def test_bad_map_never_sends_samples(self):
        for source in (response(b"<broken"), response(document(HOME, HOME+"guide.html"), HOME+"redirect")):
            with patch("audit_result_maps.urlopen", return_value=source):
                self.assertFalse(audit(TOOL, lambda *_: self.fail("unexpected request"))["ok"])

    def test_catalogue_dispatches_both_types_and_reuses_canonical_checks(self):
        result_home = "https://coolcode.ca/records/"
        result_tool = dict(url="/records/", source=TOOL["source"], result_directory=dict(path="cases/"))
        maps = {HOME: document(HOME, HOME+"guide.html"),
                result_home: document(result_home+"cases/", result_home+"cases/one/")}
        seen = []

        def check(url, canonical=False):
            seen.append((url, canonical))
            return dict(url=url, ok=True)

        def fetch(req, timeout):
            return response(maps[req.full_url.removesuffix("sitemap.xml")], req.full_url)

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root/"data").mkdir()
            (root/"data/tools.json").write_text(json.dumps([TOOL, result_tool]))
            with (patch.object(audit_links, "ROOT", root), patch.object(audit_links, "check", check),
                  patch.object(audit_links, "data_date_path", return_value=None),
                  patch("audit_result_maps.urlopen", side_effect=fetch), redirect_stdout(StringIO())):
                self.assertFalse(audit_links.main())
            reports = json.loads((root/"link-audit.json").read_text())
        self.assertEqual({r["url"] for r in reports if "samples" in r},
                         {home+"sitemap.xml" for home in maps})
        for url in (HOME, HOME+"guide.html", result_home+"cases/one/"):
            self.assertEqual([flag for page, flag in seen if page==url], [True])
