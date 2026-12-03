"""Rebuild the twelve-note scores from one verified Sun Ledger release."""
import argparse
from hashlib import sha256
import json
from math import isfinite
from pathlib import Path
from statistics import mean
import subprocess
from urllib.request import urlopen

REV = "d01329ab9cb248e66c0c6b4d8c81a2b974a6e083"
FILE = "web/data/solar.json"
DIGEST = "745999794b34eb01a0c3ee10729db9be29a6d0a833263df3c521f33e778c2962"
INPUT = f"https://raw.githubusercontent.com/jsdyer/sunledger/{REV}/{FILE}"
OUTPUT = Path(__file__).resolve().parents[1] / "experiences/sunlight.json"


def extract(raw):
    data = json.loads(raw)
    if data["unit"] != "kWh/m²/day" or data["columns"][0] != "month":
        raise ValueError("Review Sun Ledger units and columns")
    months = {r[0]: r for r in data["rows"]}
    if len(months) != len(data["rows"]):
        raise ValueError("Duplicate month")
    places = []
    for name, source in data["sources"].items():
        col = data["columns"].index(source["slug"] + "_all")
        values = []
        for m in range(1, 13):
            sample = [months[f"{year}-{m:02d}"][col] for year in range(2001, 2021)]
            if not all(isfinite(v) and v >= 0 for v in sample):
                raise ValueError(f"Invalid monthly energy for {name}")
            values.append(round(mean(sample), 9))
        places.append(dict(name=name, slug=source["slug"], province=source["province"],
                           nasa=source["url"], values=values))
    return dict(retrieved=data["retrieved"], input=INPUT, places=places)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--checkout", type=Path, help="Local Sun Ledger repository")
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    if args.checkout:
        raw = subprocess.check_output(["git", "-C", args.checkout, "show", f"{REV}:{FILE}"])
    else:
        with urlopen(INPUT, timeout=60) as response:
            raw = response.read()
    if sha256(raw).hexdigest() != DIGEST:
        raise ValueError("Review the changed solar data before updating the score")
    result = extract(raw)
    text = json.dumps(result, ensure_ascii=False, indent=2) + "\n"
    if args.check:
        if OUTPUT.read_text(encoding="utf-8") != text:
            raise SystemExit("The published scores differ from the pinned data")
    else:
        OUTPUT.parent.mkdir(exist_ok=True)
        OUTPUT.write_text(text, encoding="utf-8")
    print(f"{len(result['places'])} city scores verified")
