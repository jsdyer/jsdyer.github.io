import json
from pathlib import Path
import shutil
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from tool_layout import write_layout


class SharedLayout(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        for folder in ("templates", "data", "assets", "facts", "directory", "v2"):
            (self.root / folder).mkdir()
        shutil.copy(ROOT / "assets/fact-deck.mjs", self.root / "assets")
        shutil.copy(ROOT / "templates/tool-layout.js", self.root / "templates")
        (self.root / "assets/tool-metrics.js").write_text("// original counter")
        (self.root / "facts/discovery.json").write_text("[]")
        self.settings = json.loads((ROOT / "data/tool-layout.json").read_text())
        self.settings["excludeTools"] = []
        for folder in ("directory", "v2", "facts"):
            (self.root / folder / "index.html").write_text("<head></head><main></main>")

    def build(self):
        (self.root / "data/tool-layout.json").write_text(json.dumps(self.settings))
        write_layout(self.root, self.root, [{"access": "browser", "id": "sample"},
                                            {"access": "install", "id": "install-only"}])

    def test_one_edit_reaches_both_includes_without_adding_measurement(self):
        self.settings["announcement"] = {"label": "New records", "href": "/directory/"}
        self.settings["footer"].append({"label": "More data", "href": "/datasets/"})
        self.build()
        ui = (self.root / "assets/tool-layout.js").read_text()
        self.assertIn("New records", ui)
        self.assertIn("More data", ui)
        self.assertIn('"tools":["sample"]', ui)
        self.assertEqual((self.root / "assets/tool-metrics.js").read_text(), ui + "\n// original counter")
        self.assertNotIn("original counter", ui)
        self.assertIn("/assets/tool-layout.js", (self.root / "directory/index.html").read_text())
        for folder in ("v2", "facts"):
            self.assertNotIn("tool-layout", (self.root / folder / "index.html").read_text())

    def test_refuse_external_announcement(self):
        self.settings["announcement"] = {"label": "Example", "href": "//example.com"}
        with self.assertRaisesRegex(ValueError, "CoolCode path"):
            self.build()
