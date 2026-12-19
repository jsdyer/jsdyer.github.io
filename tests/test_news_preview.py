from email.utils import parsedate_to_datetime
from html import unescape
import json
import re
from pathlib import Path
import shutil
import sys
import tempfile
import unittest
from xml.etree import ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from news_preview import write_news_preview, latest_notes, newest_timestamp


class NewsPreviewTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        for path in ("templates/news-preview.html", "data/preview-news.json", "field-notes/feed.xml"):
            (self.root / path).parent.mkdir(exist_ok=True)
            shutil.copy(ROOT / path, self.root / path)
        self.release_file = self.root / "data/preview-news.json"
        self.notes_file = self.root / "field-notes/feed.xml"
        self.releases = json.loads(self.release_file.read_text())
        self.stage = self.root / "dist"
        self.out = self.stage / "v2/news"

    def build(self):
        self.release_file.write_text(json.dumps(self.releases))
        return write_news_preview(self.stage, self.root)

    def test_publication_order_feeds_and_public_archive(self):
        headlines = self.build()
        self.assertEqual(headlines.count("<li>"), 3)
        page = (self.out / "index.html").read_text()
        self.assertNotIn('noindex', page)
        self.assertIn('rel="canonical" href="https://coolcode.ca/news/"', page)
        schema = json.loads(re.search(r'application/ld\+json">(.*?)</script>', page)[1])
        self.assertEqual(schema["dateModified"], newest_timestamp(self.out / "feed.xml"))
        self.assertEqual(schema["mainEntity"]["numberOfItems"], page.count('<article id='))
        self.assertIn('data-finder-kind="field-note"', page)
        self.assertIn('name="referrer" content="no-referrer"', page)
        notes = ET.parse(self.notes_file).findall("channel/item")
        for filename in ("feed.xml", "releases.xml"):
            rss = ET.parse(self.out / filename)
            self.assertEqual(rss.getroot().get("version"), "2.0")
            address = "https://coolcode.ca/news/" + filename
            self.assertIn(address, page)
            self.assertEqual(rss.find("channel/{http://www.w3.org/2005/Atom}link").get("href"), address)
            items = rss.findall("channel/item")
            self.assertEqual(len(items), len(self.releases) + (len(notes) if filename == "feed.xml" else 0))
            stamps = [parsedate_to_datetime(row.findtext("pubDate")) for row in items]
            self.assertEqual(stamps, sorted(stamps, reverse=True))
            self.assertEqual(len({row.findtext("guid") for row in items}), len(items))
            for row in items:
                self.assertTrue(row.findtext("link").startswith("https://coolcode.ca/"))
                self.assertIn(row.findtext("title"), unescape(page))
            if filename == "feed.xml":
                self.assertTrue({n.findtext("guid") for n in notes} <= {i.findtext("guid") for i in items})
                self.assertIn(items[0].findtext("title"), unescape(headlines))

    def test_series_links_keep_the_original_news_and_rss_destination(self):
        row = self.releases[0]
        row["series"] = "Cameras & light"
        self.build()
        page = (self.out / "index.html").read_text()
        self.assertIn('/feed/?kind=news&amp;series=Cameras+%26+light', page)
        self.assertIn('Cameras &amp; light →', page)
        guid = "coolcode.ca:release:" + row["id"]
        for name in ("feed.xml", "releases.xml"):
            items = ET.parse(self.out / name).findall("channel/item")
            entry, = [i for i in items if i.findtext("guid") == guid]
            self.assertEqual(entry.findtext("link"), "https://coolcode.ca" + row["path"])
            self.assertEqual([c.text for c in entry.findall("category")], ["Update", row["series"]])

    def test_new_notes_and_releases_propagate_without_changing_old_guids(self):
        self.build()
        feed = self.out / "feed.xml"
        old = [i.findtext("guid") for i in ET.parse(feed).findall("channel/item")]
        self.releases[0]["title"] = "A corrected headline"
        self.releases.append(dict(id="example", published="2080-01-01T19:30:00-07:00",
                                  title="Arts & letters", path="/facts/", summary="A < B"))
        notes = ET.parse(self.notes_file)
        item = ET.SubElement(notes.find("channel"), "item")
        for key, value in dict(title="New guide", link="https://coolcode.ca/field-notes/new/",
                               guid="stable-guide-id", pubDate="Tue, 02 Jan 2080 03:00:00 GMT",
                               description="Read it here").items():
            ET.SubElement(item, key).text = value
        notes.write(self.notes_file, encoding="utf-8")
        headlines = self.build()
        self.assertIn("Arts &amp; letters", headlines)
        self.assertIn("New guide", headlines)
        self.assertIn("New guide", latest_notes(self.root))
        rows = ET.parse(feed).findall("channel/item")
        self.assertEqual([i.findtext("guid") for i in rows], ["stable-guide-id", "coolcode.ca:release:example", *old])
        self.assertEqual(unescape(rows[1].findtext("description")), "A < B")
        before = feed.read_bytes()
        self.build()
        self.assertEqual(feed.read_bytes(), before)

    def test_reject_ambiguous_dates_duplicate_ids_and_external_links(self):
        self.releases.append(dict(self.releases[0]))
        with self.assertRaises(ValueError):
            self.build()
        self.releases.pop()
        for field, value in (("published", "2026-12-02"), ("path", "//example.org"), ("path", "/../other/")):
            old = self.releases[0][field]
            self.releases[0][field] = value
            with self.subTest(field=field, value=value), self.assertRaises(ValueError):
                self.build()
            self.releases[0][field] = old

    def test_reject_ambiguous_series(self):
        for name in ("", " Leading space", 42, "Other news"):
            self.releases[0]["series"] = name
            with self.subTest(series=name), self.assertRaises(ValueError):
                self.build()
