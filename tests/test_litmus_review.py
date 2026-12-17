"""Guard the dated review without tying future catalogue changes to a snapshot."""
from collections import Counter
import json
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]
REVIEW = ROOT / "docs/audits/litmus-2026-12-17.json"


class LitmusReview(unittest.TestCase):
    def test_evidence_is_per_task(self):
        report = json.loads(REVIEW.read_text(encoding="utf-8"))
        rows = report["tools"]
        self.assertEqual(len(rows), 427)
        self.assertEqual(len({row["id"] for row in rows}), len(rows))
        self.assertEqual(Counter(r["practical_review"] for r in rows), report["summary"])
        for row in rows:
            with self.subTest(tool=row["id"]):
                for key in ("test_case", "expected", "observed", "remaining_scope"):
                    self.assertTrue(row[key].strip())
                self.assertNotIn("Derive a common", row["test_case"])
                self.assertIn(row["practical_review"], ("verified", "partial", "issue", "blocked"))
                self.assertEqual(row["source_completeness_review"], "open")
                if row["viewport_check"]["mode"] == "live first-party rendering":
                    self.assertEqual(set(row["viewport_check"]["initial_horizontal_overflow_px"]),
                                     {"360", "1280"})
                for url in row.get("changes", []):
                    self.assertRegex(url, r"^https://github\.com/jsdyer/[a-z0-9-]+/commit/[a-f0-9]{40}$")
