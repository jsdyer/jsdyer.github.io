"""Reproduce the reviewed surplus-crown edition and quiz answers."""

import json
from _bench_snapshot import generate
from _record_cards import collection
from collections import Counter
from decimal import Decimal
import gzip
import re


def amount(text):
    match = re.fullmatch(
        r"\$?\s*(\d+|\d{1,3}(?:,\d{3})+)(\.\d{1,2})?(?:\s*\((?:funds deemed paid|land exchange)\))?",
        text.strip(),
        re.I,
    )
    return Decimal(match[1].replace(",", "") + (match[2] or "")) if match else None


def mine(raw):
    rows = [r for r in json.loads(gzip.decompress(raw)) if r["kind"] == "Provincial disposal"]
    cards, add = collection(
        "land",
        "Surplus land",
        "Province of Nova Scotia",
        rows[0]["source"],
        "Provincial disposals · 2019–20 through 2025–26 · December 2, 2026 edition",
    )
    one = [r for r in rows if amount(r["price"]) == 1]
    missing = sum(amount(r["price"]) is None for r in rows)
    assert missing == 1
    note = (
        "Use only provincial disposals. Read complete dollar amounts, allowing the notes about exchanges and funds deemed paid. "
        "One unclear amount is excluded from price calculations. Filed prices need not equal cash proceeds or market value."
    )
    add(
        "dollar",
        "surplus-crown/trends/?metric=one",
        "What can a one-dollar entry mean?",
        f"Nova Scotia filed a $1 contract price on {len(one)} of {len(rows)} surplus land disposal records from 2019–20 through 2025–26. Some entries describe exchanges.",
        note,
        "How many Nova Scotia disposal records from 2019–20 through 2025–26 list a $1 contract price?",
        len(one),
        ["1", "14", "89"],
        [
            ("All disposal records", len(rows)),
            ("Filed at $1", len(one)),
            ("Of those, marked as land exchanges", sum("land exchange" in r["price"].lower() for r in one)),
            ("Unclear price", missing),
        ],
    )
    counts = Counter(r["year"] for r in rows)
    sums = Counter()
    for r in rows:
        price = amount(r["price"])
        if price is not None:
            sums[r["year"]] += price
    a, b = max(counts, key=counts.get), max(sums, key=sums.get)
    assert (a, b) == ("2023-2024", "2019-2020")
    add(
        "years",
        "surplus-crown/trends/?metric=sum",
        "Two ways to rank a year",
        f"Nova Scotia logged its most surplus land disposals of 2019–20 to 2025–26 in 2023–24 ({counts[a]}). Filed prices added up to the most in 2019–20.",
        "Rank fiscal years by record count, then by the sum of readable prices in dollars of the day. "
        + note,
        "Which fiscal year had the largest sum of readable Nova Scotia disposal contract prices from 2019–20 through 2025–26?",
        "2019–20",
        ["2020–21", "2023–24", "2025–26"],
        [(y, f"{counts[y]} records · ${sums[y]:,.2f}") for y in (a, b)],
    )
    return cards


if __name__ == "__main__":
    generate(
        "land",
        "surplus-crown",
        "496cd6e39b2e50d0e3383043d463c55b23c78e77",
        "data/CA.json.gz",
        "a1d0eb4715cb986b9af7a378cd7c19442470ed23afa3093a2885c8ceff3c4b1d",
        mine,
    )
