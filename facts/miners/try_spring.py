"""Extract every Spring Clock calendar with ice, frog, bloom and leaf reports."""
import argparse
from collections import defaultdict
from hashlib import sha256
import json
from math import prod
from pathlib import Path
import subprocess
from urllib.request import urlopen

REV = "96bf6944d81366ed74dd47d873f2d0d5d9a957de"
SHA = "e30e667339361c5920b920f99ae5952629250c7cfe7f342e6eacca56ce571a01"
PATH = "web/data/seasons.json"
URL = f"https://raw.githubusercontent.com/jsdyer/springclock/{REV}/{PATH}"
KINDS = ("leaf", "ice", "bloom", "frog")


def extract(raw):
    if sha256(raw).hexdigest() != SHA:
        raise ValueError("Review the Spring Clock edition before rebuilding this exhibit")
    data = json.loads(raw)
    calendars = defaultdict(lambda: {key: [] for key in KINDS})
    for series in data["series"]:
        kind = series["kind"]
        if kind not in KINDS:
            continue
        for region, rows in series["regions"].items():
            for year, count, day, *_ in rows:
                if count < 5 or day * 2 % 1 or not 2 <= day <= 244:
                    raise ValueError("Review Spring Clock observations")
                calendars[region, year][kind].append(dict(name=series["name"], n=count, day=day))
    result = {}
    for (region, year), groups in sorted(calendars.items()):
        if not all(groups.values()):
            continue
        for options in groups.values():
            options.sort(key=lambda row: (-row["n"], row["name"]))
            if not all(r["day"] >= 61 for r in options):
                raise ValueError("Review February dates before using calendar intervals")
        result[f"{region}-{year}"] = dict(region=data["regions"][region], year=year, groups=groups,
                                          count=prod(len(v) for v in groups.values()))
    return dict(input=URL, edition=data["edition"], sources=data["sources"], calendars=result)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--checkout", type=Path, help="Local springclock repository")
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    if args.checkout:
        raw = subprocess.check_output(["git", "-C", args.checkout, "show", f"{REV}:{PATH}"])
    else:
        with urlopen(URL, timeout=60) as response:
            raw = response.read()
    text = json.dumps(extract(raw), ensure_ascii=False, indent=2) + "\n"
    target = Path(__file__).resolve().parents[1] / "experiences/spring.json"
    if args.check:
        if target.read_text(encoding="utf-8") != text:
            raise SystemExit(f"Regenerate {target}")
    else:
        target.write_text(text, encoding="utf-8")
    print("Spring calendars verified")
