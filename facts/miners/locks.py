"""Mine the Parks Canada Trent–Severn navigation chart as captured by Lock Profile.

From the hub root: python3 facts/miners/locks.py [--check]
Offline: python3 facts/miners/locks.py --snapshot /path/to/lockprofile/web/data/route.json --check
The pinned bytes, branch flags and combined flight rows are significant to the calculations.
"""
import argparse
from collections import Counter
from decimal import Decimal
from hashlib import sha256
from itertools import groupby
import json
from operator import itemgetter
from pathlib import Path
from urllib.request import urlopen


INPUT = ("https://raw.githubusercontent.com/jsdyer/lockprofile/"
         "3cbfc5ca171d1c343b1b128f88e1fcb9affb1dea/web/data/route.json")
DIGEST = "e5c97c059fa8d4044a759ef63b54bd539f047d14061eb4e5f53ec6d4ebf4311b"
DEST = Path(__file__).resolve().parents[1] / "data" / "locks.json"
BASE = "https://coolcode.ca/lockprofile/"
TABLE = BASE + "#records"


def station_url(row):
    return BASE + "?station=" + row["id"] + "#explorer"


def metres(value):
    return f"{value:.1f} m"


def km(value):
    return f"{value:.1f} km"


def station_evidence(row, *keys):
    fields = {"lift": "average lift", "km": "from Trenton", "length": "usable length",
              "width": "minimum width"}
    if row["kind"] == "railway":
        fields["lift"] = "vertical railway transfer"
        fields["length"] = "carriage length"
        fields["width"] = "carriage width"
    if row["kind"] == "flight":
        fields["lift"] = "combined average lift"
    label = f"{row['name']} ({row['number']})"
    values = [f"{km(row[key]) if key == 'km' else metres(row[key])} {fields[key]}" for key in keys]
    return {"label": label, "value": ", ".join(values), "url": station_url(row)}


def bridge_evidence(row):
    return {"label": row["name"], "value": f"{metres(row['clearance'])} clearance at km {row['km']:.1f}",
            "url": TABLE}


def unique(items, key, direction):
    extreme = direction(key(item) for item in items)
    picked = [item for item in items if key(item) == extreme]
    if len(picked) != 1:
        raise ValueError(f"Review tied extremum at {extreme}")
    return picked[0]


def mine(data):
    facts = []
    main = sorted((row for row in data["stops"] if not row["branch"]), key=itemgetter("km"))
    stations = {row["id"]: row for row in main}

    def add(slug, title, fact, method, question, answer, distractors, evidence):
        choices = [answer, *distractors]
        assert len(set(choices)) == len(choices) == 4 and 2 <= len(evidence) <= 6
        choices.sort(key=lambda choice: sha256((slug + choice).encode()).digest())
        facts.append({"id": "locks-" + slug, "topic": "Canal engineering", "title": title, "fact": fact,
                      "method": method, "question": question, "options": choices, "answer": answer,
                      "record": evidence[0]["url"], "source": data["source"], "publisher": "Parks Canada",
                      "evidence": evidence, "snapshot": f"Trent–Severn navigation chart · {data['source_modified']}",
                      "input": INPUT})

    def windows(size):
        return [main[start:start + size] for start in range(len(main) - size + 1)]

    def distance(group):
        return group[-1]["km"] - group[0]["km"]

    def total_lift(group):
        return sum(row["lift"] for row in group)

    def evidence(group, *keys):
        return [station_evidence(row, *keys) for row in group]

    first, second = longest = unique(windows(2), distance, max)
    add("longest-gap", f"A {km(distance(longest))} gap between stations",
        f"On the main Trent–Severn route, {first['name']} and {second['name']} are {km(distance(longest))} apart. "
        "That is the largest gap between consecutive station entries on the Parks Canada chart.",
        "Order main-route stations by distance from Trenton. Subtract each station’s kilometre mark from the next one and compare all adjacent pairs.",
        "Which consecutive Trent–Severn stations are farthest apart on the main route?",
        f"{first['name']} and {second['name']}",
        ["Gamebridge and Couchiching", "Couchiching and Swift Rapids", "Buckhorn and Bobcaygeon"],
        evidence(longest, "km"))

    closest = unique(windows(2), distance, min)
    add("closest-stations", "Two lock stations half a kilometre apart",
        f"{closest[0]['name']} and {closest[1]['name']} sit just {km(distance(closest))} apart, the shortest gap between consecutive main-route Trent–Severn station entries.",
        "Compare differences in charted kilometre marks for each adjacent main-route pair. Each two-lock flight occupies one chart row.",
        "How far apart are the Ashburnham and Peterborough stations on the Trent–Severn chart?",
        km(distance(closest)), ["0.8 km", "1.5 km", "2.3 km"], evidence(closest, "km"))

    five = unique(windows(5), distance, min)
    add("five-station-run", "Five stations in six kilometres",
        f"From {five[0]['name']} to {five[-1]['name']}, the Trent–Severn packs five consecutive station entries into {km(distance(five))}, its shortest main-route stretch containing five.",
        "Slide a window of five station rows along the main route. Subtract the first kilometre mark from the fifth in every window.",
        "How much of the Trent–Severn route do the five consecutive stations from Bolsover through Gamebridge span?",
        km(distance(five)), ["3.0 km", "12.0 km", "18.0 km"], evidence(five, "km"))

    flights = sorted((row for row in main if row["kind"] == "flight"), key=itemgetter("lift"), reverse=True)
    high, low = flights
    gap = high["lift"] - low["lift"]
    add("two-lock-flights", "A taller flight at Healey Falls",
        f"The combined average lift of {high['name']} Locks {high['number']} is {metres(high['lift'])}, "
        f"{metres(gap)} more than the {metres(low['lift'])} at {low['name']} Locks {low['number']}.",
        "Compare the two chart entries that each combine a pair of locks. Use each published flight measurement once.",
        "How much greater is the combined average lift at Healey Falls Locks 16/17 than at Ranney Falls Locks 11/12?",
        metres(gap), ["0.6 m", "3.3 m", "6.6 m"], evidence(flights, "lift"))

    reach = [row for row in main if row["name"] == "Healey Falls"]
    add("healey-three-locks", "Three locks at Healey Falls",
        f"Trent–Severn Lock 15 and the combined flight at Locks 16/17 stand {km(distance(reach))} apart. "
        f"Their published average lifts together total {metres(total_lift(reach))}.",
        "Add the separate row for Lock 15 to the single combined row for Locks 16/17. Subtract their distances from Trenton to get the spacing.",
        "What is the sum of the published average lifts for Lock 15 and the 16/17 flight at Healey Falls?",
        metres(total_lift(reach)), ["16.5 m", "29.7 m", "39.6 m"], evidence(reach, "km", "lift"))

    hydraulic = sorted((row for row in main if row["kind"] == "lift"), key=itemgetter("lift"), reverse=True)
    high, low = hydraulic
    gap = high["lift"] - low["lift"]
    assert high["length"] == low["length"]
    add("hydraulic-pair", "Equal length, different lifts",
        f"The Peterborough and Kirkfield hydraulic lift locks each list {metres(high['length'])} of usable length. "
        f"Peterborough’s {metres(high['lift'])} average lift exceeds Kirkfield’s {metres(low['lift'])} by {metres(gap)}.",
        "Select the two hydraulic lift-lock rows, compare usable lengths, and subtract the smaller average lift from the larger.",
        "Peterborough and Kirkfield have equally long chambers. By how much do their published average lifts differ?",
        metres(gap), ["0.4 m", "1.9 m", "7.3 m"], evidence(hydraulic, "length", "lift"))

    ordinary = sorted((row for row in main if row["kind"] == "lock"), key=itemgetter("lift"), reverse=True)
    highest = unique(ordinary, itemgetter("lift"), max)
    add("single-lock-lift", "Swift Rapids leads the conventional locks",
        f"At {metres(highest['lift'])}, {highest['name']} has the largest average lift among the {len(ordinary)} conventional single-lock entries on the main Trent–Severn route. "
        f"Next is {ordinary[1]['name']} at {metres(ordinary[1]['lift'])}.",
        "Rank main-route entries classed as conventional locks by average lift, excluding combined flights, hydraulic lift locks and the marine railway.",
        "Which conventional single lock on the main Trent–Severn route has the largest published average lift?",
        highest["name"], [row["name"] for row in ordinary[1:4]], evidence(ordinary[:3], "lift"))

    rise = unique(windows(3), total_lift, max)
    add("vertical-transfers", "A lock, another lock and a railway",
        f"At {rise[0]['name']}, {rise[1]['name']} and Big Chute, the listed vertical transfers total {metres(total_lift(rise))}. "
        "That is the largest sum for three consecutive main-route Trent–Severn station entries.",
        "Add the magnitudes of the listed lifts or railway transfer for each consecutive trio. This measures total vertical movement in either direction.",
        "How much vertical movement do Couchiching, Swift Rapids and the Big Chute Marine Railway add up to?",
        metres(total_lift(rise)), ["26.7 m", "32.0 m", "45.4 m"], evidence(rise, "lift"))

    lock_rows = [row for row in main if row["kind"] != "railway"]
    tall = unique(lock_rows, itemgetter("lift"), max)
    short = unique(lock_rows, itemgetter("lift"), min)
    factor = tall["lift"] / short["lift"]
    assert factor == int(factor)
    add("lift-ratio", "Eighteen Lovesick lifts fit into Peterborough’s",
        f"The chart gives {short['name']} an average lift of {metres(short['lift'])}. "
        f"At {metres(tall['lift'])}, Peterborough’s average lift is {factor:.0f} times as large, comparing the smallest and largest main-route lock entries.",
        "Find the smallest and largest reported average lifts among main-route lock entries, then divide the larger published value by the smaller.",
        "How many average lifts at Lovesick equal one at Peterborough using Parks Canada’s charted figures?",
        f"{factor:.0f}", ["9", "12", "24"], evidence([short, tall], "lift"))

    maxlen = max(row["length"] for row in lock_rows)
    tied = [row for row in lock_rows if row["length"] == maxlen]
    shortest = unique(lock_rows, itemgetter("length"), min)
    assert len(tied) == 2
    add("usable-length-range", "Two stations share the longest usable length",
        f"{tied[0]['name']} and {tied[1]['name']} both list {metres(maxlen)} of usable lock length. "
        f"That is {metres(maxlen - shortest['length'])} longer than {shortest['name']}, the shortest main-route Trent–Severn lock at {metres(shortest['length'])}.",
        "Compare usable lengths of every main-route lock row and retain both stations tied at the maximum. Subtract the minimum from the maximum.",
        "Which two main-route Trent–Severn locks are tied for the greatest usable length?",
        f"{tied[0]['name']} and {tied[1]['name']}", ["Trenton and Hastings", "Peterborough and Kirkfield", "Rosedale and Youngs Point"],
        evidence([*tied, shortest], "length"))

    runs = [list(group) for _, group in groupby(main, itemgetter("length"))]
    run = unique(runs, len, max)
    next_row = main[main.index(run[-1]) + 1]
    add("chamber-length-run", "A chamber length that holds through Hastings",
        f"From {run[0]['name']} through {run[-1]['name']}, {len(run)} successive main-route station entries list the same {metres(run[0]['length'])} usable length. "
        f"The next entry, {next_row['name']}, lists {metres(next_row['length'])}.",
        "Group consecutive main-route rows with equal usable length and take the longest run. Count each combined flight once.",
        "Starting at Trenton, how many consecutive station entries have a usable length of 46.9 metres?",
        str(len(run)), ["8", "12", "18"], evidence([run[0], run[-1], next_row], "length", "km"))

    widths = Counter(row["width"] for row in main)
    width, count = widths.most_common(1)[0]
    exceptions = [row for row in main if row["width"] != width]
    add("common-width", "Three exceptions to the usual width",
        f"On the Trent–Severn main route, {count} of {len(main)} station entries list a width of {metres(width)}. "
        "Kirkfield Lift Lock, the Big Chute railway carriage and Port Severn are the three exceptions.",
        "Count the published minimum width in each main-route row, including the railway carriage. Retain every exception to the most common width.",
        "What width appears in 38 of the 41 main-route Trent–Severn station entries?",
        metres(width), [metres(row["width"]) for row in exceptions],
        evidence([stations["1"], *exceptions], "width"))

    half = (main[0]["km"] + main[-1]["km"]) / 2
    middle = unique(main, lambda row: abs(row["km"] - half), min)
    add("midpoint", "Buckhorn sits near the station-to-station midpoint",
        f"The halfway mark between the charted positions of Trenton and Port Severn stations is {km(half)} from Trenton. "
        f"{middle['name']}, at {km(middle['km'])}, is the closest main-route station.",
        "Average the first and last station kilometre marks, then pick the main-route station with the smallest absolute difference from that midpoint.",
        "Which main-route Trent–Severn station sits closest to halfway between the Trenton and Port Severn station markers?",
        middle["name"], ["Bobcaygeon", "Burleigh Falls", "Lakefield"], evidence([middle, main[0], main[-1]], "km"))

    bridges = [row for row in data["bridges"] if row["clearance"] is not None]
    main_bridges = [row for row in bridges if not row["branch"]]
    branch_bridges = [row for row in bridges if row["branch"]]
    bmin = min(row["clearance"] for row in branch_bridges)
    mmin = min(row["clearance"] for row in main_bridges)
    branch_ties = [row for row in branch_bridges if row["clearance"] == bmin]
    main_ties = [row for row in main_bridges if row["clearance"] == mmin]
    assert len(branch_ties) == 2
    add("branch-clearance", "The Port Perry branch has the lower charted clearance",
        f"The lowest numeric bridge clearance listed for normal navigation-season water levels is {metres(bmin)} on the Port Perry branch, shared by Rainbow Foot Bridge and Scugog Bridge (Hwy. 7). "
        f"That is {metres(mmin-bmin)} below the main-route minimum of {metres(mmin)}.",
        f"Compare the minimum of the {len(branch_bridges)} numeric branch entries with the minimum of the {len(main_bridges)} numeric main-route entries. Bridges without numeric clearance are excluded.",
        "By how much does the lowest listed Port Perry branch clearance fall below the lowest numeric main-route clearance?",
        metres(mmin-bmin), ["0.7 m", "1.8 m", "4.5 m"],
        [bridge_evidence(row) for row in [*branch_ties, main_ties[0]]])

    top = unique(main_bridges, itemgetter("clearance"), max)
    runner_height = max(row["clearance"] for row in main_bridges if row != top)
    runners = [row for row in main_bridges if row["clearance"] == runner_height]
    add("highest-bridge-clearance", "The bridge at km 1.4 stands apart",
        f"Parks Canada lists {metres(top['clearance'])} of clearance at normal navigation-season water levels for the {top['name']} at km {top['km']:.1f}. "
        f"It is {metres(top['clearance'] - runner_height)} above the next-highest numeric main-route clearance, shared by two bridges.",
        "Rank all main-route bridges with published numeric clearances and subtract the second-highest distinct value from the highest.",
        "What clearance does the main-route C.P.R. Bridge at km 1.4 have at normal navigation-season water levels?",
        metres(top["clearance"]), ["6.7 m", "8.5 m", "9.4 m"],
        [bridge_evidence(row) for row in [top, *runners]])

    location = stations["34"]
    same_km = sorted((row for row in main_bridges if row["km"] == location["km"]), key=itemgetter("clearance"))
    footbridge, roadbridge = same_km
    gap = roadbridge["clearance"] - footbridge["clearance"]
    add("fenelon-crossings", "Two bridges, one kilometre mark",
        f"At Fenelon Falls station’s km {location['km']:.1f}, Parks Canada lists the {footbridge['name']} at {metres(footbridge['clearance'])} clearance "
        f"and {roadbridge['name']} at {metres(roadbridge['clearance'])}. Their normal navigation-season clearances differ by {metres(gap)}.",
        "Match main-route bridge rows to Lock 34 by their published distance from Trenton, then subtract their clearances.",
        "At Fenelon Falls, how much do the listed clearances of the two bridges at km 247.2 differ?",
        metres(gap), ["0.2 m", "1.0 m", "1.5 m"],
        [bridge_evidence(footbridge), bridge_evidence(roadbridge), station_evidence(location, "km")])
    return facts


def run():
    args = argparse.ArgumentParser(description=__doc__)
    args.add_argument("--snapshot", type=Path)
    args.add_argument("--check", action="store_true")
    options = args.parse_args()
    if options.snapshot:
        raw = options.snapshot.read_bytes()
    else:
        with urlopen(INPUT, timeout=30) as response:
            raw = response.read()
    if sha256(raw).hexdigest() != DIGEST:
        raise SystemExit("Snapshot differs from the pinned edition.")
    records = mine(json.loads(raw, parse_float=Decimal))
    result = json.dumps(records, indent=2, ensure_ascii=False) + "\n"
    if options.check:
        if DEST.read_text(encoding="utf-8") != result:
            raise SystemExit("Generated collection differs.")
    else:
        DEST.write_text(result, encoding="utf-8")
    print(f"{len(records)} Trent–Severn facts")


if __name__ == "__main__":
    run()
