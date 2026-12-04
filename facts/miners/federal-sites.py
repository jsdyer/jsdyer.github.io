"""Reproduce the reviewed toxic-ground edition and quiz answers."""

import json
from _bench_snapshot import generate
from _record_cards import collection
from collections import Counter
import gzip


def mine(raw):
    rows = json.loads(gzip.decompress(raw))
    cards, add = collection(
        "federal-sites",
        "Federal site histories",
        "Treasury Board of Canada Secretariat",
        "https://open.canada.ca/data/en/dataset/1d42f7b9-1549-40aa-8ac6-0e0302ff2902",
        "Federal Contaminated Sites Inventory · Nova Scotia · December 4, 2026 edition",
    )
    local = [r for r in rows if r["place"] == "Lunenburg"]
    counts = Counter(r["status"] for r in local)
    assert set(counts) == {"Closed", "Active"}
    path = "toxic-ground/?region=NS&id=00012632#detail"
    add(
        "lunenburg",
        "spillledger/shared-places/?region=NS&place=Lunenburg",
        "A place name can include closed files",
        f"Of {len(local)} federal inventory sites labelled Lunenburg, Nova Scotia, on December 4, 2026, {counts['Closed']} had closed files and {counts['Active']} were active.",
        "Filter the Nova Scotia inventory to the exact place label and count site IDs by status. A shared place label cannot tie any site to a marine incident. File status alone cannot establish present conditions.",
        "How many federal inventory sites labelled Lunenburg were active in the December 4, 2026 edition?",
        counts["Active"],
        ["0", "29", "58"],
        [(k, f"{n} sites") for k, n in counts.items()],
    )
    cards[-1]["evidence"][0]["url"] = "https://coolcode.ca/toxic-ground/?region=NS&q=Lunenburg"
    years = sorted(y[0] for y in next(r for r in local if r["id"] == "00012632")["years"])
    add(
        "wharf",
        path,
        "Read the record back in time",
        f"The federal inventory file for Lunenburg’s Railway Wharf goes back to {years[0][:4]}–{years[0][-2:]}. The December 2026 edition lists {len(years)} fiscal entries.",
        "Open site 00012632 and sort its fiscal rows. The first listed year tells us how far the file goes back. It cannot date the start or identify the cause of contamination.",
        "What is the earliest fiscal year listed for Lunenburg’s Railway Wharf in the December 2026 inventory?",
        years[0][:4] + "–" + years[0][-2:],
        ["1993–94", "2015–16", "2021–22"],
        [("First entry", years[0]), ("Last entry", years[-1]), ("Fiscal entries", len(years))],
    )
    return cards


if __name__ == "__main__":
    generate(
        "federal-sites",
        "toxic-ground",
        "35923ceb1c9f764ba5b21625e9bf516592c15763",
        "data/NS.json.gz",
        "80b605c817db509babcf9f6f43aa3ca9d17a952b5caa47e7b80a1905b0250048",
        mine,
    )
