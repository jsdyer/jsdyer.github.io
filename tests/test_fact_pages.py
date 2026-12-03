import json
from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from fact_pages import read_collections, write_fact_pages


class FactPagesTest(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        (self.root / "facts/data").mkdir(parents=True)
        (self.root / "facts/inputs").mkdir()
        (self.root / "facts/inputs/edition.csv").write_text("label,value\nA,8\nB,5\n")
        (self.root / "templates").mkdir()
        template = Path(__file__).resolve().parents[1] / "templates/facts.html"
        (self.root / "templates/facts.html").write_text(template.read_text())
        self.record = {
            "id": "first-sample", "topic": "Samples", "title": "A exceeds B", "fact": "A reached 8 versus 5 for B.",
            "method": "Compare the two case counts.", "question": "Which case reached 8?", "options": list("ABCD"),
            "answer": "A", "record": "https://coolcode.ca/sample/", "source": "https://example.org/edition",
            "publisher": "Sample archive", "snapshot": "Sample edition", "evidence": [
                {"label": "A", "value": "8"}, {"label": "B", "value": "5"}],
            "input": "https://coolcode.ca/facts/inputs/edition.csv",
        }

    def save(self):
        (self.root / "facts/data/samples.json").write_text(json.dumps([self.record]))

    def test_topic_permalink_static_evidence_and_checked_input_are_published_together(self):
        self.save()
        stage = self.root / "dist"
        stage.mkdir()
        write_fact_pages(stage, self.root)
        bank = json.loads((stage / "facts/bank.json").read_text())
        self.assertEqual(bank[0]["permalink"], "/facts/samples/#first-sample")
        proof = (stage / "facts/samples/index.html").read_text()
        for value in ('id="first-sample"', "Compare the two case counts.", self.record["input"], self.record["source"]):
            self.assertIn(value, proof)
        self.assertEqual((stage / "facts/inputs/edition.csv").read_bytes(),
                         (self.root / "facts/inputs/edition.csv").read_bytes())

    def test_reject_ambiguous_answer_and_missing_snapshot(self):
        self.record["options"][-1] = "a"
        self.save()
        with self.assertRaisesRegex(ValueError, "distinct choices"):
            read_collections(self.root)
        self.record["options"] = list("ABCD")
        self.save()
        (self.root / "facts/inputs/edition.csv").unlink()
        with self.assertRaisesRegex(ValueError, "missing input snapshot"):
            read_collections(self.root)
