"""Reproduce the Offshore Records Atlas questions without joining investment and archive rows."""
import argparse
from datetime import date
from hashlib import sha256
import json
from pathlib import Path
import subprocess
from urllib.request import urlopen

from _record_cards import collection

ROOT = Path(__file__).resolve().parents[1]
INPUT = ROOT / "inputs/offshore-2026-12-04.json"
OUTPUT = ROOT / "data/offshore.json"
REV = "1e5bc70ca7b9d79ea707a926d15f165048cff4ab"
RAW = f"https://raw.githubusercontent.com/jsdyer/offshorerecords/{REV}/data/"
ICIJ = "International Consortium of Investigative Journalists"
TOPIC = "Offshore records and Canadian investment"


def extract(checkout):
    hashes = {}

    def read(name):
        path = name + ".json"
        if checkout:
            raw = subprocess.check_output(["git", "-C", checkout, "show", REV + ":data/" + path])
        else:
            with urlopen(RAW + path, timeout=60) as response:
                raw = response.read()
        hashes[path] = sha256(raw).hexdigest()
        return json.loads(raw)

    archive, trails, positions = (read(k) for k in ("icij", "trails", "investment"))
    files = {}
    for item in archive["investigations"]:
        key = item["id"]
        if key not in ("panama-papers", "paradise-papers", "pandora-papers"):
            continue
        counts = {j["name"]: j["investigations"][key] for j in archive["jurisdictions"] if j["investigations"][key]}
        missing = archive["unassigned"]["incorporation_jurisdiction"][key]
        assert sum(counts.values()) + missing == item["counts"]["entities"]
        files[key] = dict(coverage=item["coverage"], url=item["url"], total=item["counts"]["entities"],
                          byIncorporation=counts, unassigned=missing)
    canada = next(p for p in archive["countries"] if p["code"] == "CAN")
    return dict(pinnedFiles=RAW, sha256=hashes,
                archive={k: archive[k] for k in ("source_edition", "source_sha256", "attribution", "licences", "coverage")},
                files=files, canadaPandora=canada["investigations"]["pandora-papers"],
                relationships={t["id"]: t for t in trails["trails"] if t["id"] in ("fireswirl-shareholding", "bml-betsson")},
                investment=dict(source=positions["source"], checked=positions["checked_at"], measure=positions["measure"],
                                unit="Millions of Canadian dollars at year end",
                                series={k: positions["countries"][k] for k in ("BMU", "GBR", "BRB", "NLD")}))


def mine(data):
    files = data["files"]
    invest = data["investment"]
    base = "offshorerecords/"
    stamp = "ICIJ Offshore Leaks Database · archive dated " + data["archive"]["source_edition"]
    caution = " A historical listing alone cannot establish current ownership or wrongdoing."
    scope = " Each investigation covers its own providers and dates. These counts describe records in the file."
    position = (" Statistics Canada measures year-end book value across the economy. Changes can include valuation and currency effects. "
                "These figures cannot identify investors in the leaked files or show taxes owed.")
    cards, add = collection("offshore", TOPIC, ICIJ, files["panama-papers"]["url"], stamp)

    def money(code, year):
        row = invest["series"][code]["values"][str(year)]
        if row["amount"] is None:
            raise ValueError("Missing investment observation")
        return row["amount"]

    def cad(amount):
        return f"CAD ${amount:,} million"

    def stats():
        cards[-1].update(publisher="Statistics Canada · Table 36-10-0008-01", source=invest["source"],
                         snapshot="Canadian direct investment abroad · year-end book values · checked " + invest["checked"])

    uk, bermuda = money("GBR", 2025), money("BMU", 2025)
    assert uk > bermuda and money("BMU", 2024) > money("GBR", 2024)
    gap = uk - bermuda
    add("bermuda", base + "?from=BMU&with=GBR#positions", "A narrow gap between Bermuda and the UK",
        f"At year-end 2025, Canadian direct investment had a book value of about CAD $141 billion in each of Bermuda and the UK. The UK led by {cad(gap)}.",
        "Subtract Bermuda’s position from the UK’s in 2025. Bermuda was ahead a year earlier." + position,
        "At year-end 2025, which destination was within CAD $500 million of the UK’s Canadian direct investment book value?",
        "Bermuda", ["Mexico", "Luxembourg", "Netherlands"],
        [("Bermuda, 2024", cad(money("BMU", 2024))), ("UK, 2024", cad(money("GBR", 2024))),
         ("Bermuda, 2025", cad(bermuda)), ("UK, 2025", cad(uk)), ("UK lead, 2025", cad(gap))])
    stats()

    panama = files["panama-papers"]
    places = panama["byIncorporation"]
    total = panama["total"]
    bvi, local = places["British Virgin Islands"], places["Panama"]
    assert 2 * bvi > total
    add("panama", base + "investigations/panama-papers/#incorporation", "Were most Panama Papers entities formed in Panama?",
        f"The British Virgin Islands account for {bvi/total:.1%} of Panama Papers entity records by incorporation. Panama accounts for {local/total:.1%}.",
        "Divide each incorporation count by all entity records in the Mossack Fonseca files through 2015. A registration place does not identify where owners live." + scope,
        "Which incorporation jurisdiction accounts for more than half of the entity records in the Panama Papers?",
        "British Virgin Islands", ["Panama", "Bahamas", "Seychelles"],
        [("British Virgin Islands", f"{bvi:,}"), ("Panama", f"{local:,}"), ("All entity records", f"{total:,}")])

    canada = data["canadaPandora"]
    assert canada["entities"] == 0
    add("canada", base + "places/can/", "How can a country have officers but no directly tagged entities?",
        f"In ICIJ’s Pandora Papers data, Canada is tagged on {canada['officers']:,} officer records and {canada['addresses']:,} addresses, yet no entity records carry that direct tag.",
        "Read the Pandora Papers row on Canada’s page. A country tag can reflect an address or another connection. An officer can be a person or an organization. A zero here says nothing about indirect links." + caution,
        "Canada has no directly tagged entity records in ICIJ’s Pandora Papers data. How many officer records carry a Canada tag?",
        str(canada["officers"]), ["0", "214", "824"],
        [("Officer records", canada["officers"]), ("Address records", canada["addresses"]), ("Entity records", canada["entities"])])
    cards[-1]["source"] = files["pandora-papers"]["url"] + "?c=CAN"

    rank = sorted(places, key=places.get, reverse=True)
    assert rank[4] == "Niue" and places[rank[3]] > places["Niue"] > places[rank[5]]
    add("niue", base + "incorporation/niue/", "The fifth incorporation label",
        f"Niue ranks fifth among Panama Papers incorporation jurisdictions, with {places['Niue']:,} entity records.",
        "Sort the assigned incorporation totals from the Panama Papers. The saved input contains the full list. A registration label says nothing about where the business operated." + scope,
        "Which place ranks fifth by entity incorporation count in the Panama Papers, immediately after Seychelles?",
        "Niue", ["Malta", "Aruba", "Bermuda"], [(k, f"{places[k]:,}") for k in rank[:5]])

    paradise = files["paradise-papers"]
    counts = paradise["byIncorporation"]
    top = sorted(counts, key=counts.get, reverse=True)[:3]
    assert top[0] == "Malta"
    add("malta", base + "investigations/paradise-papers/#incorporation", "A different leader in the Paradise Papers",
        f"Malta is the most frequent incorporation label in the Paradise Papers, on {counts['Malta']:,} of {paradise['total']:,} entity records.",
        "Rank the incorporation labels in the Paradise Papers alone. This file includes Appleby material through 2014 and registry records through 2016. Comparing it with the Panama Papers cannot show a shift over time." + scope,
        "Which place has the most entity records by incorporation in the Paradise Papers?",
        "Malta", ["British Virgin Islands", "Barbados", "Aruba"],
        [(k, f"{counts[k]:,}") for k in top] + [("Unassigned", f"{paradise['unassigned']:,}"), ("All entity records", f"{paradise['total']:,}")])
    cards[-1]["source"] = paradise["url"]

    trail = data["relationships"]["fireswirl-shareholding"]
    edge, = trail["edges"]
    nodes = {n["id"]: n for n in trail["nodes"]}
    owner, entity = nodes[edge["from"]], nodes[edge["to"]]
    assert edge["role"] == "Shareholder" and owner["countries"] == ["Canada"] and entity["countries"] == ["Hong Kong"]
    days = (date.fromisoformat(edge["end_date"]) - date.fromisoformat(edge["start_date"])).days
    add("dates", base + "trails/fireswirl-shareholding/", "One shareholding, three places and two dates",
        f"The Panama Papers link Canada, Hong Kong and the British Virgin Islands in one shareholding record for Fireswirl Systems. Its dates are {days} days apart.",
        "Subtract the start date from the end date. The shareholder has a Canada tag and the entity a Hong Kong tag. Its incorporation field gives a third place." + caution,
        "The Panama Papers tag Swirl Marketing with Hong Kong and its recorded shareholder with Canada. Where was Swirl Marketing incorporated?",
        entity["jurisdiction"], ["Canada", "Hong Kong", "Panama"],
        [("Shareholder tag", "Canada"), ("Entity tag", "Hong Kong"), ("Incorporation", entity["jurisdiction"]),
         ("Recorded start", edge["start_date"]), ("Recorded end", edge["end_date"]), ("Elapsed days", days)])
    cards[-1]["source"] = edge["url"]

    trail = data["relationships"]["bml-betsson"]
    nodes = {n["id"]: n for n in trail["nodes"]}
    edges = trail["edges"]
    audit, = [edge for edge in edges if nodes[edge["from"]]["name"] == "PRICEWATERHOUSECOOPERS"]
    assert audit["role"] == "Auditor" and sum(edge["role"] == "Shareholder" for edge in edges) == 2
    assert all(not edge["start_date"] and not edge["end_date"] for edge in edges)
    add("auditor", base + "trails/bml-betsson/", "Does every listed company hold shares?",
        "The Paradise Papers list Pricewaterhousecoopers as auditor of BML Group Limited. Two Betsson companies appear as shareholders.",
        "Check the relationship labels in the Malta registry records through 2016. The three rows have no start or end dates. The company’s incorporation date cannot fill those gaps." + caution,
        "What role does the Paradise Papers Malta registry record give Pricewaterhousecoopers in relation to BML Group Limited?",
        audit["role"], ["Shareholder", "Director", "Trustee"],
        [(nodes[edge["from"]]["name"], edge["role"]) for edge in edges])
    cards[-1]["source"] = audit["url"]

    years = range(2021, 2026)
    gaps = [money("BRB", year) - money("NLD", year) for year in years]
    assert all(gaps)
    changes = sum((a > 0) != (b > 0) for a, b in zip(gaps, gaps[1:]))
    add("barbados", base + "?from=BRB&with=NLD#positions", "A lead that kept changing hands",
        f"Barbados and the Netherlands swapped places {changes} times from 2021 to 2025 when ranked by the year-end book value of Canadian direct investment.",
        "For each year subtract the Netherlands position from Barbados. A positive gap puts Barbados ahead. Count the changes of sign between neighbouring years." + position,
        "How often did the larger year-end Canadian direct investment position switch between Barbados and the Netherlands from 2021 through 2025?",
        str(changes), ["0", "1", "2"],
        [(f"{year} · larger position", ("Barbados" if gap > 0 else "Netherlands") + " by " + cad(abs(gap))) for year, gap in zip(years, gaps)])
    stats()

    for card in cards:
        card["input"] = "https://coolcode.ca/facts/inputs/" + INPUT.name
        card["options"].sort(key=lambda s: sha256((card["id"] + s).encode()).digest())
        if len(card["fact"]) > 160:
            raise ValueError(card["fact"])
    return cards


def save(path, value, check):
    text = json.dumps(value, ensure_ascii=False, indent=2) + "\n"
    if check:
        if path.read_text(encoding="utf-8") != text:
            raise SystemExit(f"Review changes in {path}")
    else:
        path.write_text(text, encoding="utf-8")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    source = parser.add_mutually_exclusive_group()
    source.add_argument("--checkout", type=Path, help="Read pinned source files from a local Offshore Records Atlas checkout")
    source.add_argument("--download", action="store_true", help="Read the pinned files on GitHub")
    args = parser.parse_args()
    if args.checkout or args.download:
        save(INPUT, extract(args.checkout), args.check)
    save(OUTPUT, mine(json.loads(INPUT.read_text(encoding="utf-8"))), args.check)
