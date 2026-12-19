from pathlib import Path
import json, sys, tempfile, unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import site_feed
import sync_feed
from hashlib import sha256


class Feed(unittest.TestCase):
    def test_public_requires_both_publisher_and_exact_host(self):
        pairs = {"example.gov": ["Agency"]}

        def match(url, name="Agency"):
            return site_feed.public_record(dict(source=url, publisher=name), pairs)

        self.assertTrue(match("https://example.gov/a"))
        self.assertFalse(match("https://example.gov/a", "Other"))
        for url in [
            "http://example.gov/a",
            "https://example.gov.other.org/",
            "https://example.gov@other.org/",
        ]:
            self.assertFalse(match(url))

    def test_evidence_for_this_edition_only(self):
        with tempfile.TemporaryDirectory() as folder:
            stage = Path(folder)
            for value in ["17", "18"]:
                proof = dict(
                    method="Count",
                    rows=[dict(label="Year", value=value)],
                    archive="/input.json",
                )
                item = dict(
                    id="fact-test",
                    kind="facts",
                    topic="Test",
                    title="How many?",
                    url="/test/",
                    links=[["Source", "/test/"]],
                    proof=proof,
                )
                with patch.object(site_feed, "records", return_value=[item]):
                    site_feed.write_feed(stage, ROOT, [], [])
                record = site_feed.read(stage / "feed/cards.json")[0]
                path = stage / record["proof"].lstrip("/")
                self.assertEqual(path.stem, sha256(path.read_bytes()).hexdigest())
                self.assertEqual(site_feed.read(path), proof)
            self.assertEqual(len(list((stage / "feed/evidence").glob("*.json"))), 2)

    def test_new_experiments_sync_and_incomplete_import_keeps_previous(self):
        first = dict(
            slug="one",
            title="What?",
            intro="Try it",
            label="Model",
            references=[["Paper", "https://example.org/paper"]],
        )
        second = dict(first, slug="two")
        inputs = {}

        def offer(rows, slugs=("one", "two")):
            inputs[sync_feed.ARCADE + "feed.json"] = json.dumps(
                dict(schema="coolcode.science.v1", items=rows)
            )
            links = "".join(
                "<url><loc>" + sync_feed.ARCADE + k + "/</loc></url>" for k in slugs
            )
            inputs[sync_feed.ARCADE + "sitemap.xml"] = (
                '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">'
                + links
                + "</urlset>"
            )

        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "models.json"
            path.write_text(json.dumps([first]))
            offer([first, second])
            sync_feed.sync(path, inputs.__getitem__)
            self.assertEqual(site_feed.read(path), [first, second])
            original = path.read_bytes()
            for rows, slugs in [
                ([first], ["one"]),
                ([first, second], ["one"]),
                ([first, second, second], ["one", "two"]),
                ([first, dict(second, references=[])], ["one", "two"]),
                (
                    [first, dict(second, references=[["Bad", "javascript:bad"]])],
                    ["one", "two"],
                ),
            ]:
                offer(rows, slugs)
                with self.assertRaises(ValueError):
                    sync_feed.sync(path, inputs.__getitem__)
                self.assertEqual(path.read_bytes(), original)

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
        releases = [r for r in read(ROOT / "data/preview-news.json") if r.get("series")]
        news = {r["id"]: r for r in rows if r["kind"] == "news"}
        for release in releases:
            item = news["news-" + release["id"]]
            self.assertEqual(item["series"], release["series"])
            self.assertIn(item["series"], item["label"])
            self.assertEqual(item["url"], release["path"])
            self.assertFalse(item.get("publicSource"))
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
