"""Pack a reviewed Holiday Clock Canada Holidays snapshot for the V2 comparison."""
import json
import sys
from datetime import date
from pathlib import Path


def compact(source):
    places, years = {}, {}
    for year, records in source["years"].items():
        rows = years[year] = []
        ids = set()
        for row in records:
            if row["id"] in ids or not row["nameEn"]:
                raise ValueError(f"Invalid holiday in {year}")
            ids.add(row["id"])
            dates = [date.fromisoformat(row[k]) for k in ("date", "observedDate")]
            if any(d.year != int(year) for d in dates):
                raise ValueError("Review cross-year dates before importing")
            codes = []
            for p in row["provinces"]:
                code = p["id"]
                place = dict(name=p["nameEn"], url=p["sourceLink"])
                if (not place["url"].startswith("https://") or code in codes
                        or places.setdefault(code, place) != place):
                    raise ValueError(f"Review source for {code}")
                codes.append(code)
            if codes:
                rows.append(dict(day=row["date"], observed=row["observedDate"],
                                 name=row["nameEn"], places=codes))
        if len({p for r in rows for p in r["places"]}) != 13:
            raise ValueError(f"Missing region in {year}")
    if not any(r["day"] == "2026-02-16" and "NS" in r["places"] for r in years["2026"]):
        raise ValueError("Refresh the opening example")
    return dict(saved=source["retrievedAt"][:10], places=places, years=years)


if __name__ == "__main__":
    data = compact(json.loads(Path(sys.argv[1]).read_text(encoding="utf-8")))
    output = Path(__file__).resolve().parents[1] / "data/v2-holidays.json"
    output.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
