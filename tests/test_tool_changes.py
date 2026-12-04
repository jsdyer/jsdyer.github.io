import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import refresh_tool_changes as changes


class ToolChanges(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.repo = Path(directory.name) / "demo"
        self.repo.mkdir()
        changes.git(self.repo, "init", "--initial-branch=main", "-q")
        self.tools = [dict(id="demo", source=changes.OWNER + "demo")]

    def commit(self, path, email="person@example.invalid"):
        file = self.repo / path
        file.parent.mkdir(exist_ok=True, parents=True)
        file.write_text("updated " + (file.read_text() if file.exists() else ""))
        changes.git(self.repo, "add", path)
        subprocess.run(["git", "-C", str(self.repo), "commit", "-qm", "change"], check=True,
                       env={**os.environ, "GIT_AUTHOR_NAME": "Test", "GIT_COMMITTER_NAME": "Test",
                            "GIT_AUTHOR_EMAIL": email, "GIT_COMMITTER_EMAIL": email,
                            "GIT_COMMITTER_DATE": "2026-12-03T22:15:00-07:00"})
        return changes.git(self.repo, "rev-parse", "HEAD").decode().strip()

    def test_daily_capture_and_maintenance_do_not_change_tool_date(self):
        sha = self.commit("web/app.mjs")
        for name in ("README.md", "docs/guide.html", "web/data/current.js", ".github/workflows/run.yml",
                     "scripts/add_schedule_guard.py", "scripts/check_links.py", "scripts/test_build.py", "tests/browser.py", "model.test.mjs"):
            self.commit(name)
        self.commit("web/index.html", "41898282+github-actions[bot]@users.noreply.github.com")
        saved, missing = changes.refresh(self.tools, {}, offline=self.repo.parent)
        self.assertEqual(missing, [])
        self.assertEqual(saved["demo"], dict(date="2026-12-04", path="web/app.mjs",
                                           url=changes.OWNER + "demo/commit/" + sha))
        self.assertEqual(changes.refresh(self.tools, saved, offline=self.repo.parent)[0], saved)
        latest = self.commit("scripts/guides.py")
        self.assertTrue(changes.refresh(self.tools, saved, offline=self.repo.parent)[0]["demo"]["url"].endswith(latest))

    def test_checkpoint_survives_a_busy_archive_but_yields_to_new_code(self):
        actual = self.commit("web/app.mjs")
        for _ in range(32):
            tip = self.commit("data/latest.json")
        saved, missing = changes.refresh(self.tools, {}, offline=self.repo.parent)
        self.assertEqual(missing, [])
        self.assertEqual(saved["demo"]["through"], tip)
        self.assertTrue(saved["demo"]["url"].endswith(actual))
        self.commit("README.md")
        target = self.repo.parent / "short"
        changes.git(self.repo, "clone", "--depth=2", self.repo.as_uri(), str(target))
        self.assertEqual(changes.records(target, "demo", {"demo": ""}, saved), (saved, False))
        latest = self.commit("web/style.css")
        updated, _ = changes.refresh(self.tools, saved, offline=self.repo.parent)
        self.assertTrue(updated["demo"]["url"].endswith(latest))
        self.assertNotIn("through", updated["demo"])

    def test_directory_scope_isolates_neighbours(self):
        self.commit("one/index.html")
        self.commit("one-new/app.js")
        self.commit("two/cli.go")
        found, _ = changes.records(self.repo, "demo", {"a": "one/", "b": "two/", "c": "three/"}, {})
        self.assertEqual({k: v["path"] for k, v in found.items()}, {"a": "one/index.html", "b": "two/cli.go"})

    def test_shallow_boundary_is_never_credited_for_the_whole_tree(self):
        self.commit("web/index.html")
        self.commit("README.md")
        target = self.repo.parent / "shallow"
        changes.git(self.repo, "clone", "--depth=1", self.repo.as_uri(), str(target))
        self.assertEqual(changes.records(target, "demo", {"demo": ""}, {}), ({}, True))

    def test_failure_keeps_only_evidence_for_current_source(self):
        self.commit("web/app.mjs")
        previous, _ = changes.refresh(self.tools, {}, offline=self.repo.parent)
        with patch.object(changes, "inspect", side_effect=OSError):
            self.assertEqual(changes.refresh(self.tools, previous), (previous, ["demo"]))
            self.tools[0]["source"] = changes.OWNER + "replacement"
            self.assertEqual(changes.refresh(self.tools, previous), ({}, ["demo"]))
            self.assertEqual(changes.refresh([], previous), ({}, []))

    def test_rotation_always_checks_undated_tools(self):
        self.commit("app.php")
        other = (changes.shard("demo") + 1) % 4
        previous, missing = changes.refresh(self.tools, {}, other, self.repo.parent)
        self.assertEqual(missing, [])
        with patch.object(changes, "inspect") as read:
            self.assertEqual(changes.refresh(self.tools, previous, other), (previous, []))
            read.assert_not_called()

    def test_saved_evidence_has_a_source_commit(self):
        root = Path(__file__).resolve().parents[1] / "data"
        tools = {t["id"]: t for t in json.loads((root / "tools.json").read_text())}
        for key, item in json.loads((root / "tool-changes.json").read_text()).items():
            source = tools[key]["source"].partition("/tree/main/")[0]
            self.assertTrue(item["url"].startswith(source + "/commit/"), key)
            self.assertRegex(item["url"].split("/")[-1], r"^[0-9a-f]{40}$")
            self.assertRegex(item["date"], r"^\d{4}-\d{2}-\d{2}$")
            self.assertTrue(changes.tool_file(item["path"]), key)
