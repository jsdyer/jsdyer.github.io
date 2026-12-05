"""Reproduce three observing comparisons from the two-city M42 teaching example."""
import argparse
from datetime import datetime, timedelta
from hashlib import sha256
import json
from pathlib import Path

from _record_cards import collection

ROOT = Path(__file__).resolve().parents[2]
PATH = "connections/orion/"
DIGEST = "524d3898f9fb75c4c62f1ef6f99965b55871c93d9902fc385c9fbe75b15c19e1"


def view(step, mode="clock"):
    return f"{PATH}?step={step}&mode={mode}"


def mine(raw):
    if sha256(raw).hexdigest() != DIGEST:
        raise ValueError("Review changed observing sites, times, coordinates and results before updating DIGEST.")
    data = json.loads(raw)
    west, east = data["sites"]
    interval = timedelta(minutes=data["step"])
    if [s["name"] for s in (west, east)] != ["Langley", "Halifax"] or interval != timedelta(minutes=6):
        raise ValueError("Expected the six-minute Langley and Halifax series.")

    def utc(site, i):
        return datetime.fromisoformat(site["start"].replace("Z", "+00:00")) + i * interval

    def wall(site, i):
        return utc(site, i).replace(tzinfo=None) + timedelta(hours=site["offset"])

    def altitude(site, i):
        return site["points"][i][0]

    def highest(site):
        return max(range(len(site["points"])), key=lambda i: altitude(site, i))

    i = 10
    j = (utc(west, i) - utc(east, 0)) // interval
    assert wall(west, i) == wall(east, i) == datetime(2026, 12, 20, 19)
    assert utc(west, i) == utc(east, j) and wall(east, j).hour == 22
    low, high, early = altitude(west, i), altitude(east, j), altitude(east, i)
    assert [round(v, 1) for v in (low, high, early)] == [-2.2, 34.0, 8.0]
    cards, add = collection(
        "orion", "The Orion Nebula", "CoolCode calculation with Astronomy Engine",
        "https://github.com/jsdyer/jsdyer.github.io/blob/main/scripts/orion_samples.mjs",
        "December 20–21, 2026 · Six-minute geometric altitude samples at two city centres",
    )
    limits = "The model uses a level horizon and omits refraction, terrain and weather."
    add("instant", view(i, "instant"), "One instant on two coasts",
        f"At 7 pm in Langley, BC, on December 20, 2026, the Orion Nebula is {-low:.1f}° below the horizon. At that instant it is {high:.1f}° above the horizon in Halifax.",
        "Choose Same instant and 7 pm. Both dots show the centre of M42 at 02:00 UTC on December 21. " + limits,
        "When it is 7 pm in Langley on December 20, 2026, which city has the Orion Nebula’s centre above a level horizon?",
        "Halifax only", ["Langley only", "Both cities", "Neither city"],
        [("Langley · 7 pm", f"{-low:.1f}° below"), ("Halifax · 10 pm", f"{high:.1f}° above")])
    add("clock", view(i), "When both clocks say seven",
        f"At 7 pm local time on December 20, 2026, the Orion Nebula is {early:.1f}° above the horizon in Halifax and {-low:.1f}° below it in Langley, BC.",
        "Choose Same local time and 7 pm. Halifax reaches 7 pm three hours before Langley. "
        "The two cities differ in latitude and in longitude within their time zones. " + limits,
        "At 7 pm in each city on December 20, 2026, roughly how much higher is the Orion Nebula in Halifax than in Langley?",
        f"{early-low:.1f}°", ["2.2°", "34.0°", "36.2°"],
        [("Halifax · 23:00 UTC, Dec 20", f"+{early:.1f}°"),
         ("Langley · 02:00 UTC, Dec 21", f"−{-low:.1f}°"),
         ("Difference in altitude", f"{early-low:.1f}°")])
    a, b = highest(west), highest(east)
    assert (a,b) == (68,59)
    west_high, east_high = altitude(west,a), altitude(east,b)
    assert [round(v, 1) for v in (west_high,east_high)] == [35.5,40.0]
    add("peaks", view(b), "The higher arc",
        f"On December 20–21, 2026, the Orion Nebula reaches about {east_high:.1f}° above Halifax’s horizon and {west_high:.1f}° above Langley’s. Halifax is farther south.",
        "Find the highest sampled altitude at each city from 6 pm to 6 am local time. "
        "The exact peak can fall between samples. Select each time below to move the dots. " + limits,
        "How high does the Orion Nebula climb over Halifax on the night of December 20–21, 2026?",
        "About 40°", ["About 8°", "About 20°", "About 75°"],
        [(wall(site,k).strftime(site["name"] + " · Dec %d, %H:%M local"), f"{altitude(site,k):.1f}°")
         for site,k in ((east,b),(west,a))])
    for item,k in zip(cards[-1]["evidence"],(b,a)):
        item["url"] = "https://coolcode.ca/" + view(k)
    for row in cards:
        row["input"] = "https://coolcode.ca/" + PATH + "samples.json"
        assert len(row["fact"]) <= 160 and len(set(row["options"])) == 4
        row["options"].sort(key=lambda value:sha256((row["id"]+value).encode()).digest())
    return cards


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    rows = mine((ROOT / PATH / "samples.json").read_bytes())
    target = ROOT / "facts/data/orion.json"
    text = json.dumps(rows, ensure_ascii=False, indent=2) + "\n"
    if args.check:
        if target.read_text(encoding="utf-8") != text:
            raise SystemExit("The published Orion facts differ from the reviewed calculations.")
    else:
        target.write_text(text, encoding="utf-8")
    print(f"{len(rows)} findings in {target.name}")
