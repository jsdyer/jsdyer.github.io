"""Reproduce the reviewed borderpulse edition and quiz answers."""

import json
from _bench_snapshot import generate
from _record_cards import collection
from statistics import median


def mine(raw):
    data = json.loads(raw)
    days = [
        [
            r
            for r in data
            if r["crossing"] == "peace-arch"
            and r["series"] == "Current report"
            and r["local_time"].startswith("2026-11-" + day)
        ]
        for day in ("26", "27")
    ]
    assert all(len(day) == 48 and all(r["status"] == "numeric" for r in day) for day in days)
    cards, add = collection(
        "border-waits",
        "Border waits",
        "Canada Border Services Agency",
        days[0][0]["source_url"],
        "Border Pulse · Peace Arch (Douglas), November 26–27, 2026",
    )
    path = "borderpulse/?crossing=peace-arch&day=2026-11-26&compare=2026-11-27"
    peaks = [max(day, key=lambda r: r["lower"]) for day in days]
    medians = [median(r["lower"] for r in day) for day in days]
    assert medians == [5, 5] and [p["lower"] for p in peaks] == [80, 40]
    proof = [
        (p["local_time"], f"Peak {p['lower']} min · daily median {m:g} min") for p, m in zip(peaks, medians)
    ]
    note = (
        "Use the date and clock printed by CBSA. Each day has 48 numeric traveller estimates for entry into Canada. "
        "Each report counts once, regardless of how many travellers arrived."
    )
    add(
        "peace-arch",
        path,
        "Two similar days until you look at the peaks",
        "At Peace Arch, the median posted wait was five minutes on both November 26 and 27, 2026. The highest estimates were 80 and 40 minutes.",
        "Sort each day’s waits. Average the middle pair for the median and take the largest for the peak. "
        + note,
        "What was the highest posted traveller wait at Peace Arch on November 26, 2026?",
        f"{peaks[0]['lower']} minutes",
        ["5 minutes", "40 minutes", "60 minutes"],
        proof,
    )
    counts = [sum(r["lower"] == 5 for r in day) for day in days]
    add(
        "five",
        path,
        "The most familiar sign at the crossing",
        f"Exactly five minutes appeared in {sum(counts)} of 96 saved Peace Arch traveller wait reports on November 26–27, 2026.",
        "Count reports that give exactly five minutes. Neither day has a report with only a range. " + note,
        "How many of the 96 Peace Arch traveller reports on November 26–27, 2026 gave exactly five minutes?",
        sum(counts),
        ["48", "60", "91"],
        [(f"November {26+i}", f"{n} of 48") for i, n in enumerate(counts)],
    )
    return cards


if __name__ == "__main__":
    generate(
        "border-waits",
        "borderpulse",
        "d57665d0603dc5120ae758542c985c11caa4fa26",
        "data/observations.json",
        "2d096ae59d81567f473d438467b828d50a57a4e533881667002cd2636c0a2366",
        mine,
    )
