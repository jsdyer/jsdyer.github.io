#!/usr/bin/env python3
"""Import the README-only catalogue note from each tool's published guide."""
import argparse
from concurrent.futures import ThreadPoolExecutor
from email.utils import parsedate_to_datetime
from functools import partial
from http.client import HTTPException
import json
from pathlib import Path
import re
import sys
from tempfile import TemporaryDirectory
from threading import Lock
import time
from urllib.error import HTTPError
from urllib.parse import urlsplit
from urllib.request import Request, urlopen

from build import ROOT
from sync_manifests import import_manifests, manifest_source

BEGIN = "<!-- coolcode:guide -->"
END = "<!-- /coolcode:guide -->"


class GitHubReads:
    """Share a two-minute pause budget across the guide and manifest pools."""
    def __init__(self):
        self.lock = Lock()
        self.resume = 0
        self.remaining = 120
        self.next_start = 0
        self.retries = 0

    def read(self, fetch, *args):
        for attempt in range(3):
            while True:
                with self.lock:
                    if self.resume is None:
                        raise OSError("Deferred after repeated GitHub errors or a long Retry-After")
                    now = time.monotonic()
                    wait = max(self.resume, self.next_start) - now
                    if wait <= 0:
                        # Space starts even when a shared pause releases the pool.
                        self.next_start = now + 0.125
                        self.retries += int(attempt > 0)
                        break
                time.sleep(wait)
            try:
                return fetch(*args)
            except HTTPError as exc:
                exc.close()
                if exc.code not in (502, 503, 504):
                    raise
                after = (exc.headers or {}).get("Retry-After", "0").strip()
                try:
                    delay = min(121, int(after)) if after.isdecimal() else parsedate_to_datetime(after).timestamp() - time.time()
                except (ValueError, TypeError, OverflowError):
                    delay = float("inf")
                with self.lock:
                    if self.resume is None:
                        raise
                    now = time.monotonic()
                    # Concurrent errors extend the same pause instead of adding
                    # a separate sleep for each of hundreds of pending files.
                    target = now + max(20 if attempt else 5, delay)
                    extra = max(0, target - max(self.resume, now))
                    if extra > self.remaining:
                        self.resume = None
                        raise
                    self.remaining -= extra
                    self.resume = max(self.resume, target)
                if attempt == 2:
                    raise


def plain_sentences(source):
    """Find plain sentences in the original guides that predate excerpt markers."""
    body = re.sub(r"(?ms)^(?:```|~~~).*?^(?:```|~~~)[^\n]*", "", source)
    paragraphs = re.split(r"\n\s*\n|\n(?=\s*[-*] )", body)
    for paragraph in paragraphs:
        paragraph = paragraph.strip()
        if paragraph.startswith(("#", "|", "!", "<")):
            continue
        paragraph = re.sub(r"^\s*(?:[-*]|[0-9]+\.)\s+", "", paragraph)
        paragraph = re.sub(r"\[([^]\n]+)\]\(<?[^\s)]+>?\)", r"\1", paragraph)
        paragraph = " ".join(paragraph.replace("**", "").replace("`", "").split())
        for sentence in re.split(r"(?<=[.!?])\s+(?=[A-Z0-9“‘])", paragraph):
            if sentence:
                yield sentence


def read_note(source, lead=None):
    if BEGIN in source or END in source:
        if source.count(BEGIN) != 1 or source.count(END) != 1:
            raise ValueError("Expected one complete guide excerpt")
        before, _, after = source.partition(BEGIN)
        excerpt, closing, _ = after.partition(END)
        if not closing or END in before or not excerpt.strip():
            raise ValueError("Empty or reversed guide excerpt")
        note = " ".join(excerpt.split())
        if re.search(r"<[^>]+>|\]\(|```", note):
            raise ValueError("Use plain text in the guide excerpt")
        return note
    if not lead:
        raise ValueError("Add a coolcode:guide excerpt to the tool README")
    matches = [sentence for sentence in plain_sentences(source) if sentence.startswith(lead)]
    if len(matches) != 1:
        raise ValueError(f"Guide excerpt matched {len(matches)} sentences; mark the intended note in the README")
    return matches[0]


def guide_source(tool, root=ROOT, *, github=None):
    url = urlsplit(tool["source"])
    parts = url.path.strip("/").split("/")
    if (url.scheme != "https" or url.netloc != "github.com" or url.query or url.fragment
            or len(parts) < 2 or not all(re.fullmatch(r"[\w.-]+", part) and part not in (".", "..") for part in parts)):
        raise ValueError("Expected a GitHub tool repository or directory")
    owner, repo, *tail = parts
    ref, folder = "HEAD", []
    if tail:
        if len(tail) < 3 or tail[0] != "tree":
            raise ValueError("Expected a GitHub tree path for the guide")
        ref, folder = tail[1], tail[2:]
    if (owner, repo) == ("jsdyer", "jsdyer.github.io") and ref in ("HEAD", "main"):
        return (root.joinpath(*folder) / "README.md").read_text(encoding="utf-8")
    target = "/".join([owner, repo, ref, *folder, "README.md"])
    req = Request("https://raw.githubusercontent.com/" + target, headers={"User-Agent": "CoolCode tool guides"})
    def download():
        with urlopen(req, timeout=20) as response:
            return response.read(1_000_001)

    payload = (github or GitHubReads()).read(download)
    if len(payload) > 1_000_000:
        raise ValueError("Guide exceeds 1 MB")
    return payload.decode("utf-8")


def import_notes(tools, read=None, *, github=None):
    if read is None:
        read = partial(guide_source, github=github or GitHubReads())

    def import_one(tool):
        try:
            guide = tool.get("readme", {})
            note = read_note(read(tool), guide.get("lead"))
            return tool, note, None
        except (HTTPException, OSError, ValueError) as exc:
            return tool, None, str(exc)
    errors = []
    with ThreadPoolExecutor(max_workers=6) as pool:
        for tool, note, error in pool.map(import_one, tools):
            if error:
                errors.append(f"{tool['id']}: {error}")
            else:
                tool.setdefault("readme", {})["note"] = note
    return errors


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--tool", action="append", help="Import only this catalogue ID (repeatable)")
    parser.add_argument("--check", action="store_true", help="Verify the saved copy without changing it")
    parser.add_argument("--local", action="store_true", help="Check only guides in this checkout")
    parser.add_argument("--batch-github", action="store_true", help="Use gh to batch public project reads")
    parser.add_argument("--with-manifests", action="store_true",
                        help="Also import listing copy from opted-in standalone project manifests")
    args = parser.parse_args()
    path = ROOT / "data/tools.json"
    original = path.read_bytes()
    tools = json.loads(original)
    wanted = set(args.tool or ())
    if wanted - {tool["id"] for tool in tools}:
        parser.error("Unknown tool ID")
    selected = [tool for tool in tools if (not wanted or tool["id"] in wanted) and
                (not args.local or tool["source"].startswith("https://github.com/jsdyer/jsdyer.github.io/tree/main/"))]
    github = GitHubReads()
    guide = partial(guide_source, github=github)
    manifest = partial(github.read, manifest_source)
    if args.batch_github and not args.local:
        from guide_batches import prefetch
        reader = prefetch(selected, args.with_manifests)
        guide, manifest = reader("guide", guide), reader("manifest", manifest)
    errors = import_notes(selected, guide)
    if args.with_manifests:
        errors.extend(import_manifests(selected, manifest))
    if github.retries:
        print(f"Retried {github.retries} GitHub reads after temporary gateway errors.")
    revised = (json.dumps(tools, ensure_ascii=False, indent=2) + "\n").encode()
    if revised != original:
        if args.check:
            errors.append("Saved guide or listing copy differs; rerun the import and scripts/sync_readme.py")
        else:
            with TemporaryDirectory(dir=path.parent) as tmp:
                output = Path(tmp) / path.name
                output.write_bytes(revised)
                output.chmod(path.stat().st_mode & 0o777)
                if original != path.read_bytes():
                    parser.error("Catalogue changed during import; retry with the current file")
                output.replace(path)
    for error in errors:
        print(error, file=sys.stderr)
    print(f"Checked {len(selected)} tool guides; {len(errors)} issues require attention.")
    return bool(errors)


if __name__ == "__main__":
    sys.exit(main())
