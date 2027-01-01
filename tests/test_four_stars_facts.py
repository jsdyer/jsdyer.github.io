"""Keep the quiz in agreement with the January 1 Science Arcade spectra."""
import json
from pathlib import Path
import runpy
import subprocess
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
MINER = ROOT / "facts/miners/four-stars.py"
DATA = json.loads((ROOT / "facts/inputs/four-stars-2027-01-01.json").read_text())
CARDS = {row["id"].removeprefix("four-stars-"): row
         for row in json.loads((ROOT / "facts/data/four-stars.json").read_text())}
READ = runpy.run_path(str(MINER))["reading"]


class FourStarsFacts(unittest.TestCase):
    def test_reproduce_offline_and_open_the_right_cursor(self):
        subprocess.run([sys.executable, MINER, "--check"], check=True)
        self.assertEqual(set(CARDS), {"sodium", "hydrogen", "tie", "colour", "red"})
        for key, view, nm in (("sodium", "sodium", "589.345"), ("hydrogen", "hydrogen", "656.282"),
                              ("tie", "hydrogen", "656.000"), ("colour", "visible", "400.0"),
                              ("red", "visible", "700.0")):
            row = CARDS[key]
            self.assertEqual(row["record"], f"https://coolcode.ca/sciencearcade/four-stars/#view={view}&nm={nm}")
            self.assertEqual(row["publisher"], "ChromaStar by Dr. Ian Short, Saint Mary’s University")
            self.assertEqual(row["source"], DATA["source"])
            self.assertTrue(row["browseQuestion"])
            self.assertLessEqual(len(row["fact"]), 160)
            self.assertEqual(len(set(row["options"])), 4)
            self.assertIn(row["answer"], row["options"])

    def test_dwarf_and_giant_swap_order(self):
        dwarf, giant = (DATA["models"][key] for key in ("dwarf", "giant"))
        self.assertEqual((dwarf["kelvin"], giant["kelvin"]), (4000, 4000))
        self.assertEqual(10 ** (dwarf["log_g_cgs"] - giant["log_g_cgs"]), 1000)
        self.assertEqual(CARDS["sodium"]["answer"], "Only the giant")
        self.assertEqual(CARDS["hydrogen"]["answer"], "Red dwarf")
        for view, wavelength, expected in (("sodium", 589.345, [44.2, 87.1]), ("hydrogen", 656.282, [78.0, 63.8])):
            self.assertEqual([round(READ(DATA["windows"][view], star, wavelength)[1], 1)
                              for star in ("dwarf", "giant")], expected)

    def test_apparent_tie_depends_on_rounding(self):
        window = DATA["windows"]["hydrogen"]
        sun, hot = (READ(window, star, 656.282)[1] for star in ("sun", "hot"))
        self.assertGreater(sun, hot)
        self.assertEqual([round(x, 1) for x in (sun, hot)], [43.8, 43.8])
        self.assertEqual([round(READ(window, star, 656)[1], 1) for star in ("sun", "hot")], [88.9, 79.5])
        self.assertEqual(CARDS["tie"]["answer"], "Sun-like")

    def test_colour_comparison_holds_surface_gravity_fixed(self):
        window = DATA["windows"]["visible"]
        self.assertEqual(DATA["models"]["sun"]["log_g_cgs"], DATA["models"]["dwarf"]["log_g_cgs"])
        for key, peak in (("dwarf", 700), ("sun", 400)):
            self.assertEqual(max([400, 700], key=lambda nm: READ(window, key, nm)[0]), peak)
        self.assertEqual(CARDS["colour"]["answer"], "Red then violet")

    def test_lowest_relative_curve_has_the_highest_absolute_flux(self):
        window = DATA["windows"]["visible"]
        flux, pct = zip(*(READ(window, star, 700) for star in ("dwarf", "giant", "sun", "hot")))
        self.assertEqual([round(x / 1e6, 2) for x in flux], [12.64, 12.98, 65.56, 291.31])
        self.assertEqual([round(x, 1) for x in pct], [100.0, 100.0, 64.6, 25.5])
        self.assertEqual(round(flux[3] / flux[0]), 23)
        self.assertEqual(CARDS["red"]["answer"], "Vega-like")
        with self.assertRaisesRegex(ValueError, "No bracket"):
            READ(window, "hot", 850)


if __name__ == "__main__":
    unittest.main()
