"""Rank destinations within a single origin, product and period in the saved customs file."""
from collections import Counter
import csv
import gzip
import io

from _bench_snapshot import generate
from _record_cards import collection


def totals(raw, selections):
    periods = {key: Counter() for key in selections}
    by_product = {}
    for key in periods:
        by_product.setdefault(key[:2], []).append(key)
    months = {key: set() for key in periods}
    for row in csv.DictReader(io.TextIOWrapper(gzip.GzipFile(fileobj=io.BytesIO(raw)), encoding="utf-8")):
        m, p, k = row["month"], row["province"], row["product"]
        for key in by_product.get((p, k), ()):
            if m[:4] == key[-1][:4] and m <= key[-1]:
                periods[key][row["destination"]] += int(row["domestic_export_cad"])
                months[key].add(m)
    for key, seen in months.items():
        end = key[-1]
        assert seen == {end[:4] + f"{m:02}" for m in range(1, int(end[4:]) + 1)}

    return periods


def mine(raw):
    periods = totals(raw, [
        ("SK", "wheat", "202609"), ("QC", "hs170220", "202512"), ("PE", "hs0701", "202512"),
        ("BC", "softwood", "202512"), ("NS", "lobster", "202512"),
    ])
    cards, add = collection(
        "export-markets", "Canadian export destinations", "Statistics Canada",
        "https://open.canada.ca/data/en/dataset/2909a648-5753-4924-878a-b069392d9cde",
        "Canadian International Merchandise Trade, domestic exports retrieved December 4, 2026",
    )
    names = dict(US="United States", DZ="Algeria", ID="Indonesia", DE="Germany", GB="United Kingdom",
                 TT="Trinidad and Tobago", JP="Japan", CN="China", KR="South Korea")
    common = (" Sum monthly domestic exports by last known destination, in current Canadian dollars. "
              "Re-exports are excluded. Rankings use value, so a higher rank need not mean a larger shipment volume.")

    def rank(key, focus, expected):
        p, k, end = key
        values = periods[key]
        top = values.most_common(3)
        assert [country for country, value in top] == expected
        total = sum(values.values())
        evidence = [(names[c], f"${value:,} ({100 * value / total:.1f}%)") for c, value in top]
        evidence.append(("All destinations", f"${total:,}"))
        url = f"exportneighbours/?province={p}&product={k}&mode=ytd&month={end}&destination={focus}"
        return url, evidence, values

    url, proof, values = rank(("SK", "wheat", "202609"), "DZ", ["DZ", "US", "ID"])
    gap = values["DZ"] - values["US"]
    assert gap == 586108
    add("algeria", url, "A narrow lead for Algeria",
        f"Algeria edged out the US by ${gap:,} as the top destination for Saskatchewan wheat and meslin exports by value from January to September 2026.",
        "Subtract the US total from Algeria’s for HS 1001, wheat and meslin, over those nine months." + common,
        "Which destination narrowly led the US for Saskatchewan wheat and meslin exports by value from January through September 2026?",
        names["DZ"], ["China", "Japan", "Indonesia"], proof + [("Difference", f"${gap:,}")])

    url, proof, values = rank(("QC", "hs170220", "202512"), "DE", ["US", "DE", "GB"])
    add("maple", url, "Where Quebec maple products went after the US",
        f"Quebec exported ${values['DE'] / 1e6:.1f} million in maple sugar and syrup to Germany in 2025. Only the US ranked higher by value.",
        "Use the joint category for maple sugar and maple syrup, HS 170220, across all twelve months." + common,
        "Which country ranked second by value for Quebec maple sugar and syrup exports in 2025?",
        names["DE"], ["Japan", "France", "United Kingdom"], proof)

    url, proof, values = rank(("PE", "hs0701", "202512"), "TT", ["US", "TT", "ID"])
    add("potatoes", url, "An Island potato route to the Caribbean",
        f"P.E.I. exported ${values['TT'] / 1e6:.1f} million in fresh or chilled potatoes to Trinidad and Tobago in 2025, its second-largest market by value.",
        "Use HS 0701, fresh or chilled potatoes including seed potatoes. Frozen fries fall outside this category." + common,
        "Which Caribbean destination ranked second worldwide for P.E.I.’s fresh or chilled potato exports by value in 2025?",
        names["TT"], ["Barbados", "Jamaica", "Cuba"], proof)

    url, proof, values = rank(("BC", "softwood", "202512"), "JP", ["US", "JP", "CN"])
    share = 100 * values["JP"] / sum(values.values())
    add("lumber", url, "Japan’s share of B.C. softwood exports",
        f"Japan accounted for {share:.1f}% of B.C.’s 2025 softwood lumber export value in the five selected customs codes, ahead of China.",
        "Divide Japan’s value by all destinations for HS 440711, 440712, 440713, 440714 and 440719 combined." + common,
        "Which destination accounted for just under a tenth of B.C.’s selected softwood lumber export value in 2025?",
        names["JP"], ["United States", "China", "South Korea"], proof)

    url, proof, values = rank(("NS", "lobster", "202512"), "CN", ["US", "CN", "KR"])
    share = 100 * (values["US"] + values["CN"]) / sum(values.values())
    add("lobster", url, "Two destinations for Nova Scotia lobster",
        f"The US and China together accounted for {share:.1f}% of Nova Scotia’s 2025 export value for live, fresh or chilled lobster.",
        "Add the two destination values before dividing by all destinations for HS 030632. This excludes frozen lobster, rock lobster and crawfish." + common,
        "Roughly what share of Nova Scotia’s live, fresh or chilled lobster export value went to the US and China together in 2025?",
        f"{share:.0f}%", ["31%", "42%", "95%"], proof)
    return cards


if __name__ == "__main__":
    generate("export-markets", "exportneighbours", "904a03a9e0ca59015e5e59b33b048cd27a0156e9",
             "data/exports.csv.gz", "809c2d99c8ea756c1164bbaf1fc3dea935568f1e9082c809672ae2015e6b1fe1", mine)
