"""Compare the published Canadian diameters and age estimates in Table 1."""
from decimal import Decimal
import json

from _bench_snapshot import generate
from _record_cards import collection


def mine(raw):
    data = json.loads(raw, parse_float=Decimal)
    rows = {r["id"]: r for r in data["records"]}
    assert len(rows) == 31 and data["edition"] == "September 2019"
    cards, add = collection(
        "impact-structures", "Canadian impact structures", "Martin Schmieder and David A. Kring (2020)",
        "https://pmc.ncbi.nlm.nih.gov/articles/PMC6987741/#tb1",
        "Earth’s Impact Events Through Geologic Time · Table 1 · September 2019 catalogue",
    )
    large, small = (rows[k]["diameter"] for k in ("sudbury", "manicouagan"))
    assert (large, small) == (200, 100)
    add(
        "circles", "cratershelf/compare/#a=sudbury&b=manicouagan", "Double the diameter, four times the area",
        "Sudbury’s impact structure is listed at 200 km across, twice the diameter of Manicouagan. Draw them as circles and Sudbury covers four times the area.",
        "Square the diameter ratio to compare two circles on the same scale. This drawing simplifies the structures. Erosion and burial affect what is visible today.",
        "Draw circles using the published diameters of Sudbury and Manicouagan. How many times as large is the Sudbury circle by area?",
        "4 times", ["2 times", "8 times", "16 times"],
        [("Sudbury diameter", f"{large:.0f} km"), ("Manicouagan diameter", f"{small:.0f} km"),
         ("Circle area ratio", f"{(large / small) ** 2:g} to 1")],
    )
    whitecourt = rows["whitecourt"]["diameter"] * 1000
    montagnais = rows["montagnais"]["diameter"] * 1000
    assert (whitecourt, montagnais) == (36, 45000)
    add(
        "whitecourt", "cratershelf/compare/#a=montagnais&b=whitecourt", "A crater you could measure in metres",
        "At 45 km across, the Montagnais impact structure off Nova Scotia is 1,250 times as wide as Alberta’s Whitecourt crater, which measures just 36 metres.",
        "Convert both published diameters to metres and divide the larger by the smaller. The ratio compares widths.",
        "How wide is Alberta’s Whitecourt impact crater in the Schmieder and Kring catalogue?",
        f"{whitecourt:,.0f} metres", ["360 metres", "3,600 metres", "36,000 metres"],
        [("Whitecourt diameter", f"{whitecourt:,.0f} m"), ("Montagnais diameter", f"{montagnais:,.0f} m"),
         ("Width ratio", f"{montagnais / whitecourt:,.0f} to 1")],
    )
    east, west = (rows[k + "-clearwater-lake"] for k in ("east", "west"))
    assert (east["age"], west["age"]) == ("470–460", "286.2 ± 2.6")
    assert (east["diameter"], west["diameter"]) == (26, 36)
    add(
        "clearwater", "cratershelf/compare/#a=east-clearwater-lake&b=west-clearwater-lake",
        "The smaller Clearwater structure is older",
        "East Clearwater Lake’s impact structure is 10 km narrower than its western neighbour. Their published ages put the impacts over 170 million years apart.",
        "Even the youngest eastern estimate (460 million years) and the oldest end of the quoted western range (288.8 million years) differ by 171.2 million years. Ages are estimates.",
        "Which Clearwater Lake impact structure is older in the published age estimates?",
        "East Clearwater Lake", ["West Clearwater Lake", "Both have the same age", "Their quoted age ranges overlap"],
        [(r["name"], f"{r['diameter']:.0f} km across · {r['age']} million years") for r in (east, west)],
    )
    for card in cards:
        card["evidence"].append({
            "label": "Table 1 licence", "value": "CC BY 4.0 · Canadian entries selected and compared by CoolCode",
            "url": "https://creativecommons.org/licenses/by/4.0/",
        })
    return cards


if __name__ == "__main__":
    generate("impact-structures", "cratershelf", "e0adcf01b25a1c9de2a86d00a2161c7824bc3fe4",
             "web/data/catalogue.json", "7e8a0602648009c4ab48d4eb72046c6b48fd4f2103ef3776a192cc42821aaa5e", mine)
