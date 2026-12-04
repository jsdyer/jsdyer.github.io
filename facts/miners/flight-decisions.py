"""Reproduce the reviewed sameflight edition and quiz answers."""

import json
from _bench_snapshot import generate
from _record_cards import collection
from collections import Counter
from datetime import date
import gzip


def mine(raw):
    data = json.loads(gzip.decompress(raw))
    r = next(x for x in data["departures"] if x["key"] == "F8-F81100-2024-01-27-YUL-FLL")
    assert all(len(c["items"]) == 1 for c in r["cases"])
    counts = Counter(c["items"][0]["statement"] for c in r["cases"])
    n = counts["Order to compensate for inconvenience"]
    assert n + counts["Dismissed"] == len(r["cases"])
    path = "sameflight/departures/f81100-2024-01-27/"
    cards, add = collection(
        "flight-decisions",
        "Air passenger decisions",
        "Canadian Transportation Agency",
        "https://portail-portal.otc-cta.gc.ca/en/listing-8514-decisions?flightNumber=F81100&flightDate=2024-01-27",
        "Same Flight · export ending September 30, 2026 · saved " + data["retrieved"],
    )
    add(
        "outcomes",
        path,
        "One departure, different decisions",
        f"For Flair’s January 27, 2024 flight F81100 from Montréal to Fort Lauderdale, the agency recorded {n} orders to compensate for inconvenience and {counts['Dismissed']} dismissals.",
        "Count distinct case IDs for the same carrier, flight, date and airport pair. Each has one listed outcome here. "
        "The summaries do not establish identical passenger circumstances or confirm payment.",
        "How many cases tied to the January 27, 2024 Montréal departure of F81100 resulted in orders to compensate for inconvenience?",
        n,
        ["4", "13", "26"],
        list(counts.items()),
    )
    gap = (date.fromisoformat(r["last"]) - date.fromisoformat(r["first"])).days
    add(
        "span",
        path,
        "How long can one flight keep appearing?",
        f"Decisions for the January 27, 2024 Montréal departure of F81100 span {gap} days in the Canadian Transportation Agency archive.",
        "Subtract the earliest listed decision completion date from the latest for this departure. The archive does not give a filing date for each case here.",
        "How far apart were the first and last listed decisions for the January 27, 2024 Montréal departure of F81100?",
        f"{gap} days",
        ["28 days", "147 days", "365 days"],
        [("First decision", r["first"]), ("Last decision", r["last"])],
    )
    return cards


if __name__ == "__main__":
    generate(
        "flight-decisions",
        "sameflight",
        "2ed2a6d8050ee9fca1479d17b5e74b29a255269a",
        "web/archive.json.gz",
        "ffa5fb49ba8708626f98e0463ba59ab6d9598495ff0f3d1721dd98da7ff0b83c",
        mine,
    )
