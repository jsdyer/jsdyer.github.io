"""Exercise the reviewed comparisons without needing the upstream repositories."""

import gzip
import json
from pathlib import Path
import runpy
import sys
import unittest
from unittest.mock import patch
from decimal import Decimal

ROOT = Path(__file__).resolve().parents[1] / "facts"


def miner(name):
    with patch.object(sys, "path", [str(ROOT / "miners"), *sys.path]):
        return runpy.run_path(str(ROOT / "miners" / name))


class RecordFactsTest(unittest.TestCase):
    def test_registration_status_is_scoped_to_the_number(self):
        mine = miner("msb.py")["mine"]
        data = dict(fields=["legal", "number", "status", "operating", "initial"], rows=[
            ["PAYPAL CANADA CO.", "M19890412", "Ceased", "PAYPAL", "2019-10-18"],
            ["PAYPAL CANADA CO.", "N300001939", "Registered",
             "PAYPAL, HYPERWALLET, XOOM, BRAINTREE", "2026-09-16"]])
        raw = lambda: gzip.compress(json.dumps(data).encode())
        cards = mine(raw())
        self.assertEqual(cards[0]["answer"], "Ceased and Registered")
        self.assertTrue(cards[1]["record"].endswith("#msb=N300001939"))
        data["rows"][0][0] = "DIFFERENT COMPANY"
        with self.assertRaises(AssertionError):
            mine(raw())

    def test_lmia_peaks_use_separate_measures(self):
        mine = miner("lmia.py")["mine"]
        data = dict(dataset="https://example.org/quarters", quarters=[
            dict(quarter="2025Q3", lmias=13516, positions=29818),
            dict(quarter="2025Q4", lmias=12230, positions=47487),
            dict(quarter="2026Q1", lmias=10832, positions=33216),
            dict(quarter="2026Q2", lmias=9066, positions=21515)])
        cards = mine(json.dumps(data))
        self.assertEqual([r["answer"] for r in cards], ["Q4 2025", "3.88"])
        data["quarters"][0]["positions"] = 50000
        with self.assertRaises(AssertionError):
            mine(json.dumps(data))

    def test_contract_notes_and_invalid_prices(self):
        amount = miner("land.py")["amount"]
        self.assertEqual(amount("$ 1.00\n(Funds Deemed Paid)"), Decimal("1"))
        self.assertEqual(amount("$1 (Land exchange)"), Decimal("1"))
        self.assertEqual(amount("$1,235.46"), Decimal("1235.46"))
        for invalid in ("", "1,2", "$1 plus another parcel"):
            self.assertIsNone(amount(invalid))

    def test_border_comparison_uses_posted_local_dates_and_complete_numeric_days(self):
        mine = miner("border-waits.py")["mine"]
        rows = [
            dict(
                crossing="peace-arch",
                series="Current report",
                local_time=f"2026-11-{day} {i//2:02}:00",
                status="numeric",
                lower=5 if i else high,
                source_url="https://example.org/report",
            )
            for day, high in [(26, 80), (27, 40)]
            for i in range(48)
        ]
        self.assertEqual(mine(json.dumps(rows))[1]["answer"], "94")
        rows[2]["status"] = "censored"
        with self.assertRaises(AssertionError):
            mine(json.dumps(rows))

    def test_felt_share_uses_area_rows(self):
        mine = miner("felt.py")["mine"]
        data = dict(
            areaSource="https://example.org/areas",
            coverage="Example",
            retrieved="2026-11-30",
            reports=1100,
            areas=[
                dict(area=city + ", British Columbia, Canada", city=city, reports=n, intensity=i, distance=d)
                for city, n, i, d in [
                    ("Vancouver", 400, 3.4, 55),
                    ("Sechelt", 18, 4.5, 31),
                    ("Victoria", 300, 3, 141),
                    ("Walnut Grove", 282, 3.3, 87),
                ]
            ],
        )
        self.assertEqual(mine(json.dumps(data))[1]["answer"], "40%")
