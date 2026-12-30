"""Check Field Note links and reproduce the two comparisons from their own CSVs."""
import csv
from datetime import date, timedelta
from email.utils import parsedate_to_datetime
import json
from pathlib import Path
from statistics import median
import struct
import unittest
from xml.etree import ElementTree

ROOT = Path(__file__).resolve().parents[1]
NOTES = ROOT / "field-notes"
SLUG = "where-did-chatgpt-referrals-go"
URL = f"https://coolcode.ca/field-notes/{SLUG}/"
PAGE = (NOTES / SLUG / "index.html").read_text(encoding="utf-8")


def records(name):
    with (NOTES / SLUG / name).open(encoding="utf-8", newline="") as src:
        return list(csv.DictReader(src))


class ChatGPTReferralNoteTests(unittest.TestCase):
    def test_discovery(self):
        items = ElementTree.parse(NOTES / "feed.xml").findall("channel/item")
        item, = [row for row in items if row.findtext("link") == URL]
        self.assertEqual(item.findtext("guid"), URL)
        self.assertEqual(parsedate_to_datetime(item.findtext("pubDate")).date().isoformat(), "2026-12-30")
        index = (NOTES / "index.html").read_text(encoding="utf-8")
        self.assertIn(f'href="{SLUG}/">{item.findtext("title")}</a>', index)
        self.assertIn(f'href="{SLUG}/#experiment"', index)
        topics = json.loads((ROOT / "data/topics.json").read_text(encoding="utf-8"))
        task, = [t for t in topics["how-web-pages-work"]["tasks"]
                 if t.get("field_note", {}).get("slug") == SLUG]
        self.assertEqual(task["field_note"]["label"], item.findtext("title"))
        self.assertEqual((task["tool"], task["example"], task["selection"]),
                         ("canadaanalytics", "trends/chatgpt/", "#referrers"))

    def test_article_links_and_chart(self):
        self.assertIn(f'rel="canonical" href="{URL}"', PAGE)
        self.assertIn('id="experiment"', PAGE)
        self.assertIn('/canadaanalytics/trends/chatgpt/#referrers', PAGE)
        self.assertIn(f'content="{URL}share.png"', PAGE)
        chart = (NOTES / SLUG / "share.png").read_bytes()
        self.assertEqual(chart[:8], b"\x89PNG\r\n\x1a\n")
        self.assertEqual(struct.unpack(">II", chart[16:24]), (1200, 630))

    def test_canada_visits(self):
        months = records("canada-months.csv")
        self.assertEqual([r["month"] for r in months[-3:]], ["2026-09", "2026-10", "2026-11"])
        counts = [int(r["chatgpt.com_visits"]) for r in months[-3:]]
        alt = PAGE.split('property="og:image:alt" content="')[1].split('"')[0]
        for n in counts:
            self.assertIn(f"{n:,}", alt)
            self.assertIn(f"<b>{n:,}</b>", PAGE)
        self.assertIn(f"{counts[0] - counts[-1]:,}", PAGE)
        self.assertIn(f"{1 - counts[-1] / counts[0]:.1%}", alt)
        self.assertIn(f'{int(months[-1]["all_visits"]) / int(months[-3]["all_visits"]) - 1:.1%}', PAGE)

    def test_daily_shares_and_spike(self):
        rows = records("daily-shares.csv")
        first = date(2026, 9, 1)
        self.assertEqual([r["date_utc"] for r in rows],
                         [(first + timedelta(days=i)).isoformat() for i in range(119)])
        shares = [float(r["chatgpt.com"]) for r in rows]
        medians = [median(s for r, s in zip(rows, shares) if r["date_utc"][5:7] == month)
                   for month in ("09", "10", "11", "12")]
        for m in medians:
            self.assertIn(f"<b>{m:.3f}%</b>", PAGE)
        self.assertIn(f"{1 - medians[2] / medians[0]:.1%}", PAGE)
        self.assertIn(f"{median(shares[-7:]):.3f}%", PAGE)
        self.assertIn(f"{shares[-1]:.3f}%", PAGE)
        other_days = [v for day, v in enumerate(shares[-28:], 1) if not 22 <= day <= 25]
        self.assertIn(f"{median(other_days):.3f}%", PAGE)
