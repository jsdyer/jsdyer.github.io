"""Check the public questions against the saved federal summaries."""
import json
from pathlib import Path
import subprocess
import sys
import unittest
from urllib.parse import parse_qs, urlsplit

ROOT = Path(__file__).resolve().parents[1]
FACTS = ROOT / "facts"


class RequestFacts(unittest.TestCase):
    def test_reproduce_and_resolve_every_summary(self):
        subprocess.run([sys.executable, str(FACTS / "miners/atip-requests.py"), "--check"], check=True)
        rows = json.loads((FACTS / "inputs/atip-requests-2026-12-06.json").read_text())
        cards = json.loads((FACTS / "data/atip-requests.json").read_text())
        expected = {",".join(row[k] for k in ("owner_org", "year", "month", "request_number"))
                    for row in rows.values()}
        seen = set()
        for card in cards:
            self.assertEqual(card["record"], card["evidence"][0]["url"])
            for item in card["evidence"]:
                if "url" not in item:
                    continue
                target = urlsplit(item["url"])
                self.assertEqual((target.netloc, target.path), ("coolcode.ca", "/atip/"))
                query = parse_qs(target.fragment)
                identity = query["record"][0]
                org, year, _, number = identity.split(",")
                self.assertEqual((query["institution"], query["year"], query["q"]), ([org], [year], [number]))
                seen.add(identity)
        self.assertEqual(seen, expected)
