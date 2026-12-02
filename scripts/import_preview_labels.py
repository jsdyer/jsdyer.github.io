"""Refresh the origin evidence displayed in the Canadian labels homepage exhibit."""
import argparse
from html import escape
import json
from pathlib import Path
import re

PRODUCTS = ["oka-original", "balanced-espresso", "salish-apple-juice", "maple-leaf-bottle", "veritas-block-plane"]
TEMPLATE = Path(__file__).resolve().parents[1] / "templates/v2-labels.html"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("checkout", type=Path, help="Reviewed Maple Label checkout")
    source = json.loads((parser.parse_args().checkout / "web/data/catalogue.json").read_text())
    products = {row["id"]: row for row in source["products"]}
    sources = {row["id"]: row for row in source["sources"]}
    records = []
    for key in PRODUCTS:
        row = products[key]
        entry = {k: row[k] for k in ("id", "name", "claim", "inputs", "processing", "ownership")}
        entry["sources"] = [[sources[i]["name"], sources[i]["url"]] for i in row["sources"]]
        if any(not url.startswith("https://") for _, url in entry["sources"]):
            raise ValueError("Source link must use HTTPS")
        records.append(entry)
    first = records[0]
    html = TEMPLATE.read_text()
    defaults = {
        "options": "".join(f'<option value="{escape(p["id"])}">{escape(p["name"])}</option>' for p in records),
        "name": escape(first["name"]), "claim": escape(first["claim"]),
        "evidence": escape(first["inputs"]), "date": escape(source["reviewed_at"]),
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
