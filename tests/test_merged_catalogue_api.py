"""Compatibility for an old public record after its move to a project subpage."""
import json
from pathlib import Path
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from catalogue_api import merged_catalogue_records, write_catalogue_api
from measurement import unlisted_tools


class MergedAPI(unittest.TestCase):
    def test_individual_links_keep_their_ids_without_becoming_extra_listings(self):
        tools = json.loads((ROOT / "data/tools.json").read_text())
        categories = json.loads((ROOT / "data/categories.json").read_text())
        merged = unlisted_tools(ROOT, tools)
        public = {row["id"]: row for row in tools}
        with tempfile.TemporaryDirectory() as tmp:
            stage = Path(tmp)
            write_catalogue_api(stage, categories, tools, merged)
            folder = stage / "api/v1"
            index = json.loads((folder / "tools.json").read_text())
            self.assertEqual([x["id"] for x in index["tools"]], list(public))
            self.assertEqual(index["count"], len(tools))
            self.assertEqual(sum(x["count"] for x in index["categories"]), len(tools))
            moved = {entry["id"]: entry["parent"] for entry in merged if "parent" in entry}
            self.assertLessEqual({"noticegarage", "domainsales", "colocheck", "plancost", "oldnews-oddities",
                                  "applianceplate", "mealreceipt", "consolechronicle", "atippopularity",
                                  "opendatagraveyard", "stampshelf", "doctorcompass", "unreleased",
                                  "labnextdoor", "lastpayphone", "seabusclock", "clamcounter",
                                  "torontofireplates", "chirproom", "printproof",
                                  "starlisten", "pinballyears", "firstonline",
                                  "cordcutbench", "browserwars",
                                  "pluginera", "tapechange", "ferrywindow",
                                  "mailhistory", "directorydays", "tldtimeline",
                                  "libraryperks", "stillplayable",
                                  "plaskettplates", "sparecycles", "streaminghistory",
                                  "usenetatlas", "skinparade", "businesssurvival",
                                  "heatbench", "radioid", "illusionlab", "yesterdaysgroceries"}, set(moved))
            for key, host in moved.items():
                row = json.loads((folder / "tools" / (key + ".json")).read_text())
                self.assertNotIn(key, public)
                self.assertEqual(row["id"], key)
                self.assertEqual(row["url"], f"https://coolcode.ca/{host}/{key}/")
                self.assertEqual(row["source"], f"https://github.com/jsdyer/{'jsdyer.github.io' if host == 'directory' else host}/tree/main/merged/{key}")
                self.assertEqual(set(row), set(index["tools"][0]))
                self.assertIn(row["category"], {x["id"] for x in categories})

    def test_private_entries_unsafe_paths_and_missing_destinations(self):
        host = dict(id="host", title="Host", access="browser", category="places", tags=[],
                    description="Description", url="/host/", source="https://github.com/jsdyer/host",
                    use_cases=[{"path": "old/", "title": "Listed feature"}])
        entry = dict(id="old", title="PRIVATE", source="PRIVATE", notes="PRIVATE")
        self.assertEqual(merged_catalogue_records([host], [entry]), {})
        moved = dict(entry, parent="host")
        self.assertNotIn("PRIVATE", str(merged_catalogue_records([host], [moved])))
        for bad in (dict(moved, id="../path"), dict(moved, id="host"), dict(moved, id="unknown"),
                    dict(moved, parent="missing"), moved):
            with self.assertRaises(ValueError):
                merged_catalogue_records([host], [moved, bad])
