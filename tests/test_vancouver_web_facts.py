"""Recompute the five quiz answers from the published January 2019 aggregate."""
from datetime import datetime, timedelta, timezone
from hashlib import sha256
import json
from pathlib import Path
import unittest

FACTS = Path(__file__).resolve().parents[1] / "facts"
INPUT = FACTS / "inputs/vancouver-web-2019.json"
DATA = json.loads(INPUT.read_text())
CARDS = {row["id"].removeprefix("vancouver-"): row
         for row in json.loads((FACTS / "data/vancouver-web.json").read_text())}


class VancouverWebFacts(unittest.TestCase):
    def check_card(self, key, answer, *values):
        card = CARDS[key]
        self.assertEqual(card["answer"], answer)
        self.assertEqual([item["value"] for item in card["evidence"]], [f"{v:,}" for v in values])

    def test_aggregate_edition(self):
        # Matches web/vancouver-crawl.json in jsdyer/webhistory at 98687e448b.
        self.assertEqual(sha256(INPUT.read_bytes()).hexdigest(),
                         "29e0432e02ff282fdf11d2dfa4e26c51ebe8dfcf4e4d3df66195da067f7ab1d3")
        self.assertEqual((DATA["collection"], DATA["job"], DATA["fileCount"]), (8849, 725731, 15))
        self.assertEqual(len(CARDS), 5)
        for row in CARDS.values():
            self.assertEqual(row["input"], "https://coolcode.ca/facts/inputs/" + INPUT.name)
            self.assertEqual(row["source"], "https://archive-it.org/collections/8849")
            self.assertEqual(row["publisher"], "City of Vancouver Archives")
            self.assertRegex(row["record"], r"^https://coolcode\.ca/webhistory/(\?view=(timeline|files|formats))?#vancouver$")

    def test_references_and_id_matches_have_different_denominators(self):
        dates = DATA["revisitDates"]
        a, b = dates["2017-04-20"], dates["2017-04-21"]
        total = DATA["recordTypes"]["revisit"]
        self.assertEqual(total, sum(dates.values()))
        self.check_card("april", "April 20–21, 2017", a, b, a+b, total)
        self.assertIn(f"{(a+b)/total:.1%}", CARDS["april"]["fact"])
        pairs = DATA["revisitIDs"]["filePairs"]
        same = sum(row.get(k, 0) for k, row in pairs.items())
        matched = sum(sum(row.values()) for row in pairs.values())
        cross = matched - same
        self.check_card("files", f"{cross/matched:.1%}", cross, same, pairs["4"]["2"], matched)

    def test_crawl_clock(self):
        hourly = DATA["responsesAndRevisitsByHourUTC"]
        start = datetime.fromisoformat(min(hourly)).replace(tzinfo=timezone.utc)
        counts = [hourly[(start + timedelta(hours=i)).strftime("%Y-%m-%dT%H")] for i in range(len(hourly))]
        windows = [sum(counts[i:i+12]) for i in range(len(counts)-11)]
        peak = start + timedelta(hours=windows.index(max(windows)))
        self.assertEqual(peak.astimezone(timezone(timedelta(hours=-8))).isoformat(), "2019-01-04T16:00:00-08:00")
        types = DATA["recordTypes"]
        self.assertEqual(sum(counts), types["response"] + types["revisit"])
        self.check_card("overnight", f"{max(windows)/sum(counts):.1%}", max(windows), sum(counts),
                        types["response"], types["revisit"])

    def test_uncompressed_response_blocks(self):
        sizes, counts = DATA["responseBlockBytesByFormat"], DATA["responseFormats"]
        self.assertEqual(sum(counts.values()), DATA["recordTypes"]["response"])
        self.check_card("pdf", f"{sizes['pdf']/sum(sizes.values()):.1%}", counts["pdf"],
                        sum(counts.values()), sizes["pdf"], sum(sizes.values()))
        self.assertIn(f"{counts['pdf']/sum(counts.values()):.1%}", CARDS["pdf"]["fact"])
        choices = ["image", "javascript", "video", "css"]
        self.assertEqual([key for key in choices if sizes[key] > sizes["html"]], ["video"])
        self.check_card("video", f"{counts['video']} video responses", sizes["video"], sizes["html"],
                        sizes["image"], sizes["javascript"], sizes["css"])
        self.assertIn(f"{sizes['video']/sizes['html']-1:.1%}", CARDS["video"]["fact"])
