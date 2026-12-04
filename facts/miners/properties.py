"""Reproduce the reviewed federal-property-atlas edition and quiz answers."""

import json
from _bench_snapshot import generate
from _record_cards import collection
from collections import Counter
import gzip


def mine(raw):
    rows = {x["id"]: x for x in json.loads(gzip.decompress(raw))}
    cards, add = collection(
        "properties",
        "Federal buildings",
        "Treasury Board of Canada Secretariat",
        "https://open.canada.ca/data/en/dataset/08013e71-101a-457c-af76-c7b13a08ff64",
        "Directory of Federal Real Property · Nova Scotia · December 2, 2026 edition",
    )
    path = "federal-property-atlas/?region=NS&id="
    structures = sorted(rows["02731-01"]["structures"], key=lambda x: x[1])
    assert {r[0] for r in structures[:2]} == {"Red Barn", "Blair House"} and structures[0][1] == structures[
        1
    ][1] == "1912"
    add(
        "kentville",
        path + "02731-01",
        "A barn and a house share a birthday",
        "The Red Barn and Blair House both date to 1912 in the federal directory for Kentville Research and Development Centre.",
        "Sort construction years for structures on property 02731-01. The two oldest listed buildings share a year. The directory covers structures on this property.",
        "Which building shares the Red Barn’s 1912 construction year at Kentville Research and Development Centre?",
        "Blair House",
        ["Weather Station", "Greenhouse Workshop", "Main Complex"],
        [(r[0], r[1]) for r in structures[:4]],
    )
    park = rows["03842-01"]["structures"]
    years = Counter(r[1] for r in park)
    year, n = years.most_common(1)[0]
    add(
        "highlands",
        path + "03842-01",
        "A busy building year in Cape Breton",
        f"Of {len(park)} structures on one Cape Breton Highlands National Park property record, {n} share the construction year {year}.",
        "Count construction years on federal property 03842-01. This is a directory snapshot. Structures removed before the snapshot may be absent.",
        "Which construction year appears most often on Cape Breton Highlands National Park property 03842-01?",
        year,
        ["1939", "1953", "2014"],
        [(y, f"{count} structures") for y, count in years.most_common(3)],
    )
    return cards


if __name__ == "__main__":
    generate(
        "properties",
        "federal-property-atlas",
        "0823a75424ada4a2ea3fb261bd691490eade423d",
        "data/NS.json.gz",
        "a6f7f6078f6844d159cf77ad371cf76ec622ab7507674d9af71f92cde1642b1c",
        mine,
    )
