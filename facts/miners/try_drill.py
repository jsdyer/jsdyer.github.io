"""Validate selected pairs of complete 100-foot logs from a pinned Well Layers edition."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
from urllib.request import urlopen

REV = "cc4bee86d2d1f6e2a4641366965ae9aa251e75e7"
URL = f"https://raw.githubusercontent.com/jsdyer/welllayers/{REV}/web/data/"
HASHES = {"logs": "e9691634f52d8d8bcc8ef3539084f8e113874551a2154eda80bcb458b7266929",
          "status": "b4a7d8b528fe705a791c60cb77a8a4d43728c3809bcefc84928fb86105c2d3fa"}
# Each card asks for two exact log entries at the same whole foot.
PAIRS = [
    ("123889", "170608", "TILL", "red granite"),
    ("58644", "080779", "BLUE CLAY", "red granite"),
    ("58639", "041339", "GRAVEL SAND", "brown granite"),
    ("123889", "080779", "FINE GREY SILTY SAND", "gray slate"),
    ("58644", "041339", "SAND AND GRAVEL", "brown clay"),
    ("123889", "170608", "FIRM BLUE CLAY", "red granite"),
]
LIMIT = 100


def matches(left, right, a, b):
    """Half-open intervals, preserving different top and bottom depths in the two logs."""
    return [n for n in range(LIMIT)
            if any(top <= n < bottom and name == a for top, bottom, name in left)
            and any(top <= n < bottom and name == b for top, bottom, name in right)]


def extract(rows, date):
    wells, cards = {}, []
    for left, right, a, b in PAIRS:
        for tag, province in ((left, "BC"), (right, "NS")):
            row, = [x for x in rows if x["id"] == tag and x["province"] == province]
            layers = []
            edge = 0
            for top, end, name in row["layers"]:
                if edge >= LIMIT:
                    break
                if not (edge == top < end and int(end) == end and name.strip()):
                    raise ValueError(f"Check intervals in {tag}")
                layers.append([int(top), int(end), name])
                edge = end
            if edge < LIMIT:
                raise ValueError(f"Incomplete coverage at {tag}")
            wells[tag] = dict(place=row["place"], layers=layers, province=province)
        hits = matches(wells[left]["layers"], wells[right]["layers"], a, b)
        if not hits or hits != list(range(hits[0], hits[-1]+1)):
            raise ValueError("Each sample needs a single playable depth interval")
        cards.append(dict(tags=[left, right], targets=[a, b], start=hits[0], end=hits[-1]+1))
    return dict(captured=date, source=URL+"logs.json", limit=LIMIT, cards=cards, wells=wells)


def read(key, checkout):
    if checkout:
        raw = subprocess.check_output(["git", "-C", checkout, "show", f"{REV}:web/data/{key}.json"])
    else:
        with urlopen(URL+key+".json", timeout=45) as response:
            raw = response.read()
    if hashlib.sha256(raw).hexdigest() != HASHES[key]:
        raise ValueError(f"Review {key} edition")
    return json.loads(raw)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--checkout", type=Path, help="Local welllayers repository")
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    data = extract(read("logs", args.checkout), read("status", args.checkout)["retrieved"])
    text = json.dumps(data, indent=2) + "\n"
    path = Path(__file__).resolve().parents[1] / "experiences/drill.json"
    if args.check:
        if path.read_text(encoding="utf-8") != text:
            raise SystemExit(f"Regenerate {path}")
    else:
        path.write_text(text, encoding="utf-8")
    print(f"Verified {len(data['cards'])} matches across {len(data['wells'])} logs")
