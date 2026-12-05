"""Check scope and counting rules for the trade, fire and parliamentary facts."""
import gzip
from pathlib import Path
import runpy
import sys
import unittest
from unittest.mock import patch

MINERS = Path(__file__).resolve().parents[1] / "facts/miners"


def miner(slug):
    with patch.object(sys, "path", [str(MINERS), *sys.path]):
        return runpy.run_path(str(MINERS / (slug + ".py")))


class FindingsTest(unittest.TestCase):
    def test_trade_keeps_periods_products_and_origins_separate(self):
        totals = miner("export-markets")["totals"]
        raw = gzip.compress(
            b"month,province,destination,product,domestic_export_cad\n"
            b"202501,SK,DZ,wheat,4\n202502,SK,DZ,wheat,5\n202502,SK,US,wheat,7\n"
            b"202502,SK,DZ,all,99\n202502,AB,DZ,wheat,88\n202401,SK,DZ,wheat,77\n"
        )
        jan, feb = ("SK", "wheat", "202501"), ("SK", "wheat", "202502")
        rows = totals(raw, [jan, feb])
        self.assertEqual(rows[jan], {"DZ": 4})
        self.assertEqual(rows[feb], {"DZ": 9, "US": 7})
        with self.assertRaises(AssertionError):
            totals(raw, [("SK", "wheat", "202503")])

    def test_shared_fire_requires_one_identical_area_per_place(self):
        shared = miner("fire-perimeters")["shared"]
        row = dict(ref="A", year=2023, agency="NS", hectares=24)
        places = {"near": {"records": [dict(row, metres=10)]}, "far": {"records": [dict(row, metres=4000)]}}
        self.assertEqual(len(shared(places, places.keys(), "A")), 2)
        places["far"]["records"].append(row)
        with self.assertRaises(ValueError):
            shared(places, places.keys(), "A")
        places["far"]["records"] = [dict(row, hectares=25)]
        with self.assertRaises(AssertionError):
            shared(places, places.keys(), "A")

    def test_paired_members_do_not_change_a_zero_nay_tally(self):
        count = miner("commons-divisions")["without_nays"]
        votes = [dict(number=i, totals=row) for i, row in enumerate([[7, 0, 4], [0, 0, 4], [7, 1, 0]])]
        self.assertEqual(count(votes), [0])
