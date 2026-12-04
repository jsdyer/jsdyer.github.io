"""Reproduce the reviewed quakeecho edition and quiz answers."""

import json
from _bench_snapshot import generate
from _record_cards import collection


def mine(raw):
    data = json.loads(raw)
    rows = data["areas"]
    a, b = [
        next(r for r in rows if r["area"] == city + ", British Columbia, Canada")
        for city in ("Sechelt", "Vancouver")
    ]
    assert a["intensity"] > b["intensity"] and b == max(rows, key=lambda r: r["reports"])
    cards, add = collection(
        "felt",
        "Felt shaking",
        "US Geological Survey",
        data["areaSource"],
        "Did You Feel It? · " + data["coverage"] + " · saved " + data["retrieved"],
    )
    proof = [
        (r["city"], f"{r['reports']:,} responses · intensity {r['intensity']:.1f} · {r['distance']} km")
        for r in (a, b)
    ]
    add(
        "sechelt",
        "quakeecho/felt/",
        "More replies, weaker reported shaking",
        f"For the February 21, 2025 Sunshine Coast quake, Vancouver had over {b['reports']//a['reports']} times as many responses as Sechelt. Sechelt had the higher shaking intensity.",
        "Compare the two USGS community intensity scores and divide Vancouver responses by Sechelt responses. "
        "Participation is voluntary. The score describes local experiences of shaking, while magnitude describes the earthquake as a whole.",
        "Which community reported stronger shaking during the February 21, 2025 Sunshine Coast quake despite fewer replies than Vancouver?",
        a["city"],
        ["Walnut Grove", "Victoria", "Vancouver"],
        proof,
    )
    top = sorted(rows, key=lambda r: r["reports"], reverse=True)[:3]
    total = sum(r["reports"] for r in rows)
    add(
        "vancouver",
        "quakeecho/felt/",
        "Where the responses came from",
        f"Vancouver accounted for {b['reports']:,} of the {total:,} responses in the saved USGS area table for the February 21, 2025 Sunshine Coast earthquake.",
        "Sum the response column across the saved area rows. USGS also lists an event total that differs from this sum. "
        "The share describes these rows alone and cannot estimate the fraction of residents who felt shaking.",
        "About what share of responses in the saved Sunshine Coast earthquake area table came from Vancouver?",
        f"{100*b['reports']/total:.0f}%",
        ["4%", "14%", "74%"],
        [(r["area"], f"{r['reports']:,}") for r in top] + [("All area rows", f"{total:,}")],
    )
    return cards


if __name__ == "__main__":
    generate(
        "felt",
        "quakeecho",
        "cb0532fe008af28445a1b001ded56b89ff414a66",
        "web/data/edition.json",
        "ff939e75540fe7396b8e404bd2719b08e592808297b11849302d87444d2ceb6b",
        mine,
    )
