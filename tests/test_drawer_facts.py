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
