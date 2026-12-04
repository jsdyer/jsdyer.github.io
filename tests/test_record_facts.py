"""Exercise the reviewed comparisons without needing the upstream repositories."""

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
