"""Trace two origin claims to the exact product and publisher."""
import json

from _bench_snapshot import generate
from _record_cards import collection


def mine(raw):
    data = json.loads(raw)
    products = {p["id"]: p for p in data["products"]}
    sources = {s["id"]: s["url"] for s in data["sources"]}
    coffee = products["coffee-peru-single-origin"]
    socks = products["stanfields-thermal-socks"]
    assert coffee["claim"] == "Buy BC" and "Peru" in coffee["inputs"]
    assert "Half wool and half nylon" in socks["inputs"] and "Made in Canada" in socks["claim"]
    assert coffee["reviewed_at"] == socks["reviewed_at"] == "2026-12-04"
    cards, add = collection(
        "product-origins", "Canadian product labels", "Buy BC",
        sources[coffee["sources"][0]], "Maple Label product notes reviewed December 4, 2026",
    )
    add(
        "coffee", "maplelabel/records/coffee-peru-single-origin/", "How can coffee from Peru appear in Buy BC?",
        "Buy BC lists a single-origin coffee from Peru. The roaster is based in Saanichton, British Columbia.",
        "Compare the stated origin of the coffee with the roaster’s business address. The address alone cannot locate the roasting facility.",
        "Where does the single-origin coffee in this Saanichton roaster’s Buy BC listing come from?",
        "Peru", ["Colombia", "Ethiopia", "Costa Rica"],
        [("Coffee", coffee["name"]), ("Roaster", coffee["brand"]), ("Origin", coffee["inputs"])],
    )
    add(
        "socks", "maplelabel/records/stanfields-thermal-socks/", "Where did the wool come from?",
        "Stanfield’s describes its thermal wool blend three-pack as made in Canada. The socks are half wool and half nylon. The listing leaves the fibre origins open.",
        "Read the manufacturing claim and fibre composition separately. The listing applies to this three-pack.",
        "What percentage of the Stanfield’s thermal wool blend three-pack is wool?",
        "50%", ["25%", "75%", "100%"],
        [("Product", socks["name"]), ("Composition", socks["inputs"]), ("Manufacturing", socks["claim"])],
    )
    cards[-1].update(source=sources[socks["sources"][0]], publisher="Stanfield’s")
    return cards


if __name__ == "__main__":
    generate("product-origins", "maplelabel", "d8b8155e3f8b9081c878b5fb53bf147b88717f70",
             "web/data/catalogue.json", "e940dbc0fa0fd086ffcdd692bb0688c662022a43008f5f02ed4f8bf62700a047", mine)
