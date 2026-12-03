"""Reproduce Quake Echo comparisons using its saved community centres and spherical distances."""
from collections import Counter
from datetime import datetime
import json
from math import asin, cos, radians, sin, sqrt

from _bench_snapshot import generate

REV = "d97ac6ee65ff0f1ac3d0ed1de30c078354925944"
SHA = "2da78c695c018638a857736a253ebc75ba5c9877a702f7c8b3ce58d35c1ea5b6"
BASE = "https://coolcode.ca/quakeecho/community/"
USGS = "https://earthquake.usgs.gov/earthquakes/eventpage/"
# From scripts/community_pages.py at REV. All six 250 km circles fit the edition.
CENTRES = {
    "halifax": (44.648, -63.575), "whitehorse": (60.721, -135.057),
    "langley": (49.104, -122.661), "tofino": (49.153, -125.907),
    "ottawa": (45.422, -75.697), "quebec-city": (46.813, -71.208),
}


def km(city, event):
    lat, lon = map(radians, CENTRES[city])
    y, x = map(radians, event[2:4])
    a = sin((y-lat)/2)**2 + cos(lat)*cos(y)*sin((x-lon)/2)**2
    return 12742 * asin(sqrt(a))


def review(ok):
    if not ok:
        raise ValueError("Review the Quake Echo comparisons for this edition")


def mine(raw):
    edition = json.loads(raw)
    events = [r for r in edition["records"] if "2016" <= r[1] < "2026" and r[4] >= 3]
    nearby = {c: [r for r in events if km(c, r) <= 250] for c in CENTRES}
    rows = []

    def summary(city, label, value):
        return dict(label=label, value=value, url=BASE + city + "/")

    def event(r):
        reports = "" if r[6] is None else f" · {r[6]:,} felt reports"
        return dict(label=r[1][:10] + " · " + r[7],
                    value=f"M{r[4]:g} · {r[1][11:19]} UTC · {r[5]:g} km deep{reports}",
                    url=USGS + r[0])

    def add(key, city, title, fact, method, question, answer, others, *proof):
        rows.append(dict(
            id="quakes-" + key, topic="Earthquakes", title=title, fact=fact,
            method=method + " In Quake Echo, use the saved community centre and the 250 km radius. "
            "Use Show more for older rows. Dates follow UTC. Distances run along the surface to the epicentre.",
            question=question, answer=answer, options=[answer, *others], evidence=list(proof),
            record=BASE + city + "/", source=next(p["url"] for p in proof if p["url"].startswith(USGS)),
            publisher="US Geological Survey", snapshot="Quake Echo · USGS magnitude 3 and above, "
            "2016–2025 · catalogue checked " + edition["checked_at"][:10]))

    w = nearby["whitehorse"]
    days = Counter(r[1][:10] for r in w)
    day, count = days.most_common(1)[0]
    pair = sorted((r for r in w if r[1][:10] == day and r[4] >= 6), key=lambda r: r[1])
    review((day, count, len(w), [r[4] for r in pair]) == ("2017-05-01", 73, 412, [6.2, 6.3]))
    add("whitehorse-day", "whitehorse", "One day in ten years",
        f"One UTC day, May 1, 2017, accounts for {count} of the {len(w)} magnitude 3+ earthquakes USGS lists within 250 km of Whitehorse in 2016–2025.",
        f"Group the ten years by UTC date. The busiest day accounts for {100*count/len(w):.1f}% of the events. The two largest that day are linked below.",
        "How many magnitude 3+ earthquakes did USGS list within 250 km of Whitehorse on May 1, 2017 UTC?",
        str(count), ["7", "23", "137"], summary("whitehorse", day, f"{count} of {len(w)} events"), *map(event, pair))

    gap = datetime.fromisoformat(pair[1][1]) - datetime.fromisoformat(pair[0][1])
    minutes = round(gap.total_seconds()/60)
    review(minutes == 106 and all("Mosquito Lake" in r[7] for r in pair))
    add("mosquito-lake", "whitehorse", "Two big shocks near Mosquito Lake",
        f"Near Mosquito Lake, Alaska, a magnitude 6.2 earthquake was followed by a 6.3 just {minutes} minutes later on May 1, 2017.",
        "Set the minimum magnitude to 6. Open both dated USGS entries and subtract the first origin time from the second. Round to the nearest minute.",
        "Roughly how far apart were the magnitude 6.2 and 6.3 earthquakes near Mosquito Lake on May 1, 2017?",
        f"{minutes} minutes", ["11 minutes", "47 minutes", "9 hours"], *map(event, pair))

    h = sorted(nearby["halifax"], key=lambda r: km("halifax", r))
    d = round(km("halifax", h[0]))
    review(len(h) == 4 and d == 203 and "Digby" in h[0][7])
    add("halifax-outer-ring", "halifax", "An empty inner circle around Halifax",
        f"All {len(h)} magnitude 3+ earthquakes USGS lists within 250 km of Halifax in 2016–2025 had epicentres over 200 km away. The nearest was about {d} km away.",
        "Compare the Distance column for the four dates. The closest entry lies southwest of Digby. Smaller earthquakes fall outside this catalogue.",
        "How far from Halifax was the nearest magnitude 3+ epicentre in the 2016–2025 USGS results?",
        f"{d} km", ["23 km", "83 km", "153 km"],
        summary("halifax", "Distances from Halifax", " · ".join(f"{km('halifax', r):.0f} km" for r in h)), *map(event, h))

    t = nearby["tofino"]
    july = [r for r in t if r[1].startswith("2024-07")]
    peak = max(july, key=lambda r: r[4])
    review((len(july), len(t), peak[4]) == (30, 112, 6.4))
    add("tofino-july", "tofino", "A busy July off Vancouver Island",
        f"July 2024 alone accounts for {len(july)} of the {len(t)} magnitude 3+ earthquakes USGS lists within 250 km of Tofino, BC, in 2016–2025.",
        f"Count July 2024 dates and divide by the full ten-year count. The share is {100*len(july)/len(t):.1f}%. The largest that month reached magnitude {peak[4]}.",
        "Which month accounts for more than a quarter of the 2016–2025 USGS magnitude 3+ earthquakes within 250 km of Tofino?",
        "July 2024", ["October 2018", "March 2020", "January 2025"],
        summary("tofino", "July 2024", f"{len(july)} events"), summary("tofino", "2016–2025", f"{len(t)} events"), event(peak))

    deep = max(nearby["langley"], key=lambda r: r[5])
    depth, distance = round(deep[5]), round(km("langley", deep))
    review((deep[0], depth, distance) == ("us6000nwgu", 61, 54))
    add("langley-depth", "langley", "Farther down than across",
        f"A magnitude {deep[4]} BC earthquake on October 4, 2024 UTC was about {depth} km deep. Its epicentre was only {distance} km from Langley.",
        "Compare the depth estimate with the surface distance in the Ganges row. These measure different directions. Neither gives the direct distance from Langley to the underground origin.",
        "How deep was the October 4, 2024 UTC magnitude 3.6 earthquake near Ganges, BC, according to USGS?",
        f"About {depth} km", ["About 6 km", "About 23 km", "About 113 km"],
        summary("langley", "Langley to epicentre", f"{distance} km"), event(deep))

    def most_reports(city):
        return max((r for r in nearby[city] if r[6] is not None), key=lambda r: r[6])

    caveat = " Felt reports are voluntary submissions from across the event area. Omit missing counts."
    a = most_reports("langley")
    b = max(nearby["langley"], key=lambda r: r[4])
    review((a[0], b[0]) == ("uw61965081", "us7000pfbs"))
    add("langley-reports", "langley", "The smaller quake drew more reports",
        f"USGS logged {a[6]:,} felt reports for the 2023 Port Townsend quake (M{a[4]:g}), well above the {b[6]:,} for BC’s larger 2025 Sunshine Coast quake (M{b[4]:g}).",
        f"Compare the largest published report count with the highest magnitude in the 2016–2025 Langley results. The difference is {a[6]-b[6]:,} reports." + caveat,
        "About how many more USGS felt reports did the October 2023 Port Townsend quake draw than the February 2025 Sunshine Coast quake?",
        f"{a[6]-b[6]:,}", ["945", "2,945", "8,945"],
        event(a), event(b))

    q = most_reports("quebec-city")
    big = max(nearby["quebec-city"], key=lambda r: r[4])
    review((q[0], big[0]) == ("us70008i6u", "us6000np1d"))
    add("quebec-reports", "quebec-city", "Right at the magnitude cutoff",
        f"A magnitude {q[4]:.1f} quake near L’Épiphanie in 2020 drew {q[6]:,} USGS felt reports, the most listed for any M3+ event within 250 km of Québec City in 2016–2025.",
        "Rank the ten years by published report count. The top event sits at the catalogue’s minimum magnitude. Compare it with the largest quake by magnitude." + caveat,
        "What magnitude was the earthquake with the most listed USGS felt reports within 250 km of Québec City among M3+ events in 2016–2025?",
        f"{q[4]:.1f}", ["3.2", "3.4", "3.8"], event(q), event(big))

    x, y = [round(km(c, big)) for c in ("ottawa", "quebec-city")]
    review(big in nearby["ottawa"] and (x, y) == (239, 146))
    add("two-cities", "ottawa", "One quake appears in two city searches",
        f"The epicentre of the September 2024 magnitude {big[4]} quake near Pierreville was about {x} km from Ottawa and {y} km from Québec City.",
        "Match the September 1 USGS event ID in both city tables before comparing distances. Adding the city counts would count this earthquake twice.",
        "Using Quake Echo’s displayed distances, how much closer was Québec City than Ottawa to the September 2024 Pierreville epicentre?",
        f"{x-y} km", ["33 km", "63 km", "123 km"],
        summary("ottawa", "Ottawa", f"{x} km"), summary("quebec-city", "Québec City", f"{y} km"), event(big))

    edge = max(w, key=lambda r: r[4])
    distance = km("whitehorse", edge)
    review(edge[0] == "us6000rsy1" and 249.5 < distance < 250)
    add("whitehorse-edge", "whitehorse", "Just inside the search circle",
        f"The 2025 magnitude {edge[4]:.1f} Hubbard Glacier quake barely makes Quake Echo’s 250 km Whitehorse search. Its epicentre plots about {distance:.1f} km from the centre.",
        "Set minimum magnitude to 7. Compare radii of 249 and 250 km. The tool filters before rounding the displayed distance. Its spherical calculation uses a 6,371 km Earth radius and the saved Whitehorse point at 60.721° N, 135.057° W.",
        "Which whole-kilometre radius first includes the 2025 Hubbard Glacier epicentre in Quake Echo’s Whitehorse search?",
        "250 km", ["200 km", "225 km", "275 km"],
        summary("whitehorse", "Distance before whole-kilometre rounding", f"About {distance:.2f} km"), event(edge))
    return rows


if __name__ == "__main__":
    generate("quakes", "quakeecho", REV, "web/data/community.json", SHA, mine)
