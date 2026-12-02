"""Import the dated fields used by the V2 preview from a reviewed Regulator Watch checkout."""
import argparse
from collections import Counter
from datetime import date
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
FIELDS = {
    "tobique": ("Tobique", "licence expiry", "expiry_date"),
    "cga": ("Curaçao", "licence expiry", "expiry_date"),
    "ksa": ("Netherlands", "permission term end", "end_date"),
}


def export(sources):
    result = {}
    for slug, (name, label, field) in FIELDS.items():
        source = json.loads((sources / (slug + ".json")).read_text(encoding="utf-8"))
        dates = [date.fromisoformat(row[field]) for row in source["licences"] if row.get(field)]
        if not dates:
            raise ValueError(f"No {field} in {slug}")
        result[slug] = {"name": name, "field": label, "total": len(source["licences"]),
                        "years": dict(sorted(Counter(d.year for d in dates).items())),
                        "observed": source.get("observed_at") or source["checked_at"],
                        "source": source["register_url"]}
        version = source.get("source_versions", {}).get("licences", {})
        if version.get("as_of"):
            result[slug]["edition"] = version["as_of"]
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("sources", type=Path, help="Regulator Watch sources directory")
    output = ROOT / "data/v2-register-dates.json"
    data = export(parser.parse_args().sources)
    output.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
