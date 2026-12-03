"""Copy the three consecutive Highway 1 sections from a reviewed Winter Road Calendar snapshot."""
import argparse
from datetime import date
import json
from pathlib import Path

ROUTES = (
    "wrigley-to-tulita-winter-road-highway-1",
    "tulita-to-norman-wells-winter-road-highway-1",
    "norman-wells-to-fort-good-hope-winter-road-highway-1",
)
DESTINATION = Path(__file__).resolve().parents[1] / "data/v2-winterroads.json"


def make_snapshot(source):
    archive = json.loads(source.read_text(encoding="utf-8"))
    routes = [archive["routes"][slug]["seasons"] for slug in ROUTES]
    years = sorted(set().union(*routes))
    seasons = {}
    for year in years:
        sections = []
        for route in routes:
            opened, closed, _, status = route.get(year, [None, None, None, "missing"])
            if status == "recorded":
                first, last = date.fromisoformat(opened), date.fromisoformat(closed)
                if not date(int(year), 11, 1) <= first < last <= date(int(year) + 1, 4, 30):
                    raise ValueError(f"Review the November–April exhibit axis for {year}")
            elif status not in ("missing", "outside-season"):
                raise ValueError(f"Review {status} in winter {year} before displaying it")
            sections.append([opened, closed, status])
        seasons[year] = sections
    return {"source": archive["source"]["landing"], "workbook": archive["source"]["workbook"],
            "issued": archive["source"]["issued"],
            "workbook_sha256": archive["source"]["sha256"], "route_ids": ROUTES, "seasons": seasons}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("history", type=Path, help="Winter Road Calendar's web/data/history.json")
    args = parser.parse_args()
    DESTINATION.write_text(json.dumps(make_snapshot(args.history), ensure_ascii=False,
                                      separators=(",", ":")) + "\n", encoding="utf-8")
