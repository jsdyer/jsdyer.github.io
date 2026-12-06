import json
from pathlib import Path
import runpy
import unittest


class AviationFacts(unittest.TestCase):
    def test_saved_edition_and_quiz(self):
        root = Path(__file__).resolve().parents[1] / "facts"
        miner = runpy.run_path(str(root / "miners/aviation-reports.py"))
        data = json.loads(miner["INPUT"].read_text())
        rows = miner["mine"](data)
        self.assertEqual(rows, json.loads(miner["OUTPUT"].read_text()))
        self.assertEqual(data["totalBeforeSelectingLabels"], 23384)
        self.assertEqual([r["answer"] for r in rows[:5]], ["2", "August", "35", "Vancouver (CYVR)", "7"])
        self.assertEqual([e["value"] for e in rows[-1]["evidence"]], ["49", "47", "2"])
        self.assertTrue(all("#year=2025&event=" in row["record"] for row in rows))
