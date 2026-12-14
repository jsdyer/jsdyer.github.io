"""Geometry and fallback checks for the frozen Nightfinder pass."""
import json
from pathlib import Path
import re
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from try_exposure import render


class Exposure(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = json.loads((ROOT / 'facts/experiences/exposure.json').read_text())
        cls.html = render(ROOT)

    def test_monotonic_path_and_vertical_limiting_edge(self):
        d = self.data
        self.assertEqual(d["norad"], 25544)
        self.assertEqual(d["centre"], "2026-12-17T14:13:05.531Z")
        self.assertEqual(d["step"], .25)
        p = d["samples"]
        self.assertEqual(len(p), 321)
        self.assertEqual(p[160], [0, 0])
        for (a, b), (x, y) in zip(p, p[1:]):
            self.assertTrue(x < a and y < b)
        self.assertTrue(all(abs(x)/18 <= abs(y)/12 for x, y in p))

    def test_every_lens_has_a_solution(self):
        p = self.data['samples']
        lenses = [int(v) for v in re.findall(r'data-mm="(\d+)"', self.html)]
        self.assertEqual(len(lenses), 6)
        for mm in lenses:
            self.assertTrue(any((p[160-i][1]-p[160+i][1])*mm >= .8*24 and
                                max(p[160-i][1], -p[160+i][1])*mm < 12
                                for i in range(2, 121)), mm)

    def test_static_frame_with_sources(self):
        p = self.data['samples']
        fraction = (p[140][1] - p[180][1]) * 85 / 24
        self.assertAlmostEqual(fraction, .26079, places=4)
        self.assertIn("26.0% of the height", self.html)
        self.assertIn(f"{self.data['revision']}/web/iss-replay.json", self.html)
        self.assertIn('/nightfinder/#satellite-camera', self.html)
        self.assertIn('celestrak.org/NORAD', self.html)
