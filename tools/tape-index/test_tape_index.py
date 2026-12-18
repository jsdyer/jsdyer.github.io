"""Exercise Tape Index through its Linux command-line interface."""

import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


SCRIPT = Path(__file__).with_name("tape_index.py")


class TapeIndexTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.collection = self.root / "collection"
        self.collection.mkdir()
        self.manifest = self.root / "catalog.json"

    def cli(self, command, collection=None, manifest=None, *options):
        return subprocess.run(
            [sys.executable, SCRIPT, command, collection or self.collection,
             manifest or self.manifest, *options], capture_output=True, text=True, timeout=10
        )

    def snapshots(self, old, new):
        recent = self.root / "next.json"
        for files, path in ((old, self.manifest), (new, recent)):
            for name, data in files.items():
                (self.collection / name).write_bytes(data)
            self.assertEqual(self.cli("create", manifest=path).returncode, 0)
            for name in files:
                (self.collection / name).unlink()
        # Both original directories can be offline for all comparison tests.
        self.collection.rmdir()
        return recent

    def test_compare_disjoint_groups_and_offline_files(self):
        recent = self.snapshots(
            {"still": b"same", "old": b"one", "edit": b"abc", "gone": b"two"},
            {"new": b"one", "still": b"same", "edit": b"xyz", "extra": b"new"},
        )
        original = [path.read_bytes() for path in (self.manifest, recent)]
        result = self.cli("compare", self.manifest, recent, "--json")
        self.assertEqual(result.returncode, 1)
        self.assertEqual(json.loads(result.stdout), {
            "unchanged": 1, "changed": ["edit"], "missing": ["gone"], "added": ["extra"],
            "possible_moves": [{"before": "old", "after": "new", "bytes": 3}],
            "ambiguous": [],
        })
        self.assertEqual(original, [path.read_bytes() for path in (self.manifest, recent)])

    def test_multiple_destination_copies_are_ambiguous_in_both_directions(self):
        recent = self.snapshots({"old": b"A"}, {"z": b"A", "a": b"A"})
        for before, after, missing, added in (
                (self.manifest, recent, ["old"], ["a", "z"]),
                (recent, self.manifest, ["a", "z"], ["old"])):
            result = self.cli("compare", before, after, "--json")
            self.assertEqual(result.returncode, 1)
            data = json.loads(result.stdout)
            self.assertEqual(data["possible_moves"], [])
            self.assertEqual(data["missing"] + data["added"], [])
            self.assertEqual(data["ambiguous"], [{
                "bytes": 1, "missing": missing, "added": added,
                "other_before": [], "other_after": [],
            }])
        output = self.cli("compare", self.manifest, recent).stdout
        self.assertIn("AMBIGUOUS", output)
        self.assertNotIn("MOVE", output)

    def test_retained_copy_blocks_inference_and_same_path_edits_stay_changed(self):
        recent = self.snapshots(
            {"hold": b"", "from": b"", "edit": b"first"},
            {"hold": b"", "to": b"", "edit": b"second", "copy": b"first"},
        )
        data = json.loads(self.cli("compare", self.manifest, recent, "--json").stdout)
        self.assertEqual(data["possible_moves"], [])
        self.assertEqual(data["changed"], ["edit"])
        self.assertEqual(data["added"], ["copy"])
        self.assertEqual(data["unchanged"], 1)
        self.assertEqual(data["ambiguous"], [{
            "bytes": 0, "missing": ["from"], "added": ["to"],
            "other_before": ["hold"], "other_after": ["hold"],
        }])

    def test_compare_requires_equal_sizes_and_digests_and_quotes_paths(self):
        recent = self.snapshots({"one\nline": b"A"}, {"two\x1b": b"A"})
        result = self.cli("compare", self.manifest, recent)
        self.assertEqual(result.stdout.splitlines(), [
            r'POSSIBLE MOVE "one\nline" -> "two\u001b" (1 byte)', "0 unchanged file(s)."
        ])
        data = json.loads(recent.read_text())
        data["files"]["two\x1b"]["bytes"] = 2
        recent.write_text(json.dumps(data))
        result = self.cli("compare", self.manifest, recent)
        self.assertEqual(result.stdout.splitlines(), [
            r'MISSING "one\nline"', r'ADDED "two\u001b"', "0 unchanged file(s)."
        ])

    def test_identical_snapshots_and_invalid_inputs(self):
        recent = self.snapshots({}, {})
        self.assertEqual(self.cli("compare", self.manifest, recent).returncode, 0)
        self.assertEqual(self.cli("compare", self.manifest, recent, "--json").returncode, 0)
        bad = self.root / "bad.json"
        bad.write_text('{"format":"tape-index-v1","files":{},"files":{}}')
        pipe = self.root / "fifo"
        os.mkfifo(pipe)
        link = self.root / "link"
        link.symlink_to(self.manifest)
        for invalid in (self.root / "absent", bad, pipe, link, self.root):
            for left, right in ((self.manifest, invalid), (invalid, recent)):
                result = self.cli("compare", left, right, "--json")
                self.assertEqual(result.returncode, 2)
                self.assertEqual(result.stdout, "")
                self.assertTrue(result.stderr.startswith("tape-index: "))

    def test_copies_and_changes(self):
        photo = self.collection / "prints" / "one.tif"
        photo.parent.mkdir()
        photo.write_bytes(b"abc")
        lost = self.collection / "lost.txt"
        lost.write_text("missing")
        self.assertEqual(self.cli("create").returncode, 0)
        entry = json.loads(self.manifest.read_text())["files"]["prints/one.tif"]
        self.assertEqual(entry, {"bytes": 3, "sha256":
                         "ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad"})
        timestamp = photo.stat()
        photo.write_bytes(b"abd")
        os.utime(photo, ns=(timestamp.st_atime_ns, timestamp.st_mtime_ns))
        lost.unlink()
        (self.collection / "new.txt").touch()
        result = self.cli("verify")
        self.assertEqual(result.returncode, 1)
        self.assertEqual(result.stdout.splitlines(), [
            'MISSING "lost.txt"', 'ADDED "new.txt"', 'CHANGED "prints/one.tif"', "3 difference(s)."
        ])

    def test_ignores_links_and_verifies_relocated_collection(self):
        (self.collection / "sample.wav").write_bytes(b"sound")
        (self.collection / "elsewhere").symlink_to(self.root, target_is_directory=True)
        (self.collection / "link").symlink_to("/missing")
        os.mkfifo(self.collection / "pipe")
        self.assertEqual(self.cli("create").returncode, 0)
        relocated = self.root / "relocated"
        self.collection.rename(relocated)
        result = self.cli("verify", collection=relocated)
        self.assertEqual(result.returncode, 0)
        self.assertEqual(result.stdout.strip(), "Verified 1 file(s).")

    def test_refuses_output_inside_archive_and_existing_baselines(self):
        alias = self.root / "alias"
        alias.symlink_to(self.collection, target_is_directory=True)
        self.assertEqual(self.cli("create", manifest=alias / "bad.json").returncode, 2)
        self.assertFalse((self.collection / "bad.json").exists())
        self.manifest.symlink_to(self.collection / "bad.json")
        self.assertEqual(self.cli("create").returncode, 2)
        self.assertTrue(self.manifest.is_symlink())
        self.manifest.unlink()
        self.assertEqual(self.cli("create").returncode, 0)
        previous = self.manifest.read_bytes()
        (self.collection / "added").touch()
        self.assertEqual(self.cli("create").returncode, 2)
        self.assertEqual(self.manifest.read_bytes(), previous)

    def test_corrupt_manifest_or_missing_collection(self):
        self.manifest.write_text('{"format": "tape-index-v1", "files": {}, "files": {}}')
        result = self.cli("verify")
        self.assertEqual(result.returncode, 2)
        self.assertIn("duplicate manifest key", result.stderr)
        self.collection.rmdir()
        self.assertEqual(self.cli("verify").returncode, 2)


if __name__ == "__main__":
    unittest.main()
