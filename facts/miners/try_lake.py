"""Extract only depths sampled on both Chocolate Lake visits, from the reviewed edition."""
import argparse
from hashlib import sha256
import json
from math import isfinite
from pathlib import Path
import subprocess
from urllib.request import urlopen

from lakes import REV, SHA, SOURCE

PATH = "web/data/profiles.json"
URL = f"https://raw.githubusercontent.com/jsdyer/lakeprofiles/{REV}/{PATH}"
DATES = ("2022-08-18", "2024-08-16")
STATION = "CHO_SD"


def extract(raw):
    if sha256(raw).hexdigest() != SHA:
        raise ValueError("Check the Lake Profiles edition before rebuilding this story")
    data = json.loads(raw)
    station, = [s for s in data["stations"] if s["code"] == STATION]
    visits = []
    for day in DATES:
        profile = {}
        for date, depth, oxygen, temp, _ in station["values"]:
            if date != day:
                continue
            if depth in profile or not all(isfinite(n) for n in (depth, oxygen, temp)):
                raise ValueError(f"Review readings for {date} at {depth} m")
            profile[depth] = (temp, oxygen)
        visits.append(profile)
    first, second = visits
    pairs = [dict(depth=d, temperature=[first[d][0], second[d][0]], oxygen=[first[d][1], second[d][1]])
             for d in sorted(first.keys() & second.keys())]
    if not {0, 5, 7, 10} <= {r["depth"] for r in pairs}:
        raise ValueError("Review the story stops")
    return dict(input=URL, source=SOURCE, retrieved=data["retrieved"],
                station=STATION, dates=DATES, pairs=pairs)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--checkout", type=Path, help="Local lakeprofiles repository")
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    if args.checkout:
        raw = subprocess.check_output(["git", "-C", args.checkout, "show", f"{REV}:{PATH}"])
    else:
        with urlopen(URL, timeout=60) as response:
            raw = response.read()
    text = json.dumps(extract(raw), indent=2) + "\n"
    target = Path(__file__).resolve().parents[1] / "experiences/lake.json"
    if args.check:
        if target.read_text(encoding="utf-8") != text:
            raise SystemExit(f"Regenerate {target}")
    else:
        target.write_text(text, encoding="utf-8")
    print("Chocolate Lake paired depths verified")
