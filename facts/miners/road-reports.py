"""Reproduce the reviewed roadpulse edition and quiz answers."""

import json
from _bench_snapshot import generate
from _record_cards import collection
from collections import Counter


def mine(raw):
    data = json.loads(raw)
    rows = data["events"]
    cards, add = collection(
        "road-reports",
        "Road reports",
        data["publisher"],
        data["source"],
        "Road Pulse · Manitoba 511 · " + data["capturedAt"] + " · OpenMB Information and Data Use Licence",
    )
    path = "roadpulse/manitoba/"
    shapes = Counter(r["geography"]["type"] for r in rows)
    note = "Use the saved file for these historical counts. The live map changes and should be checked against provincial travel information."
    add(
        "shapes",
        path,
        "Some reports cover a stretch of road",
        f"At 21:30 UTC on December 4, 2026, Road Pulse drew {shapes['LineString']} of {len(rows)} Manitoba 511 reports as lines and the rest as points.",
        "Count each event once by map shape after Road Pulse combines matching point and line entries. A line can have many vertices. "
        + note,
        "How many Manitoba reports did Road Pulse draw as lines at 21:30 UTC on December 4, 2026?",
        shapes["LineString"],
        ["16", "62", "95"],
        [("Point", shapes["Point"]), ("Line", shapes["LineString"])],
    )
    closures = [r for r in rows if r["event_type"] == "CLOSURES"]
    reasons = Counter(t for r in closures for t in r["event_subtypes"])
    assert reasons["Flooding"] == 4
    add(
        "flooding",
        path,
        "A closer look at closure labels",
        f"Manitoba 511 listed flooding on {reasons['Flooding']} of {len(closures)} closure reports in Road Pulse’s December 4, 2026 snapshot at 21:30 UTC.",
        "Select the closures category first and count its subtype labels. A report can describe an ongoing condition. "
        + note,
        "Which subtype appeared on four Manitoba 511 closure reports at 21:30 UTC on December 4, 2026?",
        "Flooding",
        ["Bridge Construction", "Caution", "Snow"],
        reasons.items(),
    )
    return cards


if __name__ == "__main__":
    generate(
        "road-reports",
        "roadpulse",
        "093c7c74e8cccbe196abdf2cbe5f6cfa070d0b31",
        "web/data/mb/20261204T213027Z-ce9473e5.json",
        "a94c0d254bf2c99155b4390853422ec1aa9d7fd18ed28b1578a8d7b5288d75ce",
        mine,
    )
