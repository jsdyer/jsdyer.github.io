import json
from pathlib import Path
import subprocess
import sys
import unittest


class ImporterFacts(unittest.TestCase):
    def test_saved_edition_and_independent_lists(self):
        root = Path(__file__).resolve().parents[1] / "facts"
        subprocess.run([sys.executable, root / "miners/importers.py", "--check"], check=True)
        rows = {r["id"]: r for r in json.loads((root / "data/importers.json").read_text())}
        self.assertEqual(len(rows), 8)
        self.assertEqual(rows["importers-computers"]["answer"], "79.35%")
        self.assertEqual(rows["importers-games"]["answer"], "TD Synnex")
        self.assertEqual(rows["importers-tires"]["answer"], "About 2.4 times as much")
        self.assertEqual(rows["importers-coffee"]["evidence"][-1]["value"], "CAD $324,139,934")
        self.assertEqual([e["value"] for e in rows["importers-bananas"]["evidence"]], ["13", "41", "28"])
        self.assertEqual(rows["importers-cocoa"]["answer"], "4")
        self.assertTrue(all("?year=2024#" in row["record"] for row in rows.values()))
