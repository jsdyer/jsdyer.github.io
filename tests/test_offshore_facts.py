import json
from pathlib import Path
import subprocess
import sys
import unittest


class OffshoreFacts(unittest.TestCase):
    def test_reproduce_and_keep_sources_separate(self):
        root = Path(__file__).resolve().parents[1] / "facts"
        subprocess.run([sys.executable, root / "miners/offshore.py", "--check"], check=True)
        rows = {row["id"]: row for row in json.loads((root / "data/offshore.json").read_text())}
        self.assertEqual(len(rows), 8)
        self.assertEqual(rows["offshore-bermuda"]["evidence"][-1]["value"], "CAD $434 million")
        self.assertEqual(rows["offshore-barbados"]["answer"], "3")
        self.assertEqual(rows["offshore-canada"]["answer"], "723")
        self.assertEqual(rows["offshore-dates"]["evidence"][-1]["value"], "630")
        self.assertEqual(rows["offshore-auditor"]["answer"], "Auditor")
        self.assertIn("53.2%", rows["offshore-panama"]["fact"])
        for row in rows.values():
            investment = "#positions" in row["record"]
            self.assertEqual("statcan.gc.ca" in row["source"], investment)
            self.assertEqual("icij.org" in row["source"], not investment)
            if investment:
                self.assertIn("cannot identify investors", row["method"])
