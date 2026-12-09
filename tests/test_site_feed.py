from pathlib import Path
import json, sys, tempfile, unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import site_feed


class Feed(unittest.TestCase):
    def test_collections_and_new_catalogue_entry(self):
        read = site_feed.read
        with tempfile.TemporaryDirectory() as folder:
            stage = Path(folder)
            (stage / "facts").mkdir()
            (stage / "latest").mkdir()
            (stage / "facts/bank.json").write_text("[]")
            (stage / "latest/items.json").write_text('{"items":[]}')
            tools = read(ROOT / "data/tools.json")
            tools.append(
                dict(
                    id="added",
                    title="Another tool",
                    access="browser",
                    category=tools[0]["category"],
                    url="/added/",
                    description="Try this",
                    source="https://example.org",
                )
            )
            rows = list(
                site_feed.records(
                    ROOT, stage, tools, read(ROOT / "data/categories.json")
                )
            )
        listed = [r for r in rows if r["kind"] == "tools"]
        self.assertEqual({r["owner"] for r in listed}, {t["id"] for t in tools})
        self.assertEqual(len(listed), len(tools))
        self.assertTrue(
            all(r["url"].startswith("https://") for r in listed if r["install"])
        )
        self.assertEqual(len(rows), len({r["id"] for r in rows}))
        self.assertTrue(any(r.get("play") == "lake" for r in rows))
        for r in rows:
            if r["kind"] == "space" and r["image"]:
                self.assertTrue(r["credit"])
                self.assertIn(".nasa.gov/", r["url"])
        self.assertTrue(
            next(r for r in rows if r["id"] == "visual-play-imaging")["credits"]
        )

    def test_fail_closed_on_bad_links_and_duplicate_cards(self):
        row = dict(id="one", title="Example", url="/ok/")
        for items in (
            [row, row],
            [dict(row, url="javascript:alert(1)")],
            [dict(row, links=[["Bad", "//example.com"]])],
        ):
            with patch.object(site_feed, "records", return_value=items):
                with self.assertRaises(ValueError):
                    site_feed.write_feed(None, None, [], [])

    def test_reviewed_experiment_paths_and_art(self):
        entries = json.loads((ROOT / "data/feed-experiments.json").read_text())
        self.assertEqual(len(entries), len(set(r["slug"] for r in entries)))
        self.assertIn("clocks", [r["slug"] for r in entries])
        for r in entries:
            self.assertTrue(r["title"] and r["label"])
