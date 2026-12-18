#!/usr/bin/env python3
"""Create, verify or compare offline checksum catalogs of files."""

import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import stat
import sys
import tempfile


FORMAT = "tape-index-v1"
CHUNK_SIZE = 1024 * 1024


def raise_walk_error(error):
    raise error


def scan(collection):
    """Walk by directory descriptor and hash regular files without following links."""
    entries = {}
    for directory, _, names, directory_fd in os.fwalk(collection, onerror=raise_walk_error):
        for name in names:
            info = os.stat(name, dir_fd=directory_fd, follow_symlinks=False)
            if not stat.S_ISREG(info.st_mode):
                continue
            relative = str((Path(directory) / name).relative_to(collection))
            flags = os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK
            with os.fdopen(os.open(name, flags, dir_fd=directory_fd), "rb") as source:
                before = os.fstat(source.fileno())
                if not stat.S_ISREG(before.st_mode) or not os.path.samestat(info, before):
                    raise ValueError("file replaced during scan: " + repr(relative))
                digest = hashlib.sha256()
                while True:
                    chunk = source.read(CHUNK_SIZE)
                    if not chunk:
                        break
                    digest.update(chunk)
                after = os.fstat(source.fileno())
                if (before.st_size, before.st_ctime_ns) != (after.st_size, after.st_ctime_ns):
                    raise ValueError("file changed during scan: " + repr(relative))
            entries[relative] = {"bytes": after.st_size, "sha256": digest.hexdigest()}
    return entries


def save_manifest(path, entries):
    """Publish a fully written catalog without replacing an existing baseline."""
    with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=path.parent) as temp:
        json.dump({"format": FORMAT, "files": entries}, temp, indent=2, sort_keys=True)
        temp.write("\n")
        temp.flush()
        os.fsync(temp.fileno())
        os.link(temp.name, path)


def unique_fields(pairs):
    fields = {}
    for name, value in pairs:
        if name in fields:
            raise ValueError("duplicate manifest key: " + repr(name))
        fields[name] = value
    return fields


def open_manifest(name, flags):
    # Check the opened descriptor. A swapped link or FIFO must not redirect or
    # block a read when the original collection is offline.
    fd = os.open(name, flags | os.O_NOFOLLOW | os.O_NONBLOCK)
    if not stat.S_ISREG(os.fstat(fd).st_mode):
        os.close(fd)
        raise ValueError("manifest must be a regular file")
    return fd


def read_manifest(path):
    with open(path, encoding="utf-8", opener=open_manifest) as source:
        data = json.load(source, object_pairs_hook=unique_fields)
    if not isinstance(data, dict) or data.get("format") != FORMAT or not isinstance(data.get("files"), dict):
        raise ValueError("expected a Tape Index v1 manifest")
    for name, entry in data["files"].items():
        if "\0" in name or any(part in ("", ".", "..") for part in name.split("/")):
            raise ValueError("invalid manifest path: " + repr(name))
        if (not isinstance(entry, dict) or type(entry.get("bytes")) is not int
                or entry["bytes"] < 0 or not isinstance(entry.get("sha256"), str)
                or not re.fullmatch("[0-9a-f]{64}", entry["sha256"])):
            raise ValueError("invalid manifest entry: " + repr(name))
    return data["files"]


def fingerprint(entry):
    return entry["bytes"], entry["sha256"]


def compare(before, after):
    """Classify path changes using only the two manifest inventories."""
    common = before.keys() & after.keys()
    changed = sorted(name for name in common if fingerprint(before[name]) != fingerprint(after[name]))
    missing = before.keys() - after.keys()
    added = after.keys() - before.keys()
    candidates = ({fingerprint(before[name]) for name in missing}
                  & {fingerprint(after[name]) for name in added})

    # Count *all* occurrences, even at unchanged paths. A retained copy makes
    # the apparent one-to-one match between removed and added paths uncertain.
    def occurrences(files):
        groups = {key: [] for key in candidates}
        for name, entry in files.items():
            key = fingerprint(entry)
            if key in groups:
                groups[key].append(name)
        return groups

    old = occurrences(before)
    new = occurrences(after)
    moves, ambiguous = [], []
    for key in sorted(candidates):
        if len(old[key]) == len(new[key]) == 1:
            moves.append({"before": old[key][0], "after": new[key][0], "bytes": key[0]})
        else:
            ambiguous.append({
                "missing": sorted(name for name in old[key] if name in missing),
                "added": sorted(name for name in new[key] if name in added),
                "other_before": sorted(name for name in old[key] if name in common),
                "other_after": sorted(name for name in new[key] if name in common),
                "bytes": key[0],
            })
        missing.difference_update(old[key])
        added.difference_update(new[key])
    return {"unchanged": len(common) - len(changed), "changed": changed,
            "missing": sorted(missing), "added": sorted(added),
            "possible_moves": moves, "ambiguous": ambiguous}


def show_comparison(result, as_json):
    def size(item):
        return "(1 byte)" if item["bytes"] == 1 else f"({item['bytes']} bytes)"

    if as_json:
        print(json.dumps(result, indent=2, sort_keys=True))
    else:
        for state in ("missing", "added", "changed"):
            for name in result[state]:
                print(state.upper(), json.dumps(name))
        for move in result["possible_moves"]:
            print("POSSIBLE MOVE", json.dumps(move["before"]), "->", json.dumps(move["after"]),
                  size(move))
        for group in result["ambiguous"]:
            print("AMBIGUOUS", size(group))
            for key in ("missing", "added", "other_before", "other_after"):
                if group[key]:
                    print("  " + key.replace("_", " "), json.dumps(group[key]))
        print(f"{result['unchanged']} unchanged file(s).")
    return int(any(result[key] for key in result if key != "unchanged"))


def verify(expected, actual):
    differences = 0
    for name in sorted(expected.keys() | actual.keys()):
        if name not in actual:
            state = "MISSING"
        elif name not in expected:
            state = "ADDED"
        elif actual[name] != expected[name]:
            state = "CHANGED"
        else:
            continue
        print(state, json.dumps(name))
        differences += 1
    if differences:
        print(f"{differences} difference(s).")
        return 1
    print(f"Verified {len(expected)} file(s).")
    return 0


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    for name, help_text in (("create", "save a new manifest"), ("verify", "verify a collection")):
        action = commands.add_parser(name, help=help_text)
        action.add_argument("collection", type=Path, help="directory to catalog")
        action.add_argument("manifest", type=Path, help="manifest outside the collection")
    comparison = commands.add_parser("compare", help="compare two manifests without scanning files")
    comparison.add_argument("before", type=Path, help="older manifest")
    comparison.add_argument("after", type=Path, help="newer manifest")
    comparison.add_argument("--json", action="store_true", help="write the comparison as JSON")
    args = parser.parse_args()
    try:
        if args.command == "compare":
            result = compare(read_manifest(args.before), read_manifest(args.after))
            return show_comparison(result, args.json)
        collection = args.collection.resolve(strict=True)
        if not collection.is_dir():
            raise ValueError("collection must be a directory")
        # Resolve the parent separately so an existing symlink cannot direct a write.
        manifest = args.manifest.parent.resolve(strict=True) / args.manifest.name
        if manifest == collection or collection in manifest.parents or manifest.is_symlink():
            raise ValueError("use a manifest outside the collection, with a non-symlink filename")
        if args.command == "verify":
            expected = read_manifest(manifest)
            return verify(expected, scan(collection))
        if manifest.exists():
            raise ValueError("manifest already exists; choose a new filename")
        entries = scan(collection)
        save_manifest(manifest, entries)
        total = sum(entry["bytes"] for entry in entries.values())
        print(f"Cataloged {len(entries)} file(s), {total} bytes.")
        return 0
    except (OSError, ValueError, RuntimeError) as exc:
        print(f"tape-index: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
