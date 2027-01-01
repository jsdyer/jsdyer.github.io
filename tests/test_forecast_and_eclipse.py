"""Recheck both independently reproducible fact sets and their public games."""
import json
from pathlib import Path
import subprocess
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import preview_shelves
import try_midnight
import try_eclipse


class ClockSolarTest(unittest.TestCase):
    def test_reproduce(self):
        subprocess.run([sys.executable, ROOT/'facts/miners/clock_and_eclipse.py', '--check'], check=True)
        for slug in ['marine-midnight','eclipse-hour','four-stars']:
            cards = json.loads((ROOT/f'facts/data/{slug}.json').read_text())
            self.assertEqual(len(cards), 5)
            self.assertTrue(all(c['browseQuestion'] for c in cards))

    def test_original_dates_stay_readable(self):
        html = try_midnight.render(ROOT)
        self.assertIn("202612320000",html)
        self.assertIn("202612320430",html)
        self.assertIn("January 1, 2027",html)
        self.assertIn("Environment and Climate Change Canada",html)

    def test_home_guess(self):
        html = preview_shelves.eclipse_teaser(ROOT)
        self.assertIn("A · +944 MW",html)
        self.assertIn("B · −163 MW",html)
        self.assertIn("regained 151 MW",html)
        self.assertIn("/facts/try/eclipse/",html)

    def test_monday_handoff(self):
        html = try_eclipse.render(ROOT)
        self.assertIn("/datadrawer/new-charts/eclipse/?view=mondays",html)
        self.assertIn("+151",html)
        self.assertIn("-80",html)
