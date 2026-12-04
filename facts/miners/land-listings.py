"""Read the existing federal sale and housing records without counting provincial transfers."""
import gzip
import json
from collections import Counter

from _bench_snapshot import generate
from _record_cards import collection


def mine(raw):
    rows = json.loads(gzip.decompress(raw))
    housing = [r for r in rows if r["kind"] == "Housing land bank"]
    counts = Counter(r["province"] for r in housing)
    assert len(housing) == 89 and counts.most_common(1) == [("Ontario", 46)]
    cards, add = collection(
        "land-listings", "Federal land listings", "Public Services and Procurement Canada",
        housing[0]["source"], "Surplus Crown · December 2, 2026 edition",
    )
    add(
        "ontario", "surplus-crown/?province=Ontario", "Where were the housing listings?",
        "Ontario accounted for 46 of the 89 federal housing land records in the December 2, 2026 Surplus Crown file.",
        "Count land bank rows by province. Exclude federal sale listings and Nova Scotia disposals. "
        "A record can describe land for a proposal. It does not count homes built.",
        "Which province accounted for more than half of the 89 housing land records in this edition?",
        "Ontario", ["Quebec", "Alberta", "Nova Scotia"],
        [("All housing records", len(housing)), *counts.most_common(4)],
    )
    matches = [r for r in rows if r.get("property") == "12455" and r["province"] == "Manitoba"]
    sale, = [r for r in matches if r["kind"] == "Federal sale listing"]
    bank, = [r for r in matches if r["kind"] == "Housing land bank"]
    assert sale["price"] == "2900000" and sale["place"] == "Brandon"
    add(
        "brandon", "federal-property-atlas/compare/?region=MB&property=12455",
        "Two names for a Brandon property",
        "Federal property 12455 in Brandon appeared in both a housing land file and a $2.9 million sale listing in the December 2, 2026 snapshot.",
        "Match the province and federal property number. The asking price does not establish a sale. "
        "The housing proposal may cover only part of the property.",
        "In which city did property 12455 appear in both the housing and sale files?",
        "Brandon", ["Winnipeg", "Regina", "Saskatoon"],
        [("Sale listing", sale["title"]), ("Land bank", bank["title"]), ("Property number", sale["property"])],
    )
    cards[-1]["evidence"][0]["url"] = sale["source"]
    tremblay = [r for r in housing if r.get("property") == "16686" and r["province"] == "Ontario"]
    assert len(tremblay) == 6 and all(r["place"] == "Ottawa" and "Tremblay Road" in r["title"] for r in tremblay)
    add(
        "tremblay", "federal-property-atlas/compare/?region=ON&property=16686",
        "Six Ottawa listings share one property number",
        "Six housing land listings on Tremblay Road in Ottawa shared federal property number 16686 in the December 2, 2026 file.",
        "Group housing records by province and published federal property number. A single property can contain several proposed sites.",
        "How many Ottawa housing listings shared property number 16686 in this edition?",
        len(tremblay), ["1", "2", "12"],
        [(r["title"], r["property"]) for r in sorted(tremblay, key=lambda row: row["title"])],
    )
    return cards


if __name__ == "__main__":
    generate("land-listings", "surplus-crown", "496cd6e39b2e50d0e3383043d463c55b23c78e77",
             "data/CA.json.gz", "a1d0eb4715cb986b9af7a378cd7c19442470ed23afa3093a2885c8ceff3c4b1d", mine)
