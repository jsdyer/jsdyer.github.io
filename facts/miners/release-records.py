"""Compare the reporting spans and substance counts of two Nova Scotia facilities."""
import json

from _bench_snapshot import generate
from _record_cards import collection


def mine(raw):
    rows = json.loads(raw)
    assert all(row[1] == "NS" for row in rows)
    cards, add = collection(
        "release-records", "Industrial release reports", "Environment and Climate Change Canada",
        "https://open.canada.ca/data/en/dataset/40e01423-7728-429c-ac9d-2954385ccdfb",
        "National Pollutant Release Inventory · 1993–2025 release records",
    )
    station, = [r for r in rows if r[4] == "3992"]
    mill, = [r for r in rows if r[4] == "815"]
    assert station[6:9] == ["1996", "2025", 45] and mill[6:9] == ["1993", "2020", 41]
    method = ("Read the first and last release years and the distinct substance count across the facility’s history. "
              "Reporting can have gaps. These figures do not measure neighbourhood exposure.")
    add(
        "lingan", "pollutantledger/?group=NS&npri=3992#matching", "Three decades of reports in Cape Breton",
        "Lingan Generating Station in Nova Scotia reported releases of 45 different substances across its 1996–2025 inventory history.",
        method, "How many different substances appear across Lingan Generating Station’s 1996–2025 release records?",
        station[8], ["12", "30", "90"],
        [("Facility", station[0]), ("NPRI number", station[4]), ("Substances across all years", station[8])],
    )
    add(
        "abercrombie", "pollutantledger/map/?year=2020&province=NS&q=815", "The last release year on the map",
        "Northern Pulp’s Abercrombie facility appears in Nova Scotia release records as early as 1993. Its last release year in the 1993–2025 edition is 2020.",
        method + " The last year in the file cannot establish a closing date.",
        "Which year is the last one with a Northern Pulp release record in this edition?",
        mill[7], ["1993", "2015", "2025"],
        [("NPRI number", mill[4]), ("First release year", mill[6]), ("Last release year", mill[7])],
    )
    return cards


if __name__ == "__main__":
    generate("release-records", "pollutantledger", "8e3cdc60774554f532fb017ee6b38e7fd3f06d64",
             "web/data/group-6.json", "e4438d60ffd41f126fba512be3cc30edc5ddab6e4f74d0be8b290f5ed3121589", mine)
