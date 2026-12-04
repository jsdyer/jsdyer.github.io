"""Summarize a single timestamped set of Canadian RIPE Atlas tests."""
import json

from _bench_snapshot import generate
from _record_cards import collection


def mine(raw):
    data = json.loads(raw)
    stamp = data["id"]
    assert stamp == "2026-12-04T1821Z"
    traces = [r for r in data["traces"] if r["eligible"]]
    flagged = sum(bool(r["left_country"]) for r in traces)
    gaps = sum(r["unanswered_hops"] > 0 for r in traces)
    assert len(traces) == 90 and flagged == 22 and gaps == 69 and all(r["reached"] for r in traces)
    path = "atlas-canada/#capture=" + stamp
    cards, add = collection(
        "internet-paths", "Canadian internet paths", "RIPE Atlas · CoolCode capture",
        "https://atlas.ripe.net/measurements/248668060/", "December 4, 2026 · 18:21 UTC · IPv4",
    )
    method = "Count each eligible traceroute once. Country labels come from IP geolocation and can be wrong. These selected tests cannot represent all Canadian traffic."
    add(
        "labels", path, "How often did another country appear?",
        "In a December 4, 2026 sample, 22 of 90 internet tests between Canadian endpoints showed at least one IP address labelled outside Canada.",
        method, "How many of the 90 Canadian traceroutes at 18:21 UTC had a foreign country label?",
        flagged, ["5", "69", "90"],
        [("Eligible tests", len(traces)), ("With a foreign label", flagged), ("Without a foreign label", len(traces)-flagged)],
    )
    cards[-1]["source"] = "https://coolcode.ca/" + path
    sample, = [r for r in traces if r["measurement"] == 248668060 and r["probe"] == 1010446]
    assert sample["countries"] == ["CA", "US", "JP", "US", "CA"] and sample["unanswered_hops"] == 5
    add(
        "gaps", path + "&measurement=248668060&probe=1010446", "A reply at the end of a broken line",
        "All 90 Canadian traceroutes in the December 4, 2026 sample reached their targets, even though 69 had at least one unanswered hop.",
        "Count traces with one or more unanswered hops. An intermediate router can forward traffic without replying to the test. Open the Mississauga example to see five gaps.",
        "Of the 90 Canadian tests at 18:21 UTC that reached their targets, how many had an unanswered hop?",
        gaps, ["0", "5", "22"],
        [("Reached target", len(traces)), ("Had a gap", gaps), ("Unanswered hops in the linked example", sample["unanswered_hops"])],
    )
    return cards


if __name__ == "__main__":
    generate("internet-paths", "atlas-canada", "6d086d81c49ecc6ebcbd83935a3c7c6772097043",
             "web/data/runs/2026-12-04T1821Z.json", "db6b744845a954f4dc806c2ade99cf70c3b160a96645ec118b52cf57d0e95a69", mine)
