"""Reproduce the reviewed spillledger edition and quiz answers."""

import json
from _bench_snapshot import generate
from _record_cards import collection
from collections import Counter


def mine(raw):
    data = json.loads(raw)
    rows = data["records"]
    cards, add = collection(
        "marine-claims",
        "Marine pollution claims",
        "Ship-source Oil Pollution Fund",
        data["source"],
        "2023–24 annual report · general-process incidents only · checked " + data["retrieved"],
    )
    n = sum(r["description"][-1] == "No spill" for r in rows)
    primo = next(r for r in rows if r["name"] == "Primo")
    assert primo["description"][-1] == "No spill"
    add(
        "prevention",
        "spillledger/records/incidents/primo-2021-02-08-lunenburg-nova-scotia/",
        "Why a spill ledger includes cases without spills",
        f"The Ship-source Oil Pollution Fund describes {n} of {len(rows)} general-process incidents in its 2023–24 report as “No spill”. One involved Primo in Lunenburg.",
        "Count the exact description “No spill” once per incident. The Fund can cover preventive action. Incidents may predate the report year and the table omits streamlined claims.",
        "How many of the Fund’s 121 general-process incidents in the 2023–24 report say “No spill”?",
        n,
        ["0", "12", "83"],
        [
            ("General-process incidents", len(rows)),
            ("Described as “No spill”", n),
            ("Primo · report page 66", primo["date"] + " · " + primo["description"][-1]),
        ],
    )
    counts = Counter(len(r["claims"]) for r in rows)
    total = sum(n * k for k, n in counts.items())
    add(
        "claims",
        "spillledger/records/incidents/farley-mowat-2015-06-24-shelburne-nova-scotia/",
        "Why the claim count is larger",
        f"The Ship-source Oil Pollution Fund’s 2023–24 general-process table lists {total} claim rows for {len(rows)} incidents. One incident has three claims.",
        "Group claim rows by incident. For example, Farley Mowat has two claims. Count the shared recovery entry only once when inspecting that incident.",
        "How many incidents had multiple claim rows in the Fund’s 2023–24 general-process table?",
        len(rows) - counts[1],
        ["1", "6", "12"],
        [
            (
                f"{k} claim" + ("s" if k != 1 else "") + " per incident",
                f"{n} incident" + ("s" if n != 1 else ""),
            )
            for k, n in sorted(counts.items())
        ],
    )
    return cards


if __name__ == "__main__":
    generate(
        "marine-claims",
        "spillledger",
        "c0f2f307acb7e7149b27a32143608d9d44d2c2c6",
        "web/data/edition.json",
        "9b24e4c70f243124c214e1f25458ea73985aa223018ea9f641485ef4d7389ee7",
        mine,
    )
