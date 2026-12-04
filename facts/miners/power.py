"""Reproduce the reviewed gridpulse edition and quiz answers."""

import json
from _bench_snapshot import generate
from _record_cards import collection


def mine(raw):
    data = json.loads(raw)
    rows = sorted(
        (v, day, hour)
        for day, hours in data["days"].items()
        for hour, v in enumerate(hours, 1)
        if v is not None
    )
    low, high = rows[0], rows[-1]
    assert low[1] == "2023-05-29" and high[1] == "2023-02-04"
    cards, add = collection(
        "power",
        "Electricity demand",
        "Nova Scotia Power",
        data["source"],
        "Hourly net in-province load · 2023 · checked " + data["checked_at"][:10],
    )
    path = "gridpulse/?series=ns&source=archive&date="
    proof = [(f"{d} · hour ending {h}", f"{v:,.2f} MW") for v, d, h in (low, high)]
    add(
        "range",
        path + high[1],
        "A February high and a May low",
        f"Nova Scotia’s highest reported hourly net load in 2023 was {high[0]/low[0]:.1f} times its lowest. The high fell on February 4 and the low on May 29.",
        f"Rank the {len(rows):,} populated hourly slots, skip blanks and divide the largest by the smallest. The operator labels each hour by its end. Megawatts measure power.",
        "In which month did Nova Scotia record its highest hourly net load of 2023?",
        "February",
        ["January", "July", "December"],
        proof,
    )
    n = sum(d == high[1] for _, d, _ in rows[-10:])
    assert n == 10
    add(
        "top-ten",
        path + high[1],
        "How concentrated were the peaks?",
        "Nova Scotia’s ten highest hourly net electricity demand readings of 2023 all fell on February 4.",
        "Sort populated hours by megawatts, keep ten and count the reporting dates. Several busy hours can fall on one day.",
        "How many of Nova Scotia’s ten highest reported hourly net loads in 2023 fell on February 4?",
        n,
        ["1", "3", "5"],
        [(f"{d} · hour ending {h}", f"{v:,.2f} MW") for v, d, h in rows[-1:-4:-1]]
        + [("Tenth highest", f"{rows[-10][0]:,.2f} MW"), ("Top ten on February 4", n)],
    )
    return cards


if __name__ == "__main__":
    generate(
        "power",
        "gridpulse",
        "aeb9a1dc147da51ae8db0c3f9de29a6611a8f1d1",
        "web/data/atlantic/ns-history-2023.json",
        "0250b5f683e211a84ce1bdf5382956faf62e2aa9d1a40f74686ca325f0a08d04",
        mine,
    )
