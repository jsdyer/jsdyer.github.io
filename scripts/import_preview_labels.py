"""Refresh the origin evidence displayed in the Canadian labels homepage exhibit."""
import argparse
from html import escape
import json
from pathlib import Path
import re

PRODUCTS = ["oka-original", "balanced-espresso", "salish-apple-juice", "maple-leaf-bottle", "veritas-block-plane"]
# Each evidence field names its supporting entries in Maple Label’s reviewed source list.
LAYER_SOURCES = {
    "oka-original": {"inputs": ["qc", "oka"], "processing": ["qc", "oka"]},
    "balanced-espresso": {"inputs": ["espresso"], "processing": ["espresso"]},
    "salish-apple-juice": {"inputs": ["salish"]},
    "maple-leaf-bottle": {"inputs": ["maplearea"], "processing": ["mapleprocessor", "maple"], "ownership": ["mapleowner"]},
    "veritas-block-plane": {"processing": ["veritas"], "ownership": ["lee-valley"]},
}
TEMPLATE = Path(__file__).resolve().parents[1] / "templates/v2-labels.html"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("checkout", type=Path, help="Reviewed Maple Label checkout")
    directory = parser.parse_args().checkout / "web/data"
    source = json.loads((directory / "catalogue.json").read_text())
    status = json.loads((directory / "status.json").read_text())
    products = {row["id"]: row for row in source["products"]}
    sources = {row["id"]: row for row in source["sources"]}
    records = []
    for key in PRODUCTS:
        row = products[key]
        entry = {k: row[k] for k in ("id", "name", "claim", "inputs", "processing", "ownership")}
        entry["sources"] = [[sources[i]["name"], sources[i]["url"]] for i in row["sources"]]
        layers = LAYER_SOURCES[key]
        if set(layers) != {field for field in ("inputs", "processing", "ownership") if row[field]}:
            raise ValueError(f"Review the evidence for each field in {key}")
        entry["reviewNotes"] = {
            i: f"Publisher wording reviewed {sources[s]['reviewed_at']} UTC. {sources[s].get('review_note', '')}".strip()
            for i, s in enumerate(row["sources"]) if sources[s].get("reviewed_at")
        }
        entry["needsReview"] = [i for i, source_id in enumerate(row["sources"]) if source_id in status["needs_review"]]
        entry["citations"] = {field: [row["sources"].index(s) for s in ids] for field, ids in layers.items()}
        if any(not url.startswith("https://") for _, url in entry["sources"]):
            raise ValueError("Source link must use HTTPS")
        records.append(entry)
    first = records[0]
    html = TEMPLATE.read_text()
    defaults = {
        "options": "".join(f'<option value="{escape(p["id"])}">{escape(p["name"])}</option>' for p in records),
        "name": escape(first["name"]), "claim": escape(first["claim"]),
        "evidence": escape(first["inputs"]), "date": escape(source["reviewed_at"]),
        "layer-sources": " ".join(f'<a href="{escape(first["sources"][i][1])}">{escape(first["sources"][i][0])}</a>'
                                  for i in first["citations"]["inputs"]),
        "sources": "".join(f'<li><a href="{escape(url)}">{escape(name)}</a></li>' for name, url in first["sources"]),
    }
    for tag, value in defaults.items():
        html, n = re.subn(rf"(<!-- ml:{tag} -->).*?(<!-- /ml:{tag} -->)", lambda m: m[1]+value+m[2], html, flags=re.S)
        if n != 1:
            raise ValueError(f"Missing template field {tag}")
    data = json.dumps(records, ensure_ascii=False, separators=(",", ":")).replace("<", r"\u003c")
    html, n = re.subn(r'(<script type="application/json" id="ml-data">).*?(</script>)',
                      lambda m: m[1]+data+m[2], html, flags=re.S)
    if n != 1:
        raise ValueError("Missing label data")
    TEMPLATE.write_text(html)


if __name__ == "__main__":
    main()
