"""Reproduce three dated CPI comparisons from Inflation Basket."""
from decimal import Decimal
import gzip
import json

from _bench_snapshot import generate
from _record_cards import collection


END = "2026-10"


def change(data, vector, place, product, start):
    if data["rentSeries"][vector][:2] != [place, product]:
        raise ValueError(f"Review geography and measure for {vector}")
    series = data["rent"][vector]
    first, last = (Decimal(str(series.get(month, 0))) for month in (start, END))
    if min(first, last) <= 0:
        raise ValueError(f"Missing or invalid CPI endpoint for {vector}")
    pct = (last / first - 1) * 100
    return pct, (f"{place} ({vector})", f"{first} to {last} ({pct:+.1f}%)")


def mine(raw):
    data = json.loads(gzip.decompress(raw))
    cards, add = collection(
        "rental-inflation", "Canadian rental inflation", "Statistics Canada",
        "https://www150.statcan.gc.ca/t1/tbl1/en/tv.action?pid=1810000401",
        "October 2026 edition of monthly CPI table 18-10-0004-01, unadjusted, 2002 = 100.",
    )
    method = ("Divide each October 2026 index by its own starting value, subtract one and "
              "multiply by 100. These changes cover the whole period. They cannot tell you "
              "which place costs more in dollars.")

    def pair(start, product, left, right):
        a, b = (change(data, vector, place, product, start) for vector, place in (left, right))
        path = (f"inflation-basket/?rentA={left[0]}&rentB={right[0]}"
                f"&rentFrom={start}&rentTo={END}#rental-inflation")
        return path, a[0], b[0], [("CPI series", product), ("Months", f"{start} to {END}"), a[1], b[1]]

    path, van, hal, proof = pair("2015-01", "Rented accommodation",
                                 ("v41692932", "Vancouver, British Columbia"),
                                 ("v41692860", "Halifax, Nova Scotia"))
    if not hal > van > 0:
        raise ValueError("Review the Halifax comparison")
    add("coasts", path, "Rental inflation on two coasts",
        f"From January 2015 to October 2026, the rented accommodation index rose {hal:.1f}% in Halifax and {van:.1f}% in Vancouver.",
        method + " The city series covers rented accommodation, a broader category than rent alone.",
        "How much did Halifax’s rented accommodation index rise from January 2015 to October 2026?",
        f"{hal:.1f}%", [f"{van:.1f}%", "18.4%", "92.1%"], proof)

    path, cal, edm, proof = pair("2025-10", "Rented accommodation",
                                 ("v41692926", "Calgary, Alberta"), ("v41692920", "Edmonton, Alberta"))
    if not cal < 0 < edm:
        raise ValueError("Review the Alberta comparison")
    add("alberta", path, "Two Alberta cities moved in opposite directions",
        f"From October 2025 to October 2026, the rented accommodation index fell {-cal:.1f}% in Calgary and rose {edm:.1f}% in Edmonton.",
        method, "How did the rented accommodation index change in Calgary and Edmonton from October 2025 to October 2026?",
        "Down in Calgary, up in Edmonton", ["Up in both", "Down in both", "Up in Calgary, down in Edmonton"], proof)

    path, nb, ca, proof = pair("2020-10", "Rent", ("v41691683", "New Brunswick"), ("v41691052", "Canada"))
    if not nb > ca > 0:
        raise ValueError("Review the national comparison")
    add("new-brunswick", path, "Six years of rent changes",
        f"From October 2020 to October 2026, the rent index rose {nb:.1f}% in New Brunswick and {ca:.1f}% across Canada.",
        method + " Both series measure rent alone.",
        f"Canada’s rent index rose {ca:.1f}% from October 2020 to October 2026. How much did New Brunswick’s rise?",
        f"{nb:.1f}%", ["14.2%", "39.8%", "81.0%"], proof)
    return cards


if __name__ == "__main__":
    generate("rental-inflation", "inflation-basket", "49fd1e548a3c017f58e48f83958c9c1f773289e5",
             "web/data/edition.json.gz", "8c7e317b985e594d9aac7725195478d9ac8e9c6bc0acc5e83afb202e84332407", mine)
