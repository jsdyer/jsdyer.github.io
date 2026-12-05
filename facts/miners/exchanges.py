"""Reproduce the patch panel facts from the same reviewed IX Ledger edition."""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path

from _record_cards import collection

ROOT = Path(__file__).resolve().parents[1]
REV = "0b6216750094192f61bb1ea06c1378ae417e99a6"
DAY = "2026-12-01"
DIGEST = "16e80e648d58f2f3af97e9bd2180a3464d15880ac7d11ee09b58c2c01681aa90"
INPUT = f"https://raw.githubusercontent.com/jsdyer/ix-ledger/{REV}/web/data/{DAY}.json"
SOURCE = "https://data.caida.org/datasets/peeringdb-v2/2026/12/peeringdb_2_dump_2026_12_01.json"


def record(exchange, query=""):
    return f"ix-ledger/?exchange={exchange}&from={DAY}&to={DAY}" + (f"&query={query}" if query else "")


def mine(raw):
    if hashlib.sha256(raw).hexdigest() != DIGEST:
        raise ValueError(f"Check the pinned edition against {INPUT}")
    sites = json.loads(raw)
    members = {x["id"]: {m[0]: m[1] for m in x["members"]} for x in sites}
    assert len(members) == len(sites)
    assert all(len(members[x["id"]]) == len(x["members"]) for x in sites)
    counts = Counter(asn for group in members.values() for asn in group)
    assert counts.most_common(1) == [(6939, 16)]
    assert members[906][6939] == "Hurricane Electric"
    cards, add = collection("exchanges", "Canadian internet exchanges", "PeeringDB via CAIDA",
                            SOURCE, "December 1, 2026 · CAIDA UCSD PeeringDB Dataset")

    def pair(key, left, right, title, fact, question, choices):
        a, b = members[left], members[right]
        names = {x["id"]: x["name"] for x in sites}
        both = len(a.keys() & b.keys())
        add(key, record(left), title, fact,
            "Match autonomous system numbers (ASNs) in both lists. Count each number once, even if it has several interfaces. "
            "A match tells us the same number was listed in two places. It says nothing about the path packets took.",
            question, both, choices,
            [(names[left], len(a)), (names[right], len(b)), ("Listed at both", both),
             ("Distinct across the pair", len(a.keys() | b.keys()))])
        proof = cards[-1]["evidence"]
        for item, site in zip(proof, [left, right]):
            item["url"] = "https://coolcode.ca/" + record(site)
        proof[2]["url"] = f"https://coolcode.ca/facts/try/exchanges/?a={left}&b={right}"

    assert members[863].keys() & members[906].keys() == {5645, 6509, 6939, 11260}
    pair("coasts", 863, 906, "Four names on both coasts",
         "TekSavvy, CANARIE, Hurricane Electric and Eastlink each appeared at both Vancouver’s VANIX and CANIX Halifax in PeeringDB on December 1, 2026.",
         "How many network numbers appeared at both VANIX and CANIX Halifax on December 1, 2026?", ["1", "8", "16"])
    assert len(members[24].keys() & members[4059].keys()) == 9
    pair("toronto", 24, 4059, "Two large exchanges in the same city",
         "Toronto’s TorIX listed 234 network numbers and ONIX listed 172 in PeeringDB on December 1, 2026. Just nine numbers appeared on both lists.",
         "How many network numbers did Toronto’s TorIX and ONIX listings have in common on December 1, 2026?", ["86", "121", "172"])
    assert len(members[906].keys() & members[2070].keys()) == 5 and len(members[2070]) == 10
    pair("maritime", 2070, 906, "Half of Moncton’s list also appears in Halifax",
         "Five of the ten network numbers at CANIX Moncton also appeared at CANIX Halifax in PeeringDB on December 1, 2026.",
         "How many of CANIX Moncton’s ten network numbers also appeared at CANIX Halifax on December 1, 2026?", ["2", "10", "16"])
    assert (sum(counts.values()), len(counts), len(sites)) == (935, 641, 28)
    single = sum(n == 1 for n in counts.values())
    add("country", record(24), "Why the exchange totals add up to more than the network count",
        "PeeringDB listed 935 memberships across 28 Canadian exchanges on December 1, 2026. Counting each network number just once leaves 641.",
        "Count each exchange and autonomous system number (ASN) pair once, then count distinct ASNs in the Canadian extract. One organization can use several ASNs.",
        "How many distinct network numbers were listed across the Canadian exchanges on December 1, 2026?",
        len(counts), ["154", "487", "935"], [("Exchange records", len(sites)), ("Listed memberships", sum(counts.values())),
        ("At one exchange", single), ("At two or more", len(counts) - single)])
    add("reach", record(906, 6939), "One number on sixteen lists",
        "Hurricane Electric’s AS6939 appeared at 16 of the 28 Canadian exchanges in the December 1, 2026 PeeringDB extract, more than any other network number.",
        "Group listings by autonomous system number and count distinct exchange IDs. This measures directory presence. It cannot tell us which network carried the most traffic.",
        "How many Canadian exchange lists included Hurricane Electric’s AS6939 on December 1, 2026?",
        counts[6939], ["4", "9", "28"], [("Network", "AS6939"), ("Exchange lists", counts[6939]),
        ("Next highest count", counts.most_common(2)[1][1])])
    for card in cards:
        card["input"] = INPUT
        card["options"].sort(key=lambda opt: hashlib.sha256((card["id"] + opt).encode()).digest())
        assert len(card["fact"]) <= 160 and len(set(card["options"])) == 4
    return cards


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    facts = mine((ROOT / "experiences/exchanges.json").read_bytes())
    text = json.dumps(facts, indent=2, ensure_ascii=False) + "\n"
    target = ROOT / "data/exchanges.json"
    if args.check:
        if target.read_text(encoding="utf-8") != text:
            raise SystemExit("Regenerate the exchange facts after reviewing changes.")
    else:
        target.write_text(text, encoding="utf-8")
