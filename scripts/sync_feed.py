"""Refresh the experiment cards from the same release as the public demos."""

import json
import re
from pathlib import Path
from urllib.parse import urlsplit
from urllib.request import Request, urlopen
from xml.etree import ElementTree

ROOT = Path(__file__).resolve().parents[1]
ARCADE = "https://coolcode.ca/sciencearcade/"


def fetch(url):
    request = Request(url, headers={"User-Agent": "CoolCode catalogue refresh"})
    with urlopen(request, timeout=30) as response:
        if response.geturl() != url:
            raise ValueError("Unexpected Science Arcade redirect")
        body = response.read(1_000_001)
        if len(body) > 1_000_000:
            raise ValueError("Unexpected Science Arcade export size")
        return body


def text(value):
    return isinstance(value, str) and bool(value.strip())


def external(url):
    if not text(url) or any(c.isspace() for c in url) or "\\" in url:
        return False
    target = urlsplit(url)
    return (
        target.scheme == "https"
        and bool(target.hostname)
        and target.username is None
        and target.hostname != "coolcode.ca"
    )


def validate(rows):
    if not isinstance(rows, list) or not rows:
        raise ValueError("Expected published experiments")
    keys = set()
    for r in rows:
        if not isinstance(r, dict) or set(r) != {
            "slug",
            "title",
            "label",
            "intro",
            "references",
        }:
            raise ValueError("Unexpected experiment fields")
        key = r["slug"]
        if not all(text(r[k]) for k in ("slug", "title", "label", "intro")):
            raise ValueError("Missing experiment text")
        if not re.fullmatch("[a-z0-9-]+", key) or key in keys:
            raise ValueError("Invalid or repeated experiment slug")
        refs = r["references"]
        if (
            not isinstance(refs, list)
            or not refs
            or not all(
                isinstance(pair, list)
                and len(pair) == 2
                and text(pair[0])
                and external(pair[1])
                for pair in refs
            )
        ):
            raise ValueError("Missing or invalid reference for " + key)
        keys.add(key)
    return keys


def sync(path, get=fetch):
    export = json.loads(get(ARCADE + "feed.json"))
    if export.get("schema") != "coolcode.science.v1":
        raise ValueError("Unknown experiment format")
    rows = export["items"]
    keys = validate(rows)
    previous = json.loads(path.read_text(encoding="utf-8"))
    if {r["slug"] for r in previous} - keys:
        raise ValueError("Review missing experiments and existing shared links")
    sitemap = ElementTree.fromstring(get(ARCADE + "sitemap.xml"))
    urls = {
        node.text
        for node in sitemap.findall(
            ".//{http://www.sitemaps.org/schemas/sitemap/0.9}loc"
        )
    }
    if any(ARCADE + key + "/" not in urls for key in keys):
        raise ValueError("Published experiments and sitemap disagree")
    payload = json.dumps(rows, ensure_ascii=False, indent=2) + "\n"
    tmp = path.with_suffix(".tmp")
    tmp.write_text(payload, encoding="utf-8")
    tmp.replace(path)
    print(f"Checked {len(rows)} published experiments and their reference fields.")


if __name__ == "__main__":
    sync(ROOT / "data/feed-experiments.json")
