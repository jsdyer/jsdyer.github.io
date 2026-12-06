"""Keep rental comparisons tied to the exact series and months visitors see."""
import json
from pathlib import Path
import runpy
import sys
import unittest
from unittest.mock import patch
from urllib.parse import parse_qs, urlsplit

FACTS = Path(__file__).resolve().parents[1] / "facts"


class RentalFactsTest(unittest.TestCase):
    def test_change_uses_own_base_and_rejects_wrong_product_or_missing_month(self):
        with patch.object(sys, "path", [str(FACTS / "miners"), *sys.path]):
            change = runpy.run_path(str(FACTS / "miners/rental-inflation.py"))["change"]
        data = {"rentSeries": {"v": ["Canada", "Rent"]},
                "rent": {"v": {"2025-10": 160, "2026-10": 152}}}
        self.assertEqual(change(data, "v", "Canada", "Rent", "2025-10")[0], -5)
        with self.assertRaises(ValueError):
            change(data, "v", "Canada", "Rented accommodation", "2025-10")
        with self.assertRaises(ValueError):
            change(data, "v", "Canada", "Rent", "2024-10")

    def test_each_record_reopens_its_evidence(self):
        cards = json.loads((FACTS / "data/rental-inflation.json").read_text())
        self.assertEqual(cards[0]["answer"], "66.3%")
        for card in cards:
            url = urlsplit(card["record"])
            self.assertEqual((url.path, url.fragment), ("/inflation-basket/", "rental-inflation"))
            query = parse_qs(url.query)
            _, months, left, right = card["evidence"]
            self.assertEqual(months["value"], f"{query['rentFrom'][0]} to {query['rentTo'][0]}")
            for key, item in (("rentA", left), ("rentB", right)):
                self.assertIn(f"({query[key][0]})", item["label"])
