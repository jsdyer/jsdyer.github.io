"""Recreate the November–December comparison from a Processing History checkout."""
import argparse
import html
import json
from pathlib import Path
import re

ROOT = Path(__file__).resolve().parents[2]
TARGET = ROOT / "facts/inputs/processing-times-2026-12-02.json"
DATES = ["2026-11-04", "2026-12-02"]
PROGRAMS = {"visitor-outside-canada": "Visitor visa", "supervisa": "Super visa",
            "study": "Study permit", "work": "Work permit"}


def extract(repo):
    base = repo / "web/data"
    countries = json.loads((base / "countries.json").read_text())
    rows = {code: {"name": html.unescape(name), "values": {}} for code, name in countries.items()}
    sources = []
    for date in DATES:
        captures = json.loads((base / "history" / (date[:7] + ".json")).read_text())
        item = max((c for c in captures if all(c["programs"][k]["issued"] == date for k in PROGRAMS)),
                   key=lambda c: c["observedAt"])
        sources.append({k: item[k] for k in ("observedAt", "evidence", "sha256")})
        for key in PROGRAMS:
            values = dict(zip(item["countries"], item["programs"][key]["values"], strict=True))
            for code, row in rows.items():
                label = item["dictionary"][values[code]] if code in values else None
                unit = "weeks?" if key in ("work", "study") else "days?"
                match = re.fullmatch(r"(\d+) " + unit, label or "")
                if not match and label not in (None, "No processing time available"):
                    raise ValueError(label)
                row["values"].setdefault(key, []).append(int(match[1]) if match else None)
    return {"dates": DATES, "sources": sources, "programs": PROGRAMS,
            "units": "Visitor and super visas in days. Study and work permits in weeks. Null means no numbered estimate.",
            "places": rows}


def verify(data):
    assert len(data["places"]) == 212
    changes = [[b-a for a,b in row["values"].values() if a is not None and b is not None]
               for row in data["places"].values()]
    comparable = [d for d in changes if len(d) >= 2]
    assert len(comparable) == 87 and sum(min(d) < 0 < max(d) for d in comparable) == 35
    expected = [(95,15,58),(24,2,11),(29,21,29),(20,17,21)]
    for key, counts in zip(PROGRAMS, expected, strict=True):
        pairs = [row["values"][key] for row in data["places"].values()]
        delta = [b-a for a,b in pairs if a is not None and b is not None]
        assert (sum(x<0 for x in delta), delta.count(0), sum(x>0 for x in delta)) == counts
    assert list(data["places"]["IN"]["values"].values()) == [[32,34],[85,90],[8,7],[10,9]]
    assert data["places"]["PH"]["values"]["study"] == [6,6]
    assert data["places"]["PH"]["values"]["supervisa"] == [109,64]
    assert data["places"]["BD"]["values"]["work"] == [33,5]


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, help="Processing History checkout at 0c709057b5278853512669b153415280a84c10b4")
    args = parser.parse_args()
    data = extract(args.source) if args.source else json.loads(TARGET.read_text())
    verify(data)
    if args.source:
        TARGET.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n")
