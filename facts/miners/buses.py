"""Reproduce Metro Vancouver bus facts from Route Mirror's TransLink edition."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
from urllib.request import urlopen

INPUT = ("https://raw.githubusercontent.com/jsdyer/routemirror/"
         "b6b34c733601c744ba41b8dc6a2ddd1d7ae4f2e5/web/data/loads.json")
DIGEST = "b86c61dc796356cd949c3910c0dd07fc7eb9de937cdda8aee8ec56c800747eed"
DEST = Path(__file__).resolve().parents[1] / "data/buses.json"
BASE = "https://coolcode.ca/routemirror/records/"
FALL = BASE + "conditions/fall-mf/"
PEAK = (" Compare TransLink’s weekday time bands starting at 06:00 and 15:00 in fall. "
        "Peak load factor expresses the average load at the busiest point of a trip as a percentage of vehicle capacity.")
ANNUAL = " Annual boarding estimates cover all service periods. One person can board many times."


def route(number):
    return BASE + "routes/" + number.lower() + "/"


def mine(data):
    cards = []

    def add(key, title, fact, method, question, answer, alternatives, items, annual=False):
        options = sorted([answer, *alternatives], key=lambda x: sha256((key + x).encode()).digest())
        cards.append(dict(id="buses-" + key, topic="Metro Vancouver buses", title=title, fact=fact,
                          method=method + (ANNUAL if annual else PEAK),
                          question=question, answer=answer, options=options, evidence=items,
                          record=items[0]["url"], source=data["annual_source" if annual else "source"],
                          publisher="TransLink · annual CSV" if annual else "TransLink · peak load CSV",
                          snapshot=f"TransLink, {data['edition']} Transit Service Performance Review. "
                                   f"Route Mirror downloaded the tables on {data['retrieved']}.", input=INPUT))

    fall = data["entries"]["2025|Fall|MF"]
    pairs = []
    for directions in fall.values():
        for a, b in (("WEST", "EAST"), ("NORTH", "SOUTH")):
            if a not in directions or b not in directions:
                continue
            am, pm = directions[a]
            other_am, other_pm = directions[b]
            if None not in (am, pm, other_am, other_pm):
                pairs.append((am - other_am, pm - other_pm))
    flips = sum(am * pm < 0 for am, pm in pairs)
    add("fall-reversals", "When the fuller bus goes the other way",
        f"On fall weekdays in 2025, the fuller direction changed from morning to afternoon on {flips} of {len(pairs)} Metro Vancouver bus routes with comparable peak loads.",
        "Keep opposite directions on the same route with all four load factors. Count pairs in which different directions led at the two peaks. A tie at either peak cannot qualify.",
        "About what share of comparable Metro Vancouver bus direction pairs reversed their peak load leader on fall weekdays in 2025?",
        f"{100*flips/len(pairs):.0f}%", ["19%", "39%", "59%"],
        [dict(label="Complete direction pairs in 2025", value=str(len(pairs)), url=FALL),
         dict(label="Pairs that switched leaders", value=str(flips), url=FALL)])

    def peak_values(number, direction):
        am, pm = fall[number][direction]
        return dict(label=f"Route {number} · {direction.lower()}bound", value=f"AM {am:.1f}%, PM {pm:.1f}%",
                    url=route(number))

    west, east = (fall["555"][d] for d in ("WEST", "EAST"))
    am, pm = west[0] - east[0], east[1] - west[1]
    if min(am, pm) <= 50:
        raise ValueError("Review Route 555 directions and gaps")
    add("555-flip", "A fifty-point lead in each direction",
        "At peak load on fall weekdays in 2025, TransLink’s Route 555 was over 50 percentage points fuller westbound in the morning and eastbound in the afternoon.",
        f"Subtract eastbound from westbound in the morning and westbound from eastbound in the afternoon. Using unrounded inputs gives {am:.1f} and {pm:.1f} percentage points.",
        "Which direction had the higher average peak load factor on TransLink’s Route 555 on fall weekdays in 2025?",
        "West in the morning, east in the afternoon",
        ["East in the morning, west in the afternoon", "West at both peaks", "East at both peaks"],
        [peak_values("555", d) for d in ("WEST", "EAST")])

    am, pm = fall["99"]["WEST"][0], fall["99"]["EAST"][1]
    if min(am, pm) <= 100:
        raise ValueError("Review Route 99 loads")
    add("99-capacity", "Above 100% in both directions at different times",
        f"On fall weekdays in 2025, TransLink’s Route 99 averaged {am:.1f}% of capacity at peak load westbound in the morning and {pm:.1f}% eastbound in the afternoon.",
        "Read the westbound morning and eastbound afternoon averages. Both exceed 100%. Individual trips and stops can differ.",
        "On fall weekdays in 2025, which Route 99 averages exceeded 100% of capacity at peak load?",
        "Both westbound AM and eastbound PM", ["Only westbound AM", "Only eastbound PM", "Neither"],
        [peak_values("99", d) for d in ("WEST", "EAST")])

    def total(year, number):
        return data["annual"][str(year)][number][0]

    def boarding(year, number):
        return dict(label=f"Route {number} · {year}", value=f"{total(year, number):,.0f} boardings", url=route(number))

    gap = total(2025, "R4") - total(2025, "49")
    add("r4-and-49", "Two routes nearly neck and neck",
        f"TransLink’s R4 and 49 each had about 8.6 million boardings in 2025. The R4 led by just {gap:,.0f} boardings, roughly {100*gap/total(2025,'49'):.2f}%.",
        "Subtract Route 49’s annual estimate from the R4’s before rounding to whole boardings. Divide the gap by Route 49’s estimate to get the percentage lead.",
        "Roughly how many boardings separated TransLink’s R4 and 49 in 2025, when each had about 8.6 million?",
        "10,000", ["1,000", "100,000", "1 million"], [boarding(2025, n) for n in ("R4", "49")], annual=True)

    years = [2023, 2024, 2025]
    count = sum(total(y, "99") for y in years)
    add("99-three-years", "Three years on Route 99",
        f"TransLink recorded an estimated {count/1e6:.1f} million boardings on Metro Vancouver’s Route 99 from 2023 through 2025, with over 10 million in each year.",
        "Add the three annual Route 99 estimates before rounding the sum to the nearest tenth of a million.",
        "About how many times did passengers board TransLink’s Route 99 across 2023, 2024 and 2025 combined?",
        f"{count/1e6:.1f} million", ["10.7 million", "21.3 million", "43.4 million"],
        [boarding(y, "99") for y in years], annual=True)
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
