import json
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import preview_discovery
from home_preview import EXHIBITS


class DiscoveryIndexTests(unittest.TestCase):
    def test_index_covers_all_public_collections_with_local_links(self):
        groups = json.loads(preview_discovery.build(ROOT, EXHIBITS))
        facts = [row for f in (ROOT / "facts/data").glob("*.json") for row in json.loads(f.read_text())]
        sites = json.loads((ROOT / "data/community-directory.json").read_text())["entries"]
        notes = [p for p in (ROOT / "field-notes").glob("*/index.html")]
        self.assertEqual(len(groups["facts"]), len(facts))
        self.assertEqual(len(groups["sites"]), len(sites))
        self.assertTrue({f"/field-notes/{p.parent.name}/" for p in notes}
                        <= {row[1] for row in groups["notes"]})
        picks = json.loads((ROOT / "data/finder-highlights.json").read_text())
        expected = {"examples": {p["href"] for p in picks}, "visuals": {f"/{slug}/" for slug, *_ in EXHIBITS}}
        for key, items in groups.items():
            if key in expected:
                self.assertEqual({r[1] for r in items}, expected[key])
            self.assertEqual(len(items), len({row[1] for row in items}))
            for title, url, context, description in items:
                self.assertTrue(title and context and description)
                if key in expected:
                    self.assertTrue(url.startswith("/") and not url.startswith("//"))
                else:
                    self.assertTrue(url.startswith(("/facts/", "/directory/#", "/field-notes/")))
        self.assertIn("/facts/lakes/#lakes-williams-step", [r[1] for r in groups["facts"]])
        self.assertIn("/directory/#halifax-municipal-archives", [r[1] for r in groups["sites"]])
