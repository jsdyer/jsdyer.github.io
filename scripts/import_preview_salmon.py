"""Refresh the homepage salmon scale calendar from a reviewed Salmon Lines snapshot."""
import argparse
import gzip
from html import escape
import json
from pathlib import Path
import re

YEARS = range(2001, 2025)
DEFAULT_YEAR = 2010
RUNS = {
    "46239-220": "Adams River · Late",
    "46843-286": "Chilko River · Summer",
    "46098-198": "Birkenhead River · Late",
    "46893-291": "Horsefly River · Summer",
}
TEMPLATE = Path(__file__).resolve().parents[1] / "templates/v2-salmon.html"


def load_snapshot(directory):
    source = json.loads((directory / "source.json").read_text())
    column = source["measures"].index("NATURAL_ADULT_SPAWNERS") + 1
    with gzip.open(directory / "index.json.gz", "rt") as handle:
        index = {row[0]: row for row in json.load(handle)}
    runs = {}
    for path in sorted(directory.glob("observations-*.json.gz")):
        with gzip.open(path, "rt") as handle:
            shard = json.load(handle)
        for key in RUNS.keys() & shard.keys():
            name, species = index[key][1], index[key][3]
            if species != "Sockeye" or key in runs:
                raise ValueError(f"Unexpected series {key}: {name}, {species}")
            values = {row[0]: row[column] for row in shard[key]}
            runs[key] = {"name": name, "counts": [values.get(year, "absent") for year in YEARS]}
    if runs.keys() != RUNS.keys():
        raise ValueError(f"Missing populations: {RUNS.keys() - runs.keys()}")
    return {"edition": source["edition"], "sourceSHA256": source["sha256"], "csv": source["url"],
            "first": YEARS.start, "runs": {key: runs[key] for key in RUNS}}


def band(value):
    if value == "absent":
        return "absent"
    if value is None:
        return "blank"
    if value == 0:
        return "zero"
    if value < 10000:
        return "low"
    if value < 100000:
        return "mid"
    if value < 1000000:
        return "high"
    return "peak"


def reading(value):
    if value == "absent":
        return "No survey row"
    if value is None:
        return "Estimate blank"
    return f"{value:,}"


def scales(values):
    result = []
    for index, (year, count) in enumerate(zip(YEARS, values)):
        col, row = divmod(index, 4)
        # The upper and lower rows tuck into the contour of the illustrated salmon.
        x = 101 + 48 * col + (4 if col == 0 else 0) + (5 if row % 2 == 1 else 0)
        y = 42 + 19 * row + (4 if col in {0, 5} else 0)
        selected = " is-chosen" if year == DEFAULT_YEAR else ""
        result.append(f'<g class="sl-scale{selected}" transform="translate({x} {y})" data-sl-year="{year}">'
                      f'<title>{year} · {reading(count)}</title><path class="sl-{band(count)}" '
                      f'd="M1 2Q23 -1 44 2v6q-5 9-21 12Q6 18 1 8Z"/>'
                      f'<text x="22" y="14">{year % 100:02}</text></g>')
    return "\n".join(result)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("snapshot", type=Path)
    data = load_snapshot(parser.parse_args().snapshot)
    default = data["runs"][next(iter(RUNS))]["counts"]
    options = "".join(f'<option value="{key}">{escape(label)}</option>' for key, label in RUNS.items())
    html = TEMPLATE.read_text(encoding="utf-8")
    csv = f'<a href="{escape(data["csv"], quote=True)}">DFO source CSV · {escape(data["edition"])}</a>'
    for tag, value in {"options": options, "scales": scales(default),
                       "count": reading(default[DEFAULT_YEAR - YEARS.start]),
                       "csv": csv,
                       "gaps": "Hollow scales mark a reported zero." if 0 in default else ""}.items():
        pattern = rf"(<!-- sl:{tag} -->).*?(<!-- /sl:{tag} -->)"
        html, matches = re.subn(pattern, lambda match: match[1] + value + match[2], html, flags=re.S)
        if matches != 1:
            raise ValueError(f"Missing or duplicate marker {tag}")
    payload = json.dumps(data, ensure_ascii=False, separators=(",", ":")).replace("<", r"\u003c")
    html, matches = re.subn(r'(<script type="application/json" id="sl-data">).*?(</script>)',
                            lambda m: m[1] + payload + m[2], html, flags=re.S)
    if matches != 1:
        raise ValueError("Missing or duplicate salmon dataset")
    TEMPLATE.write_text(html, encoding="utf-8")


if __name__ == "__main__":
    main()
