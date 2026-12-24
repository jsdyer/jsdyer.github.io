"""Offline checks for the public catalogue API contract."""
from collections import Counter
import json
from pathlib import Path
import sys
import tempfile
import unittest
from urllib.parse import urljoin

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from build import RESERVED, load_catalogue, write_search_files
from catalogue_api import write_catalogue_api


class CatalogueAPI(unittest.TestCase):
    def setUp(self):
        stage = tempfile.TemporaryDirectory()
        self.addCleanup(stage.cleanup)
        self.stage = Path(stage.name)
        self.api = self.stage / "api/v1"

    def read(self, name):
        return json.loads((self.api / name).read_text(encoding="utf-8"))

    def test_public_directory_schema_and_every_detail_agree(self):
        categories, tools = load_catalogue()
        write_catalogue_api(self.stage, categories, tools)
        result = self.read("tools.json")
        self.assertEqual(result["schema"], "coolcode.catalogue.v1")
        self.assertEqual(result["count"], len(tools))
        self.assertEqual(len(result["tools"]), len(tools))
        counts = Counter(tool["category"] for tool in tools)
        self.assertEqual(result["categories"], [
            {"id": c["id"], "title": c["title"], "count": counts[c["id"]]} for c in categories])
        self.assertEqual({p.stem for p in (self.api / "tools").glob("*.json")}, {t["id"] for t in tools})
        for original, row in zip(tools, result["tools"]):
            expected = {k: original[k] for k in ("id", "title", "description", "category", "access", "source", "tags")}
            expected["url"] = urljoin("https://coolcode.ca/", original["url"])
            self.assertEqual(row, expected)
            self.assertEqual(self.read(f'tools/{original["id"]}.json'), row)
        schema = self.read("schema.json")
        self.assertEqual(schema["properties"]["schema"]["const"], result["schema"])
        for definition, example in [(schema, result), (schema["$defs"]["category"], result["categories"][0]),
                                    (schema["$defs"]["tool"], result["tools"][0])]:
            self.assertFalse(definition["additionalProperties"])
            self.assertEqual(set(definition["required"]), set(example))
            self.assertEqual(set(definition["properties"]), set(example))

    def test_new_public_tool_included_without_internal_fields_or_duplicate_install_entry(self):
        categories = [{"id": "new", "title": "Nouveau", "internal": "PRIVATE"}]
        tool = {"id": "new-tool", "title": "Marées", "url": "/new-tool/", "category": "new",
                "source": "https://github.com/jsdyer/new-tool", "tags": ["Québec"], "access": "browser",
                "description": "Compare tide levels.", "install_url": "https://github.com/jsdyer/new-tool#setup",
                "data_info": {"probes": [{"url": "PRIVATE"}]}, "notes": "PRIVATE"}
        write_catalogue_api(self.stage, categories, [tool])
        result = self.read("tools.json")
        self.assertEqual(len(result["tools"]), 1)
        self.assertEqual(result["tools"][0]["url"], "https://coolcode.ca/new-tool/")
        self.assertEqual(result["tools"][0]["tags"], ["Québec"])
        self.assertNotIn("install_url", result["tools"][0])
        for path in self.api.rglob("*.json"):
            self.assertNotIn("PRIVATE", path.read_text(encoding="utf-8"))

    def test_generated_namespace_and_safe_filenames(self):
        self.assertIn("api", RESERVED)
        categories, tools = load_catalogue()
        with self.assertRaises(ValueError):
            write_catalogue_api(self.stage, categories, [dict(tools[0], id="../outside")])
        self.api.mkdir(parents=True)
        (self.api / "tools.json").write_text("existing")
        with self.assertRaises(FileExistsError):
            write_catalogue_api(self.stage, categories, tools)
        self.assertEqual((self.api / "tools.json").read_text(), "existing")

    def test_sitemap_lists_documentation_only_when_present(self):
        categories, tools = load_catalogue()
        write_catalogue_api(self.stage, categories, tools)
        sitemap = self.stage / "sitemap-pages.xml"
        write_search_files(self.stage, tools)
        self.assertNotIn("https://coolcode.ca/api/", sitemap.read_text())
        (self.stage / "api/index.html").write_text("<title>Public API</title>")
        write_search_files(self.stage, tools)
        self.assertIn("https://coolcode.ca/api/</loc>", sitemap.read_text())
        self.assertNotIn("https://coolcode.ca/api/v1/", sitemap.read_text())
