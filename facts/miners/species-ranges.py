"""Read matched ranges and population names in the endangered group."""
import json

from _bench_snapshot import generate
from _record_cards import collection


def mine(raw):
    rows = json.loads(raw)
    assert all(r[1] == "Endangered" for r in rows)
    cards, add = collection(
        "species-ranges", "Canadian species at risk", "Environment and Climate Change Canada · Schedule 1 and COSEWIC",
        "https://www.canada.ca/en/environment-climate-change/services/species-risk-public-registry/publications/canadian-wildlife-species-risk-2025.html",
        "Schedule 1 through September 30, 2026 · 2025 assessment ranges",
    )
    monarch, = [r for r in rows if r[0] == "Monarch"]
    places = monarch[8].split(", ")
    assert len(set(places)) == len(places) == 9 and monarch[9] == "Range of occurrence"
    add(
        "monarch", "saraatlas/?q=Monarch#matches", "A butterfly across nine provinces",
        "The monarch butterfly’s 2025 Canadian assessment range lists nine provinces, from British Columbia to Prince Edward Island.",
        "Count the provinces named in the matched range. A broad assessment range cannot confirm a sighting in any particular town.",
        "How many provinces appear in the monarch’s 2025 Canadian assessment range?",
        len(places), ["3", "6", "10"],
        [("Scientific name", monarch[3]), ("Listed range", monarch[8])],
    )
    whales = [r for r in rows if r[0] == "Blue Whale"]
    assert {r[4] for r in whales} == {"Atlantic population", "Pacific population"} and len(whales) == 2
    add(
        "blue", "saraatlas/?q=Blue+Whale#matches", "Why the blue whale appears twice",
        "Canada’s federal species list has separate endangered entries for the Atlantic and Pacific populations of the blue whale.",
        "Read the population field beside the shared scientific name. Counting legal entries can count one species more than once.",
        "Which two blue whale populations have separate endangered entries on Canada’s federal list?",
        "Atlantic and Pacific", ["Pacific and Arctic", "Atlantic and Arctic", "Northern and southern resident"],
        [(r[4], r[3] + " · " + r[1]) for r in whales],
    )
    cards[-1]["source"] = "https://laws-lois.justice.gc.ca/eng/acts/S-15.3/FullText.html"
    return cards


if __name__ == "__main__":
    generate("species-ranges", "saraatlas", "8897d83a02906f83cced3dc2a0ef328eb495bae8",
             "web/data/group-1.json", "219c9dc9a0f54ad29bb4d2ba48c94510f82e4e0832a4085e5f76b1dd2b687fab", mine)
