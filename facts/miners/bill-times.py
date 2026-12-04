"""Measure calendar days and count royal assent in a completed session."""
from datetime import date
import json

from _bench_snapshot import generate
from _record_cards import collection


def mine(raw):
    bills = json.loads(raw)
    assert len(bills) == len({r[10] for r in bills}) == 412 and all(r[1] == "44-1" for r in bills)
    cards, add = collection(
        "bill-times", "Federal bill timelines", "Parliament of Canada · LEGISinfo",
        "https://www.parl.ca/legisinfo/en/bills", "44th Parliament, first session · December 4, 2026 edition",
    )

    def bill(number):
        row, = [r for r in bills if r[0].startswith(number + " · ")]
        assert row[9] == (date.fromisoformat(row[5]) - date.fromisoformat(row[4])).days
        return row

    repair = bill("C-244")
    assert repair[9] == 1003 and "repair" in repair[0]
    add(
        "repair", "billclock/?group=44-1&q=C-244#matches", "More than a thousand days for a repair bill",
        "Canada’s copyright bill on diagnosis, maintenance and repair (C-244) took 1,003 days from first reading in 2022 to royal assent in 2024.",
        "Subtract the first reading date from the royal assent date. The total includes weekends and parliamentary breaks.",
        "How many calendar days elapsed between first reading and royal assent for Canada’s repair bill C-244 in the 44th Parliament?",
        f"{repair[9]:,}", ["103", "303", "703"],
        [("First reading", repair[4]), ("Royal assent", repair[5]), ("Elapsed days", f"{repair[9]:,}")],
    )
    cards[-1]["source"] = repair[10]

    streaming, news = bill("C-11"), bill("C-18")
    assert (streaming[9], news[9]) == (449, 443)
    add(
        "online", "billclock/results/compare-laws/", "Which online law took longer?",
        "Canada’s Online Streaming Act took 449 days from first reading to royal assent. The Online News Act took 443 days.",
        "For each bill in the 44th Parliament, count calendar days between its own first reading and royal assent. Subtract the shorter duration from the longer one.",
        "How much longer did the Online Streaming Act take than the Online News Act, measuring first reading to royal assent?",
        f"{streaming[9] - news[9]} days", ["16 days", "60 days", "106 days"],
        [(r[0], f"{r[4]} to {r[5]} · {r[9]} days") for r in (streaming, news)],
    )
    for item, row in zip(cards[-1]["evidence"], (streaming, news)):
        item["url"] = row[10]

    private = [r for r in bills if r[2] == "Private Member’s Bill"]
    assented = sum(bool(r[5]) for r in private)
    assert (len(private), assented) == (224, 12)
    add(
        "private", "billclock/results/private-members-bills-44th-parliament/", "How often did private members’ bills become law?",
        "In Canada’s 44th Parliament, 12 of 224 private members’ bills received royal assent. That includes C-244 on diagnosis, maintenance and repair.",
        "Select the LEGISinfo private member’s bill category and count records with a royal assent date. Senate public bills have their own category.",
        "How many of the 224 private members’ bills in Canada’s 44th Parliament received royal assent?",
        assented, ["4", "60", "112"],
        [("Private members’ bills", len(private)), ("Received royal assent", assented),
         ("Share receiving assent", f"{assented / len(private):.1%}"), ("One of the 12", repair[0])],
    )
    assert repair in private
    cards[-1]["evidence"][-1]["url"] = repair[10]
    return cards


if __name__ == "__main__":
    generate("bill-times", "billclock", "9e9ace61b7786b906a5763fdf29c7b098af1d776",
             "web/data/group-15.json", "e11bc1aaadff1815893ba78c644d5146e1b56ae9b0beff1165bddc50375ee9d3", mine)
