"""Check the fixed Cabinet edition independently of the Spring Clock checkout."""
from importlib.util import module_from_spec, spec_from_file_location
from itertools import product
import json
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]


def module(path):
    spec = spec_from_file_location("cabinet_spring", ROOT / path)
    mod = module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


class SpringNotes(unittest.TestCase):
    def test_provenance(self):
        miner = module("facts/miners/try_spring.py")
        with self.assertRaises(ValueError):
            miner.extract(b"{}")
        data = json.loads((ROOT / "facts/experiences/spring.json").read_text())
        self.assertEqual(data["input"], miner.URL)
        self.assertEqual(data["edition"], "2026-08-31")
        calendars = data["calendars"]
        self.assertEqual(len(calendars), 18)
        self.assertEqual(len({row['region'] for row in calendars.values()}), 5)
        self.assertEqual(sum(row['count'] for row in calendars.values()), 921)
        for row in calendars.values():
            groups = row["groups"]
            self.assertEqual(tuple(groups), miner.KINDS)
            combos = list(product(*groups.values()))
            self.assertEqual(len(combos), row["count"])
            self.assertEqual(len({tuple(r["name"] for r in combo) for combo in combos}), len(combos))
            for options in groups.values():
                self.assertEqual(max(x["n"] for x in options), options[0]["n"])
                self.assertTrue(all(x["n"] >= 5 and 61 <= x["day"] <= 244 and x["day"] % .5 == 0 for x in options))

    def test_static_worked_example(self):
        html = module("scripts/try_spring.py").render(ROOT)
        example = html.split("<noscript>")[1].split("</noscript>")[0]
        self.assertIn("Apr 18 · Ice off (7 site-days)", example)
        self.assertIn("Apr 28 / Apr 29 · Spring Peeper", example)
        self.assertIn("May 12 · Dandelion", example)
        self.assertIn("May 15 / May 16 · Common Purple Lilac", example)
        self.assertIn("place=NS&amp;year=2004", example)
        self.assertEqual(html.count("https://www.naturewatch.ca/download_data/"), 3)
