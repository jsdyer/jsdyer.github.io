"""Compare agency fire perimeters near Canadian place reference points."""
from collections import Counter
import json

from _bench_snapshot import generate
from _record_cards import collection


def shared(places, pair, ref):
    rows = []
    for name in pair:
        row, = [r for r in places[name]["records"] if r["ref"] == ref]
        rows.append(row)
    a, b = rows
    assert all(a[k] == b[k] for k in ["year", "agency", "hectares"])
    return rows


def mine(raw):
    data = json.loads(raw)
    assert (data["startYear"], data["endYear"], data["radiusKm"]) == (2000, 2024, 25)
    places = {p["name"]: p for p in data["places"]}
    cards, add = collection(
        "fire-perimeters", "Canadian fire perimeters", "Natural Resources Canada, Canadian Forest Service",
        "https://cwfis.cfs.nrcan.gc.ca/en/catalogue/results/668421c2-4477-410b-9dd0-aea980c5b4f0",
        "Canadian National Fire Database, 2000–2024 selection checked November 28, 2026",
    )

    def profile(name):
        return "firefootprints/places/" + places[name]["slug"] + "/"

    ref = "NS-2023-09-011-2023"
    pair = ["Halifax", "Upper Tantallon"]
    rows = shared(places, pair, ref)
    a = rows[0]
    distances = [f"{r['metres'] / 1000:.1f} km" for r in rows]
    assert distances == ["18.3 km", "3.4 km"] and round(a["hectares"]) == 970
    add("shared", "firefootprints/compare/halifax-and-upper-tantallon/",
        "One Nova Scotia fire on two maps",
        "One 970-hectare Nova Scotia fire mapped in 2023 came within 3.4 km of the Upper Tantallon reference point and 18.3 km of the Halifax point.",
        "Match the unique agency reference, year and full mapped area on both maps. Each distance runs from the named place point to the nearest mapped area. Counting both rows would double-count this perimeter.",
        "Which two Nova Scotia place maps share the 2023 fire perimeter recorded as " + ref + "?",
        "Halifax and Upper Tantallon", ["Halifax and Shelburne", "Truro and Shelburne", "Sydney and Baddeck"],
        [("Agency reference", ref), ("Full area", f"{a['hectares']:,.1f} ha"), *zip(pair, distances)])
    for name, item in zip(pair, cards[-1]["evidence"][2:]):
        item["url"] = "https://coolcode.ca/" + profile(name)

    rows = places["Jasper"]["records"]
    marked = sum(r["prescribed"] == "yes" for r in rows)
    assert (marked, len(rows)) == (27, 147)
    add("jasper", profile("Jasper"), "Why a fire map includes planned burns",
        "Of 147 fire perimeters mapped within 25 km of the Jasper reference point from 2000 to 2024, 27 were marked as prescribed burns.",
        "Count records with an explicit prescribed burn flag. The remaining records lack that flag. Coverage varies over time, and a fire can have more than one record.",
        "How many of the 147 mapped records near Jasper were explicitly marked as prescribed burns?",
        marked, ["0", "12", "120"],
        [("All mapped records", len(rows)), ("Marked prescribed", marked), ("Without that flag", len(rows) - marked)])

    counts = Counter(r["agency"] for r in places["Flin Flon"]["records"])
    assert counts == {"MB": 74, "SK": 8}
    add("border", profile("Flin Flon"), "A fire map that crosses a provincial border",
        "Within 25 km of the Flin Flon reference point, the 2000–2024 archive includes 74 Manitoba fire records and eight from Saskatchewan.",
        "Group the mapped records by reporting agency. A search radius can cross the border, and the agency code alone cannot tell how much land burned on either side.",
        "Which province supplied eight of the 82 mapped fire records around Flin Flon in this edition?",
        "Saskatchewan", ["Ontario", "Alberta", "Manitoba"],
        [("Manitoba agency", counts["MB"]), ("Saskatchewan agency", counts["SK"]), ("Total records", sum(counts.values()))])

    horse, = [r for r in places["Fort McMurray"]["records"] if r["ref"] == "AB-2016-MWF009"]
    ha = horse["hectares"]
    assert horse["name"] == "Horse River Wildfire" and round(ha) == 486175
    add("horse-river", profile("Fort McMurray"), "How large was the Horse River perimeter?",
        f"The full 2016 Horse River wildfire perimeter near Fort McMurray covered about {ha / 100:,.0f} square kilometres in the national fire archive.",
        "Divide the national archive’s calculated area in hectares by 100. The search radius selects records. The area includes the full polygon beyond that circle and does not measure damage inside Fort McMurray.",
        "Approximately how many square kilometres did the archived Horse River perimeter cover?",
        f"{ha / 100:,.0f}", ["49", "486", "48,618"],
        [("Agency reference", horse["ref"]), ("Full mapped area", f"{ha:,.1f} ha"), ("Square kilometres", f"{ha / 100:,.1f}")])
    largest, second = sorted(places["Shelburne"]["records"], key=lambda r: -r["hectares"])[:2]
    ratio = largest["hectares"] / second["hectares"]
    assert (largest["year"], second["year"], round(ratio)) == (2023, 2012, 122)
    add("shelburne", profile("Shelburne"), "One perimeter dwarfs the rest near Shelburne",
        "Near Shelburne, Nova Scotia, the largest mapped fire in the 2000–2024 selection covered about 122 times the area of the next largest.",
        "Rank archive records within 25 km of the Shelburne point by full mapped area. Divide the first area by the second before rounding. Both polygons can extend beyond the search radius.",
        "Which year produced the largest mapped perimeter near Shelburne in the 2000–2024 selection?",
        largest["year"], ["2008", "2012", "2024"],
        [(f"{r['year']} · {r['ref']}", f"{r['hectares']:,.1f} ha") for r in (largest, second)]
        + [("Area ratio", f"{ratio:.1f} to 1")])
    return cards


if __name__ == "__main__":
    generate("fire-perimeters", "firefootprints", "5648a9aefcd9859a7feb7cd5d92a9faff175aa29",
             "web/data/places.json", "4323d64679384851727f7b1c74264136c007d97611e158d906b09800571ac413", mine)
