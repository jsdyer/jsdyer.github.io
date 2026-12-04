"""Guard the distinctions behind the December 2026 quiz answers."""
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "facts/miners"))
import coasts


class CoastalFactsTest(unittest.TestCase):
    def test_cruise_overlap_uses_only_calls_with_both_times(self):
        calls = [["A", 900, 1380], ["B", 1200, 1440], ["C", 1200, 1440],
                 ["D", 1260, 1440], ["Unknown departure", 1300, None]]
        data = {"VIC": {"name": "Victoria", "edition": "test", "checked_at": "2026-12-04",
                        "days": {"2027-05-07": calls}}}
        row = next(coasts.harbour(data))
        self.assertEqual(row["answer"], "Two hours")
        self.assertEqual(len(row["evidence"]), 4)
        calls[0][2] -= 30
        with self.assertRaisesRegex(ValueError, "source changed"):
            next(coasts.harbour(data))

    def test_matching_holiday_counts_alone_do_not_prove_shared_dates(self):
        rows = [{"day": f"2026-01-{d:02}", "places": ["BC", "NS"] if d <= 6 else ["BC"]}
                for d in range(1, 12)]
        data = {"years": {"2026": rows}, "saved": "2026-12-02",
                "places": {p: {"url": "https://example.org/" + p} for p in ("BC", "NS")}}
        self.assertEqual(next(coasts.holidays(data))["answer"], "All six")
        rows[0]["places"].remove("NS")
        rows.append({"day": "2026-02-01", "places": ["NS"]})
        with self.assertRaisesRegex(ValueError, "source changed"):
            next(coasts.holidays(data))
