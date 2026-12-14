"""Exercise the office names at both sides of the Langley transfer."""
import importlib.util
import json
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]


def load(path):
    spec = importlib.util.spec_from_file_location("story", ROOT / path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


miner = load("facts/miners/try_postmark.py")
render = load("scripts/try_postmark.py").render


class PostmarkTest(unittest.TestCase):
    def setUp(self):
        self.snapshot = json.loads((ROOT / "facts/experiences/postmark.json").read_text())

    def test_consecutive_marks(self):
        sample, mate, decoy = self.snapshot["deals"][0]
        self.assertEqual((sample["name"], sample["day"]), ("Langley Prairie", "1911-05-15"))
        self.assertEqual((mate["name"], mate["day"]), ("Murrayville", "1911-05-16"))
        self.assertEqual((decoy["name"], decoy["day"]), ("Langley Prairie", "1911-05-16"))
        self.assertEqual(sample["office"], mate["office"])
        self.assertNotEqual(mate["office"], decoy["office"])

    def test_all_marks_resolve_to_just_one_office(self):
        offices = self.snapshot["offices"]
        self.assertGreaterEqual(len(self.snapshot["deals"]), 4)
        for ref, mate, decoy in self.snapshot["deals"]:
            self.assertEqual(ref["office"], mate["office"])
            self.assertNotEqual(ref["office"], decoy["office"])
            for mark in (ref, mate, decoy):
                active = [idx for idx, row in enumerate(offices)
                          if mark["day"] >= row["start"] and
                          (row["old"] if mark["day"] < row["change"] else row["new"]) == mark["name"]]
                self.assertEqual(active, [mark["office"]])

    def test_bad_source_rejected(self):
        with self.assertRaises(ValueError):
            miner.extract(b'{}')

    def test_build_reproduces_from_histories(self):
        offices = []
        for row in self.snapshot["offices"]:
            offices.append(dict(id=row["id"], region="Langley, BC", closed=None,
                                source=self.snapshot["source"], before=row["start"],
                                names=[{"name":row["old"], "from":None if row["before"] else row["start"]},
                                       {"name":row["new"], "from":row["change"]}]))
        self.assertEqual(miner.build(offices), self.snapshot)
        offices[1]["names"][0]["from"] = "1911-05-17"
        with self.assertRaises(ValueError):
            miner.build(offices)

    def test_opening_covers_and_proof_readable_without_js(self):
        html = render(ROOT)
        for needle in ("May 15, 1911", "May 16, 1911", "Murrayville", "matches B.",
                       'href="/postmarkplaces/#names?', self.snapshot["source"]):
            self.assertIn(needle, html)
        for office in self.snapshot["offices"]:
            self.assertIn('/postmarkplaces/records/offices/' + office["id"] + '/', html)
