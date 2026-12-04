"""Record dated evidence of tool source edits, independently of data captures."""
from __future__ import annotations

import argparse
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from hashlib import sha256
import json
import os
from pathlib import Path, PurePosixPath
import re
import subprocess
import tempfile
import time

ROOT = Path(__file__).resolve().parents[1]
OWNER = "https://github.com/jsdyer/"
HOME = "jsdyer.github.io"
SOURCE = re.compile(re.escape(OWNER) + r"([A-Za-z0-9][A-Za-z0-9_.-]*)(?:/tree/main/([a-z0-9/-]+))?/?$")
CODE = {".html", ".css", ".js", ".mjs", ".cjs", ".ts", ".tsx", ".jsx", ".py", ".php", ".go", ".rs", ".vue", ".svelte", ".sh",
        ".c", ".cpp", ".h", ".hpp", ".rc", ".rcinc", ".cs", ".ps1"}
SKIP = set("archive archives assets-generated checks data datasets dist docs examples fixtures generated history node_modules records snapshots test tests vendor".split())


def tool_file(name):
    path = PurePosixPath(name.lower())
    if any(part.startswith(".") or part in SKIP for part in path.parts):
        return False
    if "schedule_guard" in path.name or "schedule-guard" in path.name:
        return False
    if path.suffix not in CODE or path.name.startswith(("test_", "test-", "check_", "audit_")):
        return False
    if re.search(r"(?:[._-](?:test|spec|tests|smoke|min|generated|data))\.", path.name):
        return False
    return not re.search(r"[\x00-\x1f]", name)


def git(folder, *args):
    return subprocess.run(
        ["git", "-C", str(folder), *args], capture_output=True, check=True, timeout=90,
        env={**os.environ, "GIT_TERMINAL_PROMPT": "0", "GIT_NO_LAZY_FETCH": "1"},
    ).stdout


def records(folder, repo, entries, previous):
    """Follow main in first-parent order. Never treat a shallow boundary as a root."""
    shallow = Path(git(folder, "rev-parse", "--git-path", "shallow").decode().strip())
    shallow = folder / shallow
    boundary = set(shallow.read_text().split()) if shallow.exists() else set()
    result = {}
    pending = dict(entries)
    # Read commit and tree metadata only. No source blobs, checkouts or executed project code.
    log = git(folder, "log", "--first-parent", "--format=%H %ct %P%x00%ae%x00%ce", "HEAD")
    tip = log.split(maxsplit=1)[0].decode()
    for distance, line in enumerate(log.decode(errors="replace").splitlines()):
        header, author, committer = line.split("\0")
        sha, stamp, *parents = header.split()
        # On busy tools periodically remember the tip verified through this commit.
        # Future runs need only inspect changes after that known point.
        checkpoint = dict(through=tip) if distance >= 32 else {}
        url = OWNER + repo + "/commit/" + sha
        for key in list(pending):
            old = previous.get(key, {})
            if old.get("url") == url or old.get("through") == sha:
                result[key] = {**old, **checkpoint}
                del pending[key]
        if not pending or sha in boundary:
            break
        if any("[bot]" in email.lower() or email.lower().startswith(("github-actions@", "dependabot@"))
               for email in (author, committer)):
            continue
        # Comparing the first parent explicitly also catches changes introduced by merges.
        revs = [parents[0], sha] if parents else ["--root", sha]
        files = git(folder, "diff-tree", "--no-commit-id", "--no-renames", "--name-only",
                    "-r", "-z", *revs).decode(errors="replace").split("\0")
        for key, prefix in list(pending.items()):
            path = next((f for f in files if f.startswith(prefix) and tool_file(f[len(prefix):])), None)
            if path:
                day = datetime.fromtimestamp(int(stamp), timezone.utc).date().isoformat()
                result[key] = dict(date=day, url=url, path=path, **checkpoint)
                del pending[key]
    return result, bool(boundary and pending)


def inspect(repo, entries, previous, offline=None):
    if offline:
        return records(offline / repo, repo, entries, previous)[0]
    with tempfile.TemporaryDirectory() as tmp:
        folder = Path(tmp)
        git(folder, "init", "-q", "--bare")
        git(folder, "remote", "add", "origin", OWNER + repo + ".git")
        # Enforce partial fetching even when no local checkout exists.
        git(folder, "config", "remote.origin.promisor", "true")
        git(folder, "config", "remote.origin.partialclonefilter", "blob:none")
        for depth in ([512, 4096] if repo == HOME else [64, 512]):
            args = ("fetch", "--no-tags", "--filter=blob:none", f"--depth={depth}", "origin", "refs/heads/main")
            try:
                git(folder, *args)
            except (subprocess.TimeoutExpired, subprocess.CalledProcessError):
                time.sleep(5)
                git(folder, *args)
            git(folder, "update-ref", "HEAD", "FETCH_HEAD")
            result, more = records(folder, repo, entries, previous)
            if not more:
                break
        return result


def shard(repo):
    return sha256(repo.encode()).digest()[0] % 4


def refresh(tools, previous, part=None, offline=None):
    groups = defaultdict(dict)
    changes = {}
    for tool in tools:
        key = tool["id"]
        match = SOURCE.fullmatch(tool["source"])
        if not match:
            raise ValueError(f"Review source URL for {key}")
        repo, directory = match.groups()
        if repo == HOME and not directory:
            raise ValueError(f"Missing tool directory for {key}")
        prefix = directory.rstrip("/") + "/" if directory else ""
        old = previous.get(key)
        if old and old["url"].startswith(OWNER + repo + "/commit/") and (
                old["path"].startswith(prefix) and tool_file(old["path"][len(prefix):])):
            changes[key] = old
        if part is None or shard(repo) == part or key not in changes:
            groups[repo][key] = prefix

    baseline = changes.copy()

    def read(repo):
        try:
            return inspect(repo, groups[repo], baseline, offline)
        except (OSError, ValueError, subprocess.SubprocessError) as exc:
            print(f"Could not verify {repo} ({type(exc).__name__}).")
            return {}

    missing = []
    with ThreadPoolExecutor(max_workers=4) as pool:
        for repo, found in zip(groups, pool.map(read, groups)):
            missing.extend(set(groups[repo]) - set(found))
            changes.update(found)
    print(f"Checked {len(groups)} repositories. Dated {len(changes)} of {len(tools)} tools.")
    if missing:
        print("::warning::No new verification for " + ", ".join(sorted(missing)) + ". Kept prior evidence where available.")
    return changes, missing


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--shard", type=int, choices=range(4), help="Review one quarter plus all undated tools")
    parser.add_argument("--offline", type=Path, help="Read previously fetched main histories from DIR/repo")
    args = parser.parse_args()
    path = ROOT / "data/tool-changes.json"
    previous = json.loads(path.read_text()) if path.exists() else {}
    tools = json.loads((ROOT / "data/tools.json").read_text())
    changes, missing = refresh(tools, previous, args.shard, args.offline)
    path.write_text(json.dumps(changes, ensure_ascii=False, indent=2, sort_keys=True) + "\n")
    if missing:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
