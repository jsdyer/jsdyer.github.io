"""Reproduce the reviewed lastrefill edition and quiz answers."""

import json
from _bench_snapshot import generate
from _record_cards import collection
from collections import Counter


def mine(raw):
    data = json.loads(raw)
    rows = data["facilities"]
    cards, add = collection(
        "fountains",
        "Drinking fountains",
        "City of Toronto",
        "https://open.toronto.ca/dataset/parks-drinking-fountains/",
        "Last Refill · mapped Toronto parks drinking fountains · "
        + data["retrieved"]
        + ". Contains information licensed under the Open Government Licence – Toronto.",
    )
    path = "lastrefill/?city=toronto"
    addresses = Counter(" ".join(r["location"].split()) for r in rows if r["location"].strip())
    address, n = addresses.most_common(1)[0]
    add(
        "address",
        path,
        "One address can hide many fountains",
        f"The December 4, 2026 Toronto parks map lists {n} drinking fountains at the same address, {address}.",
        "Group mapped fountain records by address after trimming and collapsing spaces. The three most frequent address labels are shown. "
        "One park address can cover several locations. Check current conditions before visiting.",
        f"How many mapped drinking fountain records shared the Toronto address {address} on December 4, 2026?",
        n,
        ["2", "7", "13"],
        addresses.most_common(3),
    )
    status = Counter(r["note"].split(" · ")[0] for r in rows)
    assert all(r["season"] == "Seasonal" for r in rows)
    add(
        "december",
        path,
        "What does seasonal mean in December?",
        f"All {len(rows)} mapped Toronto parks fountains carried a seasonal label on December 4, 2026. The city marked {status['Marked open']} open that day.",
        f"Group the mapped entries by saved status. Last Refill excluded {data['excluded']} source rows. "
        "Season and reported status are separate fields. This snapshot cannot confirm that a tap worked or is open today.",
        "How many mapped Toronto parks drinking fountains were marked open in the December 4, 2026 snapshot?",
        status["Marked open"],
        ["0", "2", "643"],
        status.items(),
    )
    return cards


if __name__ == "__main__":
    generate(
        "fountains",
        "lastrefill",
        "70afb8e2730a763419bc06ba6dcd3df10215ee20",
        "web/toronto.json",
        "6c3fea467d588eee7b3138116c08d0bbfb042ace47be104ad9f3d4e47ecb07aa",
        mine,
    )
