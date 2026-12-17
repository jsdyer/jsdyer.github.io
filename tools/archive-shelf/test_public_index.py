"""Keep the public page citations aligned with the checked-in original issues."""
import json
import re
import shutil
import subprocess
import unittest

import build_public_index as public


@unittest.skipUnless(shutil.which("pdftotext") and shutil.which("pdfinfo"), "requires Poppler")
class PublicIndexTest(unittest.TestCase):
    def test_published_index_and_issue_links_match_sources(self):
        for path, expected in public.generate().items():
            self.assertEqual(path.read_text(encoding="utf-8"), expected, path.name)
        script = (public.SHELF / "archive-pages.js").read_text(encoding="utf-8")
        issues = json.loads(script[len("const archiveIssues = "):-2])
        # Check physical page counts independently of the text extractor.
        files = [issue["file"] for issue in issues]
        on_disk = {str(pdf.relative_to(public.SHELF)) for pdf in (public.SHELF / "issues").glob("*.pdf")}
        self.assertEqual(set(files), on_disk)
        self.assertEqual(len(set(files)), len(files))
        self.assertEqual(len({row["date"] for row in issues}), len(files))
        for row in issues:
            with self.subTest(pdf=row["file"]):
                info = subprocess.check_output(["pdfinfo", str(public.SHELF / row["file"])], text=True)
                self.assertEqual(len(row["pages"]), int(re.search(r"^Pages:\s+(\d+)", info, re.M)[1]))
        pages = sum(len(row["pages"]) for row in issues)
        self.assertGreaterEqual(pages, 295)
        html = (public.SHELF / "index.html").read_text(encoding="utf-8")
        self.assertIn(f"Search {pages} pages", html)
        self.assertIn(f">{len(files)} complete issues<", html)
        hits = [(issue["date"], page) for issue in issues
                for page, text in enumerate(issue["pages"], 1)
                if re.search(r"\bdial\W+up\b", text, re.IGNORECASE)]
        self.assertEqual(hits, [("2001-07-26", 2), ("2003-09-23", 5), ("2006-08-15", 7)])
