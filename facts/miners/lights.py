"""Rebuild coastal-light facts: python3 facts/miners/lights.py [--checkout /path/to/lightkeeper] [--check]."""
import argparse
import json
import math
from pathlib import Path
import subprocess
from urllib.parse import quote
from urllib.request import urlopen

REV = "f5522f40c751fb3ef59d4931bccf35c336f2f6b1"
FILE = "web/data/lights.json"
INPUT = f"https://raw.githubusercontent.com/jsdyer/lightkeeper/{REV}/{FILE}"
OUTPUT = Path(__file__).resolve().parents[1] / "data" / "lights.json"


def link(row):
    key = row["id"].replace(".", "-d-")
    return f"https://coolcode.ca/lightkeeper/records/{key}/"


def item(label, value, row):
    return {"label": label, "value": value, "url": link(row)}


def build(data):
    groups = data["sections"]
    lights = {row["id"]: row for row in data["lights"]}
    facts = []

    def add(key, row, title, text, method, question, answer, options, evidence):
        section = groups[row["section"]]
        facts.append({
            "id": "lights-" + key, "topic": "Coastal lights", "title": title, "fact": text,
            "method": method, "question": question, "options": options, "answer": answer,
            "record": link(row), "source": section["url"] + "#:~:text=" + quote(row["name"], safe=""),
            "publisher": "Canadian Coast Guard", "evidence": evidence,
            "snapshot": f'Lightkeeper · {data["retrieved"]} · section corrected {section["correction"]}',
            "input": INPUT,
        })

    rankings = [
        ("pac66", "height"), ("nl100", "height"), ("atl327", "range"),
        ("nl211", "range"), ("atl11691", "period"),
    ]
    measures = {
        "height": ("highest focal height", "m"),
        "range": ("longest nominal range", "nautical miles"),
        "period": ("longest signal cycle", "s"),
    }
    for code, field in rankings:
        area = groups[code]["area"]
        metric, unit = measures[field]
        ordered = sorted((r for r in lights.values() if r["section"] == code and r[field] is not None),
                         key=lambda r: (-r[field], r["number"]))
        winner = ordered[0]
        if winner[field] == ordered[1][field]:
            continue
        # Distinct named alternatives are genuine entries with a published measurement.
        candidates = []
        for row in ordered:
            if row["name"] not in [c["name"] for c in candidates]:
                candidates.append(row)
            if len(candidates) == 4:
                break
        if len(candidates) < 4:
            continue
        name = winner["name"]
        amount = f'{winner[field]:g} {unit}'
        add(f"{code}-{field}", winner, f"{name} leads its section at {amount}",
            f'In the Coast Guard’s {area} section, {name} has the {metric} among the {len(ordered):,} '
            f'Lightkeeper entries with a numeric value for that measurement: {amount}.',
            f'Rank the recorded values for the {area} section, highest first. Entries without this measurement are excluded.',
            f'Which light has the {metric} among the measured entries in the {area} section?',
            name, [r["name"] for r in candidates],
            [item(r["name"], f'{r[field]:g} {unit}', r) for r in candidates])

    for key, short_name, decoys in [
        ("atl-1515.2", "Cap-de-Rabast", ["7.8%", "23.4%", "78%"]),
        ("nl-1", "Cape Race", ["7.5%", "25%", "75%"]),
        ("nl-227", "Amour Point", ["5%", "20%", "50%"]),
    ]:
        row = lights[key]
        durations = row["durations"]
        cycle = row["period"]
        assert math.isclose(sum(durations), cycle)
        on = sum(durations[::2])
        percent = f"{100 * on / cycle:.2f}".rstrip("0").rstrip(".") + "%"
        answer = percent
        add(f"{key.replace('.', '-')}-lit-share", row, f"The light at {short_name} is lit for {percent} of its cycle",
            f'At {short_name}, the listed signal is lit for {on:g} seconds in each {cycle:g}-second cycle. '
            f'That works out to {percent} of the cycle.',
            'Add the durations of the lit intervals in the published sequence, divide by the full cycle and multiply by 100. Round to two decimal places when needed.',
            f'For what share of its published cycle is the light at {short_name} lit?', answer, [answer, *decoys],
            [item("Lit intervals", " + ".join(f"{v:g} s" for v in durations[::2]), row),
             item("Dark intervals", " + ".join(f"{v:g} s" for v in durations[1::2]), row),
             item("Complete cycle", f"{cycle:g} s", row)])

    upper, lower = lights["nl-233"], lights["nl-234"]
    difference = upper["height"] - lower["height"]
    assert upper["durations"] == lower["durations"]
    answer = f"{difference:g} m"
    add("belle-isle", upper, "Two lights at Belle Isle share a rhythm at very different heights",
        f'The upper and lower lights at the south end of Belle Isle both flash for {upper["durations"][0]:g} second in '
        f'each {upper["period"]:g}-second cycle. Their listed focal heights differ by {answer}.',
        'Compare the complete interval sequences, then subtract the lower focal height from the upper one. Focal height measures the elevation of the light.',
        'The two south-end Belle Isle lights have the same rhythm. How far apart are their published focal heights?',
        answer, ["20 m", "49.7 m", answer, "137.1 m"],
        [item(r["name"], f'{r["height"]:g} m focal height', r) for r in [upper, lower]])

    point, wharf = lights["atl-487"], lights["atl-486"]
    assert all(len(r["durations"]) == 2 for r in [point, wharf])
    repeats = [int(60 / r["period"]) for r in [point, wharf]]
    assert all(repeats[i] * r["period"] == 60 for i, r in enumerate([point, wharf]))
    answer = f'{repeats[1]} flashes'
    add("peggys-cove", wharf, "The wharf flashes more often than Peggy’s Point",
        f'One minute contains {repeats[1]} full cycles at Peggy’s Cove Wharf and {repeats[0]} at Peggy’s Point. Each cycle has one flash.',
        'Divide 60 seconds by each listed period. Count one flash per completed cycle.',
        'How many flashes does the published Peggy’s Cove Wharf signal make in one minute of complete cycles?',
        answer, [f"{n} flashes" for n in [5, 12, repeats[1], 30]],
        [item(r["name"], f'{r["period"]:g} s per cycle', r) for r in [wharf, point]])
    return facts


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--checkout", type=Path)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    if args.checkout:
        raw = subprocess.check_output(["git", "-C", args.checkout, "show", f"{REV}:{FILE}"])
    else:
        with urlopen(INPUT, timeout=45) as response:
            raw = response.read()
    result = json.dumps(build(json.loads(raw)), ensure_ascii=False, indent=2) + "\n"
    if args.check:
        if OUTPUT.read_text() != result:
            raise SystemExit("The saved coastal-light facts differ from the pinned source.")
    else:
        OUTPUT.write_text(result)
