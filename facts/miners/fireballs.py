"""Rebuild the Fireball Ledger cards from the pinned catalogue and city centres."""
import argparse
from collections import defaultdict
from datetime import datetime
import json
from math import asin, ceil, cos, radians, sin, sqrt
from pathlib import Path
import subprocess
from urllib.request import urlopen

REV = "849344edaf8ebccacfbc53be1c3ac3192d8f9002"
RAW = f"https://raw.githubusercontent.com/jsdyer/fireballledger/{REV}/web/"
CAPTURE = "data/captures/20261130T232833Z.json"
BASE = "https://coolcode.ca/fireballledger/"
OUTPUT = Path(__file__).resolve().parents[1] / "data/fireballs.json"
RADIUS = 6371.0088


def point(row):
    return (float(row["lat"]) * (-1 if row["lat-dir"] == "S" else 1),
            float(row["lon"]) * (-1 if row["lon-dir"] == "W" else 1))


def distance(a, b):
    lat, lon = map(radians, a)
    other, east = map(radians, b)
    h = sin((other-lat)/2)**2 + cos(lat)*cos(other)*sin((east-lon)/2)**2
    return 2 * RADIUS * asin(sqrt(min(1, h)))


def coords(row):
    return f'{row["lat"]}° {row["lat-dir"]}, {row["lon"]}° {row["lon-dir"]}'


def day(row):
    return BASE + "?day=" + row["date"][:10] + "#rows"


def evidence(label, value, url):
    return dict(label=label, value=value, url=url)


def event(row, value):
    return evidence(row["date"] + " UTC", value, day(row))


def elapsed(a, b):
    return int((datetime.fromisoformat(b["date"]) - datetime.fromisoformat(a["date"])).total_seconds())


def duration(seconds):
    return f"{seconds // 60} min {seconds % 60} s"


def build(data, centres):
    rows = sorted(data["records"], key=lambda r: r["date"])
    located = [r for r in rows if r["lat"] is not None and r["lon"] is not None]
    edition = (f'Fireball Ledger · NASA/JPL capture {data["capturedAt"][:10]} · {len(rows):,} reports '
               f'from {rows[0]["date"][:10]} to {rows[-1]["date"][:10]}. Sensor coverage is incomplete.')
    cards = []

    def add(key, title, fact, method, question, answer, options, proof, record=None):
        if len(fact) > 160 or answer not in options or len(set(options)) != 4:
            raise ValueError(key)
        cards.append(dict(id="fireballs-" + key, topic="Fireballs", title=title, fact=fact,
                          method=method, question=question, answer=answer, options=options,
                          evidence=proof, record=record or proof[0]["url"],
                          source="https://cneos.jpl.nasa.gov/fireballs/", publisher="NASA/JPL CNEOS",
                          snapshot=edition, input=RAW + CAPTURE))

    # A missing position still counts for a question about time.
    gaps = [(elapsed(a, b), a, b) for a, b in zip(rows, rows[1:])]
    seconds, a, b = min(gaps, key=lambda pair: pair[0])
    assert a["date"][:10] == b["date"][:10] == "2011-03-23" and b["lat"] is None
    gap = duration(seconds)
    add("eight-minutes", "Two fireballs in under ten minutes",
        f'On March 23, 2011, two fireballs reached peak brightness just {gap} apart. That was the shortest gap in {len(rows):,} NASA/JPL reports.',
        "Sort all peak times in UTC and subtract each from the next. Keep reports with missing coordinates. "
        "The second report has no position, so the time gap alone cannot tell us how close the events were in space.",
        "How far apart in time were the two fireball peaks recorded on March 23, 2011?",
        gap, ["2 min 14 s", gap, "22 min 48 s", "42 min 34 s"],
        [event(a, coords(a)), event(b, "Position unreported")])

    by_day = defaultdict(list)
    for row in rows:
        by_day[row["date"][:10]].append(row)
    busiest = max(by_day, key=lambda d: len(by_day[d]))
    group = by_day[busiest]
    assert busiest == "2019-11-28" and len(group) == 3 and sum(len(v) >= 3 for v in by_day.values()) == 1
    add("three-in-a-day", "The only day with three entries",
        f'Only one UTC date appears three times in a set of {len(rows):,} NASA/JPL fireball reports. All three peaks fell on November 28, 2019.',
        "Count entries by the UTC date of peak brightness, including events without coordinates. "
        "This counts published sensor reports. Other meteors can go unreported.",
        "How many fireball peaks did NASA/JPL list on November 28, 2019, the busiest UTC day in the November 2026 capture?",
        str(len(group)), ["2", "3", "4", "5"],
        [event(r, coords(r) if r["lat"] else "Position unreported") for r in group])

    a, b = by_day["2010-03-08"]
    km = distance(point(a), point(b))
    add("distant-peaks", "Far apart on the map, close on the clock",
        f'Two fireballs peaked {duration(elapsed(a,b))} apart on March 8, 2010. NASA/JPL put their positions about {km:,.0f} km apart across Earth’s surface.',
        "Subtract the UTC times. For distance, use the shorter great-circle arc between the two published positions "
        "on a sphere of radius 6,371.0088 km. Ignore altitude. Each position belongs to a different fireball.",
        "Roughly how far apart on Earth’s surface were the two fireball positions reported on March 8, 2010?",
        f"{km:,.0f} km", ["130 km", "1,300 km", "6,500 km", f"{km:,.0f} km"],
        [event(a, coords(a)), event(b, coords(b))])

    north = max(located, key=lambda r: point(r)[0])
    pole = distance(point(north), (90, 0))
    assert north["date"].startswith("2007-10-12")
    add("north-pole", "A flash near the North Pole",
        f'On October 12, 2007, NASA/JPL recorded a fireball at {north["lat"]}° N. Its peak lay about {pole:.0f} km from the North Pole on the map.',
        f'Sort the {len(located):,} reports with coordinates by signed latitude. For the northernmost, subtract latitude '
        "from 90°, convert to radians and multiply by 6,371.0088 km. This surface distance ignores altitude.",
        "How far from the North Pole was the reported position of the October 12, 2007 fireball, measured along Earth’s surface?",
        f"{pole:.0f} km", ["17 km", f"{pole:.0f} km", "710 km", "1,670 km"],
        [event(north, coords(north)), evidence("Angular distance to pole", f"{90-point(north)[0]:g}°", day(north))])

    heights = sorted((r for r in rows if r["alt"] is not None), key=lambda r: float(r["alt"]))
    low, high = heights[0], heights[-1]
    spread = f'{float(high["alt"])-float(low["alt"]):g} km'
    add("height-gap", "How high does a fireball shine brightest?",
        f'Among {len(heights):,} NASA/JPL fireballs with a recorded altitude, peak brightness ranged from {low["alt"]} to {high["alt"]} km above the geoid, a spread of {spread}.',
        "Subtract the smallest reported peak altitude from the largest. Both use the geoid, a reference surface "
        "that approximates mean sea level. A peak altitude does not measure how low a fragment eventually travelled.",
        "What was the gap between the highest and lowest reported peak altitudes in the November 2026 Fireball Ledger capture?",
        spread, ["14 km", "45.25 km", spread, "104.5 km"],
        [event(r, r["alt"]+" km · "+coords(r)) for r in (high, low)])

    speeds = sorted((r for r in rows if r["vel"] is not None), key=lambda r: float(r["vel"]))
    fast = speeds[-1]
    assert fast["date"].startswith("2026-01-30")
    hourly = f'{float(fast["vel"])*3600:,.0f} km/h'
    add("speed", "One second at the fastest listed speed",
        f'NASA/JPL listed a speed of {fast["vel"]} km per second for a January 30, 2026 fireball. That works out to {hourly}.',
        f'Take the largest of {len(speeds):,} published speeds and multiply by 3,600 seconds per hour. '
        "This changes units only. It makes no assumption about the duration of the flight.",
        f'A January 2026 fireball had a reported speed of {fast["vel"]} km/s. What is that in kilometres per hour?',
        hourly, ["4,266 km/h", "25,596 km/h", hourly, "710,100 km/h"],
        [event(fast, fast["vel"]+" km/s · "+coords(fast)), evidence("Seconds per hour", "60 × 60 = 3,600", day(fast))])

    top, second = sorted(rows, key=lambda r: -float(r["impact-e"]))[:2]
    ratio = float(top["impact-e"])/float(second["impact-e"])
    assert top["date"].startswith("2013-02-15") and second["date"].startswith("2018-12-18")
    add("energy-gap", "A wide gap between first and second",
        f'Of {len(rows):,} NASA/JPL fireball reports, one from February 15, 2013 had an estimated impact energy {ratio:g} times as large as the runner-up’s.',
        "Rank the estimated impact energies and divide the two largest published values. NASA/JPL infers these "
        "estimates from radiated energy. The term describes atmospheric entry and does not establish a ground strike.",
        "How many times the second-largest fireball energy estimate was the largest in the November 2026 NASA/JPL capture?",
        f"{ratio:g} times", ["2 times", "4 times", f"{ratio:g} times", "18 times"],
        [event(r, r["impact-e"]+" kt estimated impact energy · "+coords(r)) for r in (top, second)])

    city_table = BASE + "canadian-fireball-distances/"
    nearest = {}
    for c in centres:
        here = c["lat"], c["lon"]
        nearest[c["id"]] = min(((distance(here, point(r)), r) for r in located), key=lambda pair: pair[0])
    capitals = sorted((c["id"] for c in centres if c.get("region")), key=lambda k: nearest[k][0])
    method = (f'For each city centre, take the shortest great-circle distance to any of the {len(located):,} '
              "reported peak positions, including those across borders or over water. Use Earth radius 6,371.0088 km "
              "and round to the nearest kilometre. These are positions at peak brightness. They do not identify landing sites.")
    def city(key):
        c = next(c for c in centres if c["id"] == key)
        km, r = nearest[key]
        return evidence(c["name"], f'{km:,.0f} km to the {r["date"]} UTC peak · centre {c["lat"]}°, {c["lon"]}°',
                        BASE + f'?near={key}&km={max(500,100*ceil(km/100))}#nearby')

    def credit():
        return evidence("City centres", "Nightfinder gazetteer, including GeoNames under CC BY 4.0", RAW+"centres.mjs")

    assert len(capitals) == 13 and capitals[0] == "whitehorse"
    km, r = nearest["whitehorse"]
    assert r["date"].startswith("2000-01-18")
    add("whitehorse", "The nearest reported peak among 13 capitals",
        f'Whitehorse was just {km:.0f} km from a 2000 fireball peak on the map, the closest match for any provincial or territorial capital in Fireball Ledger’s Nov. 2026 data.',
        method + " Rank the 13 resulting distances. The three smallest are shown here.",
        "Which Canadian provincial or territorial capital lay closest to a mapped peak in the November 2026 Fireball Ledger capture?",
        "Whitehorse", ["Victoria", "Regina", "Whitehorse", "Yellowknife"],
        [event(r, coords(r)), *[city(k) for k in capitals[:3]], credit()], city_table)

    regina, a = nearest["regina"]
    winnipeg, b = nearest["winnipeg"]
    assert a == b and a["date"].startswith("1993-10-31")
    add("prairies", "Two Prairie capitals share a nearest fireball",
        f'The same 1993 fireball was the closest mapped peak to Regina ({regina:.0f} km) and Winnipeg ({winnipeg:.0f} km) in Fireball Ledger’s November 2026 capture.',
        method + " Match the full UTC timestamps to identify the shared report.",
        "Which Prairie capitals share the same nearest recorded fireball in the November 2026 Fireball Ledger capture?",
        "Regina and Winnipeg", ["Edmonton and Regina", "Regina and Winnipeg", "Edmonton and Winnipeg", "All three capitals"],
        [event(a, coords(a)), city("regina"), city("winnipeg"), city("edmonton"), credit()], city_table)

    halifax, a = nearest["halifax"]
    pei, b = nearest["charlottetown"]
    assert a == b and a["date"].startswith("2018-11-15")
    add("maritimes", "A shared point off the Atlantic coast",
        f'One 2018 fireball was the nearest mapped peak to both Halifax ({halifax:.0f} km) and Charlottetown ({pei:.0f} km) in Fireball Ledger’s November 2026 capture.',
        method + " Match each city’s nearest report by its UTC timestamp.",
        "Which other Atlantic provincial capital shared Halifax’s nearest mapped fireball in the November 2026 Fireball Ledger capture?",
        "Charlottetown", ["Fredericton", "Charlottetown", "St. John’s", "None of them"],
        [event(a, coords(a)), city("halifax"), city("charlottetown"), city("fredericton"), city("st-johns"), credit()], city_table)
    return cards


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--checkout", type=Path)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()

    def read(path):
        if args.checkout:
            return subprocess.check_output(["git", "-C", args.checkout, "show", f"{REV}:web/{path}"]).decode()
        with urlopen(RAW + path, timeout=45) as response:
            return response.read().decode()

    centres = json.loads(read("centres.mjs").split("export const centres = ", 1)[1].strip().removesuffix(";"))
    payload = json.dumps(build(json.loads(read(CAPTURE)), centres), ensure_ascii=False, indent=2) + "\n"
    if args.check:
        if OUTPUT.read_text(encoding="utf-8") != payload:
            raise SystemExit("The saved fireball facts differ from the pinned sources.")
    else:
        OUTPUT.write_text(payload, encoding="utf-8")


if __name__ == "__main__":
    main()
