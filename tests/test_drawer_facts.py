import json
import subprocess
import sys
import unittest
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from fact_pages import read_collections, browse_prompt, fact_card


class DrawerFacts(unittest.TestCase):
    def test_canada_in_charts(self):
        subprocess.run(
            [sys.executable, ROOT / "facts/miners/canada-in-charts.py", "--check"],
            check=True,
        )
        rows = read_collections(ROOT)["canada-in-charts"]
        self.assertEqual([r["answer"] for r in rows], [
            "60%", "Halifax then Langley", "About 37 cm", "0.9%", "20%", "90"
        ])
        for r in rows:
            self.assertTrue(r["browseQuestion"])
            self.assertIn(r["answer"], r["options"])
            self.assertIn("at=", r["record"])

    def test_inside_charts_has_dated_links_and_reproducible_answers(self):
        subprocess.run(
            [sys.executable, ROOT / "facts/miners/inside-charts.py", "--check"],
            check=True,
        )
        rows = read_collections(ROOT)["inside-charts"]
        self.assertEqual([r["answer"] for r in rows], [
            "September", "About 13.5%", "2017", "8 am and 3 pm", "April"
        ])
        for row in rows:
            link = urlsplit(row["record"])
            self.assertEqual(link.path, "/datadrawer/")
            self.assertEqual(set(parse_qs(link.query)), {"card", "at"})
            self.assertIn(row["answer"], row["options"])
            self.assertEqual(len(row["evidence"]), 2)
            self.assertTrue(all("at=" in x["url"] for x in row["evidence"]))

    def test_reviewed_games_match_questions_and_chart_windows(self):
        subprocess.run(
            [sys.executable, ROOT / "facts/miners/data-drawer.py", "--check"],
            check=True,
        )
        rows = read_collections(ROOT)["data-drawer"]
        self.assertEqual(sum("prompt" in row for row in rows), 1)
        source = ROOT / rows[0]["input"].lstrip("/")
        games = {"drawer-" + r["slug"]: r for r in json.loads(source.read_text())}
        self.assertEqual(set(games), {r["id"] for r in rows})
        self.assertIn(rows[0]["input"], (ROOT / "templates/home-v2.html").read_text())
        for row in rows:
            game = games[row["id"]]
            self.assertEqual(browse_prompt(row), game["question"])
            self.assertIn("?play=" + game["slug"] + "#guess", fact_card(row))
            u = urlsplit(row["record"])
            self.assertEqual(u.fragment, "explore")
            self.assertEqual(
                parse_qs(u.query),
                dict(
                    drawer=[game["k"]],
                    id=[game["id"]],
                    **{
                        "from": [str(game["cut"]) + "-01"],
                        "to": [str(game["end"]) + "-01"],
                    }
                ),
            )
