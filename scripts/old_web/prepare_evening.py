"""Build the locality extracts and date-specific prices. See docs/old-web-evening.md."""
import argparse
from collections import defaultdict
import json
from pathlib import Path
from urllib.request import urlopen

REGIONS = dict(Alberta="AB", British_Columbia="BC", Manitoba="MB", New_Brunswick="NB",
               Newfoundland_and_Labrador="NL", Nova_Scotia="NS", Ontario="ON", Quebec="QC",
               Northwest_Territories="NT", Nunavut="NU", Prince_Edward_Island="PE",
               Saskatchewan="SK", Yukon="YT")


def places(source):
    # Keep the directory name to open the same folder in Directory Days.
    rows = []
    for province, path, links, _, _, hosts, *_ in source["rows"]:
        name = path.split("/")[-1]
        rows.append([name.replace("_", " ") + ", " + REGIONS[province], province + "/" + name, links, hosts])
    return dict(date=source["date"], rows=rows)


def build(read):
    manifest = read("tmanifest", "telecompulse/data/manifest")
    assert manifest["measures"][0][1] == "50/10/U"
    regions, quotes = [], []
    for region in manifest["provinces"]:
        rows = read(region, "telecompulse/data/" + region)
        for name, code, area, reserve, series in rows:
            # Keep subareas separate. No imputation, summing or cross-year substitution.
            label = {"3514019": "Hamilton Township", "5915001": "Langley Township", "5915002": "Langley City"}.get(code, name)
            tag = area.split()[0].lower() + ("-reserve" if reserve else "")
            measures = [None]*10
            for year, base, _, covered, *_ in series:
                if year not in range(2016, 2026) or not base or covered is None:
                    continue
                pct = 100 * covered / base
                if not 0 <= pct <= 100.001:
                    continue
                measures[year - 2016] = round(pct, 2)
            if any(n is not None for n in measures):
                regions.append([label + ", " + region, code, tag, measures])
        survey = read("prices-" + region, "telecompulse/data/prices-" + region)
        # Retain the observed range for one comparable tier, including all quotes.
        groups = defaultdict(list)
        for year, market, plan, tier, town, provider, price in survey:
            if plan == "50/10 Mbps" and town and price is not None and price > 0:
                groups[town, year, market].append(price)
        for (town, year, market), prices in sorted(groups.items()):
            if year in range(2016, 2026):
                quotes.append([town + ", " + region, year, market, min(prices), max(prices), len(prices)])
    assert len(regions) > 1000 and quotes
    return dict(built=manifest["built"], source=manifest["availability"], prices=manifest["pricing"],
                regions=regions, quotes=quotes)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--cache", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    args.cache.mkdir(exist_ok=True, parents=True)
    args.output.mkdir(exist_ok=True, parents=True)

    def read(name, path):
        f = args.cache / (name + ".json")
        if not f.exists():
            with urlopen("https://coolcode.ca/" + path + ".json", timeout=60) as r:
                raw = r.read()
            json.loads(raw)
            f.write_bytes(raw)
        return json.loads(f.read_bytes())

    def write(name, data):
        (args.output / ("evening-" + name + ".json")).write_text(
            json.dumps(data, ensure_ascii=False, separators=(",", ":")) + "\n", encoding="utf-8")

    atlas = build(read)
    write("coverage", atlas)
    local = places(read("localities", "webhistory/directorydays/data/localities"))
    write("folders", local)
    print(len(local["rows"]), "directory labels,", len(atlas["regions"]), "subareas and",
          len(atlas["quotes"]), "price groups")


if __name__ == "__main__":
    main()
