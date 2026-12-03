"""Reproduce the NWT winter road cards from Winter Road Calendar's 2025 edition."""
import argparse
from datetime import date
from hashlib import sha256
import json
from pathlib import Path
from urllib.request import urlopen

INPUT = ("https://raw.githubusercontent.com/jsdyer/winterroadcalendar/"
         "485cb254d5d66561edbbf1db711cc9e347e1d6e8/web/data/history.json")
DIGEST = "00bae37350638f6722b79fff62dd52abee02dc31b06497a6233eb3adbd28ccef"
DEST = Path(__file__).resolve().parents[1] / "data/winterroads.json"
BASE = "https://coolcode.ca/winterroadcalendar/results/"


def mine(data):
    roads = data["routes"]
    seasons = {}
    for slug, road in roads.items():
        for year, (start, end, days, status) in road["seasons"].items():
            if status != "recorded":
                continue
            if (date.fromisoformat(end) - date.fromisoformat(start)).days != days:
                raise ValueError(f"Check dates for {slug} {year}")
            seasons[slug, int(year)] = (start, end, days)

    cards = []

    def evidence(slug, year):
        start, end, days = seasons[slug, year]
        return dict(label=roads[slug]["name"], value=f"{start} to {end} ({days} days)", url=BASE + slug + "/")

    def add(key, title, fact, method, question, answer, alternatives, items):
        options = sorted([answer, *alternatives], key=lambda x: sha256((key + x).encode()).digest())
        cards.append(dict(id="winterroads-" + key, topic="NWT winter roads", title=title, fact=fact,
                          method=method + " Durations measure the gap between dates and can include interruptions.",
                          question=question, answer=answer, options=options, evidence=items,
                          record=items[0]["url"], source=data["source"]["landing"], publisher="NWT Bureau of Statistics",
                          snapshot="GNWT Department of Infrastructure records, 1993–94 to 2024–25. "
                                   "The NWT Bureau of Statistics issued this workbook on August 31, 2025. "
                                   "Source data © Government of the Northwest Territories.",
                          input=INPUT))

    ordered = sorted(seasons, key=lambda pair: seasons[pair][2])
    short, long = ordered[0], ordered[-1]
    if short != ("wekweeti-winter-road", 2023) or long != ("peel-river-crossing", 2007):
        raise ValueError("Review the extreme seasons")
    longest = seasons[long][2]
    shortest = seasons[short][2]
    add("peel-halloween", "From before Halloween into May",
        f"At {longest} days in 2007–08, the Peel River crossing had the longest of {len(ordered)} NWT route seasons where dates matched reported durations from 1993–94 to 2024–25.",
        "The Peel River crossing opened on October 30, 2007 and closed on May 11, 2008. Sort all route seasons with matching dates and published day counts by duration. Exclude missing entries, footnotes and conflicts. The two longest follow.",
        "How many days separated the Peel River crossing’s opening and closing dates in 2007–08?",
        f"{longest} days", ["94 days", "124 days", "154 days"], [evidence(*k) for k in ordered[-2:][::-1]])
    add("wekweeti-spring", "A winter road that opened in spring",
        f"In 2024, the NWT’s Wekweètì winter road opened on March 21 and closed just {shortest} days later. The previous winter’s span was {seasons[short[0], 2022][2]} days.",
        "Compare the two consecutive route entries. Subtract opening from closing in each winter.",
        "How far apart were the opening and closing dates of the Wekweètì winter road in spring 2024?",
        f"{shortest} days", ["9 days", "36 days", "72 days"], [evidence(*short), evidence(short[0], 2022)])

    dettah = "dettah-ice-road"
    years = sorted(y for s, y in seasons if s == dettah)
    y = 2023
    before, after = (seasons[dettah, t][2] for t in (y, y + 1))
    gain = 100 * (after - before) / before
    add("dettah-rebound", "Two very different winters at Dettah",
        f"The NWT’s Dettah Ice Road went from a {before}-day season in 2023–24, its shortest in {len(years)} winters since 1993–94, to {after} days in 2024–25. That’s a {gain:.0f}% increase.",
        "Find the shortest recorded Dettah season. Divide the next winter’s gain in days by the shorter season and multiply by 100.",
        "How much longer was the Dettah Ice Road season in 2024–25 than in 2023–24?",
        f"{gain:.0f}%", ["20%", "33%", "75%"], [evidence(dettah, y), evidence(dettah, y + 1)])
    if min(years, key=lambda t: seasons[dettah, t][2]) != y:
        raise ValueError("Review Dettah minimum")

    wrigley = "wrigley-to-tulita-winter-road-highway-1"
    years = sorted((y for s, y in seasons if s == wrigley), key=lambda y: seasons[wrigley, y][2])
    lo, hi = years[0], years[-1]
    a, b = seasons[wrigley, lo][2], seasons[wrigley, hi][2]
    add("wrigley-range", "Two very different seasons on Highway 1",
        f"On the Wrigley–Tulita winter road in the NWT, the shortest season from 1993–94 to 2024–25 lasted {a} days ({lo}–{str(lo+1)[-2:]}). The longest lasted {b} ({hi}–{str(hi+1)[-2:]}).",
        f"Sort the {len(years)} valid Wrigley–Tulita entries by days and subtract the shortest span from the longest.",
        "How many days separated the longest and shortest Wrigley–Tulita seasons in the 1993–94 to 2024–25 records?",
        f"{b-a} days", ["31 days", "49 days", "111 days"], [evidence(wrigley, lo), evidence(wrigley, hi)])

    river = "mackenzie-river-crossing-at-tsiigehtchic"
    years = sorted(y for s, y in seasons if s == river)
    may = [y for y in years if date.fromisoformat(seasons[river, y][1]).month == 5]
    add("mackenzie-may", "Ice crossings in May",
        f"The Mackenzie River crossing at Tsiigehtchic in the NWT closed in May in {len(may)} of the {len(years)} winters from 1993–94 to 2024–25.",
        "Count closing dates with month 5 for this crossing. Compare that count with the number of its consistent seasons. The examples show a May closing and an April closing.",
        "In how many of the 32 winters from 1993–94 to 2024–25 did the Tsiigehtchic crossing close in May?",
        str(len(may)), ["5", "13", "32"], [evidence(river, may[-1]), evidence(river, max(set(years) - set(may)))])
    return cards


def run():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--snapshot", type=Path)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    if args.snapshot:
        raw = args.snapshot.read_bytes()
    else:
        with urlopen(INPUT, timeout=40) as response:
            raw = response.read()
    if sha256(raw).hexdigest() != DIGEST:
        raise SystemExit("Snapshot differs from the pinned edition")
    cards = mine(json.loads(raw))
    result = json.dumps(cards, indent=2, ensure_ascii=False) + "\n"
    if args.check:
        if DEST.read_text(encoding="utf-8") != result:
            raise SystemExit(f"Generated collection differs from {DEST.name}")
    else:
        DEST.write_text(result, encoding="utf-8")
    print(len(cards), DEST.stem, "facts")


if __name__ == "__main__":
    run()
