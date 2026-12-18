from contextlib import redirect_stdout
import io
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import audit_editorial_coverage as audit


class EditorialCoverageTests(unittest.TestCase):
    def setUp(self):
        self.catalogue = [
            {"id": key, "title": key.title(), "access": "browser", "url": f"/{key}/"}
            for key in ("older", "both", "preview", "topic", "gap")
        ]
        self.catalogue[2]["use_cases"] = [{"path": "compare/"}]
        self.catalogue.append({"id": "desktop", "access": "install"})
        self.gallery = {"cards": [
            {"id": "example", "href": "/both/?year=1995#chart"},
            {"id": "compare", "href": "/preview/compare/#pair"},
            {"id": "gap", "href": "/topics/how-canada-works/gap/"},
            {"id": "indirect", "href": "/connections/gap/?tool=gap"},
            {"id": "foreign", "href": "https://elsewhere.invalid/gap/"},
            {"id": "foreign-relative", "href": "//elsewhere.invalid/gap/"},
            {"id": "other", "href": "/gap/unregistered/"},
        ]}
        self.topics = {
            "music": {"tasks": [{"tool": "both"}, {"tool": "topic"}, {"tool": "topic"}]},
            "history": {"tasks": [{"tool": "topic", "selection": "#part"}]},
        }

    def test_review_distinguishes_each_gap_and_keeps_destination_evidence(self):
        previous = audit.baseline_ids({"tools": [{"id": "older"}, {"id": "retired"}]})
        report = audit.coverage(self.catalogue, self.gallery, self.topics, previous)
        self.assertEqual(report["reviewed"], 4)
        self.assertEqual(report["missing_gallery"], ["gap", "topic"])
        self.assertEqual(report["missing_topic"], ["gap", "preview"])
        self.assertEqual(report["neither"], ["gap"])
        self.assertEqual(report["tools"]["both"]["gallery"], ["/both/?year=1995#chart"])
        self.assertEqual(report["tools"]["preview"]["gallery"], ["/preview/compare/#pair"])
        self.assertEqual(report["tools"]["topic"]["topics"], ["history", "music"])

    def test_empty_or_duplicate_baseline_does_not_reclassify_everything_as_new(self):
        for rows in ([], [{"id": ""}], [{"id": "same"}, {"id": "same"}]):
            with self.subTest(rows=rows), self.assertRaises(ValueError):
                audit.baseline_ids(rows)

    def test_advisory_cli_accepts_a_saved_catalogue_and_can_ignore_the_baseline(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(audit, "ROOT", Path(tmp)):
            data = Path(tmp) / "data"
            data.mkdir()
            for name, value in (("tools", self.catalogue), ("visual-gallery", self.gallery),
                                ("topics", self.topics)):
                (data / f"{name}.json").write_text(json.dumps(value))
            previous = Path(tmp) / "previous.json"
            previous.write_text(json.dumps(self.catalogue[:1]))
            with redirect_stdout(io.StringIO()) as output:
                self.assertEqual(audit.main(["--baseline", str(previous)]), 0)
            self.assertIn("Neither placement (1)  gap", output.getvalue())
            with redirect_stdout(io.StringIO()) as output:
                self.assertEqual(audit.main(["--all", "--json"]), 0)
            report = json.loads(output.getvalue())
            self.assertEqual(report["reviewed"], 5)
            self.assertEqual(report["neither"], ["gap", "older"])
            self.assertIsNone(report["baseline"])
