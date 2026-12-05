"""The quiz, illustration and source table use one reviewed PeeringDB edition."""
import json
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "facts/miners"))
sys.path.insert(0, str(ROOT / "scripts"))
import exchanges
import try_exchanges


class Exchanges(unittest.TestCase):
    def test_quiz_reproduction(self):
        raw = (ROOT / "facts/experiences/exchanges.json").read_bytes()
        rows = exchanges.mine(raw)
        self.assertEqual(rows, json.loads((ROOT / "facts/data/exchanges.json").read_text()))
        self.assertEqual([row["answer"] for row in rows], ["4", "9", "5", "641", "16"])
        with self.assertRaises(ValueError):
            exchanges.mine(raw + b" ")

    def test_no_script_evidence(self):
        html = try_exchanges.render(ROOT)
        self.assertIn("AS11260 · Eastlink", html)
        self.assertIn("935 entries", html)
        self.assertIn("641 distinct ASNs", html)
        self.assertEqual(html.count('data-members="'), 28)
        self.assertIn("from=2026-12-01&amp;to=2026-12-01", html)
