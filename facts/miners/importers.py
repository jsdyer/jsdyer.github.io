"""Recreate eight Canadian importer questions from the dated ISED extract."""
import argparse
from hashlib import sha256
import json
import lzma
from pathlib import Path
import subprocess
from urllib.request import urlopen

from _record_cards import collection

ROOT = Path(__file__).resolve().parents[1]
INPUT = ROOT / "inputs/importers-2024.json"
OUTPUT = ROOT / "data/importers.json"
REV = "cc31ab0eebea3bc64cbb2ed6b25c806390917e35"
RAW = f"https://raw.githubusercontent.com/jsdyer/importtrail/{REV}/"
REPORT = "https://www.ised-isde.canada.ca/app/ixb/cid-bdic/productReport.html?hsCode="
CODES = ("847130", "950450", "090111", "401110", "030612", "080390", "180100", "950510")


def extract(checkout=None):
    hashes = {}

    def read(path):
        if checkout:
            raw = subprocess.check_output(["git", "-C", checkout, "show", REV + ":" + path])
        else:
            with urlopen(RAW + path, timeout=60) as response:
                raw = response.read()
        hashes[path] = sha256(raw).hexdigest()
        return raw

    edition = json.loads(read("data/editions.json"))["years"]["2024"]
    result = dict(edition=edition, savedFiles=RAW, sha256=hashes,
                  method="https://ised-isde.canada.ca/site/ised/en/canadian-importers-database/frequently-asked-questions",
                  licence="https://open.canada.ca/en/open-government-licence-canada", products={})
    for chapter in sorted({c[:2] for c in CODES}):
        rows = json.loads(lzma.decompress(read(f"data/chapters/2024/{chapter}.json.xz")))
        for code in CODES:
            if not code.startswith(chapter):
                continue
            row = rows[code]
            product = dict(description=row["description"], nationalEntries=len(row["national"]),
                           entriesByOrigin={k: len(v) for k, v in row["origins"].items()})
            if row.get("concentration"):
                product.update(report=REPORT + code, cumulativeCountCADPercent=row["concentration"])
            if code == "950450":
                product["nationalNames"] = [row["firms"][i][0] for i in row["national"]]
            result["products"][code] = product
    return result


def mine(data):
    products = data["products"]
    edition = data["edition"]
    cards, add = collection("importers", "Canadian importers", "Innovation, Science and Economic Development Canada",
                            edition["catalogue"], "Canadian Importers Database · 2024 trade year · saved edition checked "
                            + edition["checked_at"][:10] + ". Contains information licensed under the Open Government Licence – Canada.")
    lists = (" ISED selects major importers separately for the product and for each origin, aiming to cover up to 80% "
             "of import value in each group. Disclosure rules limit publication. Entry counts do not measure dollars or shipments.")
    values = (" ISED’s table is cumulative. It gives the combined customs value in Canadian dollars. "
              "It does not reveal individual company amounts or ranks.")

    def record(code, anchor="concentration"):
        return f"importtrail/records/hs-{code}/?year=2024#{anchor}"

    def band(code, count=None):
        return next((v, s) for n, v, s in products[code]["cumulativeCountCADPercent"] if n == count)

    def amount(value):
        return f"CAD ${value:,}"

    code = "847130"
    value, share = band(code, 5)
    total, _ = band(code)
    us = products[code]["entriesByOrigin"]["United States"]
    add("computers", record(code), "Five importers and a much longer US list",
        f"In 2024, five importers accounted for {share}% of Canada’s portable computer import value. The separate US-origin list had {us:,} entries.",
        "Read the top five row for HS 847130. Divide their value by the all-importer total. Scroll up to compare the US bar." + lists,
        "What share of Canada’s 2024 portable computer import value did the five largest importers account for?",
        f"{share}%", ["19.35%", "39.35%", "59.35%"],
        [("Top five", amount(value)), ("All importers", amount(total)), ("Top five share", f"{share}%"), ("US-origin entries", f"{us:,}")])

    code = "950450"
    names = products[code]["nationalNames"]
    assert len(names) == 4 and {name.split()[0] for name in names} == {"MICROSOFT", "NINTENDO", "SONY", "TD"}
    value, share = band(code, 4)
    add("games", record(code, "national"), "The fourth name on the video game list",
        f"TD Synnex joined Microsoft, Nintendo and Sony on Canada’s 2024 video game console and machine importer list. The top four covered {share}% of import value.",
        "Read the alphabetical national list for HS 950450 and the top four row above it. The code excludes machines under HS 950430." + values,
        "Which company appears alongside Microsoft, Nintendo and Sony on Canada’s 2024 national importer list for video game consoles and machines?",
        "TD Synnex", ["Best Buy", "Walmart", "GameStop"],
        [("Listed business", name) for name in names] + [("Top four combined", amount(value))])

    code = "090111"
    value, share = band(code, 13)
    total, _ = band(code)
    rest = total - value
    add("coffee", record(code), "Coffee beyond the largest thirteen",
        f"In 2024, importers beyond Canada’s top 13 brought in {amount(rest)} worth of unroasted coffee that still contained caffeine.",
        "Subtract the top 13 row from the all-importer total for HS 090111. Using the exact dollars avoids rounding the percentage twice." + values,
        "About how much of Canada’s unroasted, non-decaffeinated coffee import value fell outside the top 13 importers in 2024?",
        f"CAD ${rest / 1e6:.0f} million", ["CAD $32 million", "CAD $862 million", "CAD $1.25 billion"],
        [("All importers", amount(total)), ("Top 13", amount(value)), ("Top 13 share", f"{share}%"), ("Remainder", amount(rest))])

    code = "401110"
    three, share = band(code, 3)
    six, _ = band(code, 6)
    following = six - three
    add("tires", record(code), "Two groups of three tire importers",
        f"Canada’s three largest new car tire importers accounted for {three / following:.1f} times the import value of the next three combined in 2024.",
        "HS 401110 covers new pneumatic rubber tires for cars. Subtract the top three from the top six to isolate places four through six, then divide." + values,
        "In 2024, how did the combined import value of Canada’s top three new car tire importers compare with the next three?",
        f"About {three / following:.1f} times as much", ["About half as much", "About the same", "About five times as much"],
        [("Top three", amount(three)), ("Top six", amount(six)), ("Fourth through sixth", amount(following)), ("Top three share", f"{share}%")])

    code = "030612"
    origins = products[code]["entriesByOrigin"]
    back = origins["Re-Imports (Canada)"]
    add("lobster", record(code, "origin-chart"), "Canadian lobster comes back",
        f"Canada appeared on its own frozen lobster import chart in 2024. ISED listed {back} entries for Canadian re-imports and {origins['United States']} for US origin.",
        "Read the two published origins for frozen shell-on lobster under HS 030612. The re-import label does not explain where the lobster travelled or why it returned." + lists,
        "Alongside the US, which origin appears on Canada’s published 2024 frozen shell-on lobster importer chart for HS 030612?",
        "Canada (re-imports)", ["Norway", "Iceland", "France"], list(origins.items()))

    code = "080390"
    row = products[code]
    count = row["entriesByOrigin"]["Costa Rica"]
    national = row["nationalEntries"]
    add("bananas", record(code, "origin-chart"), "How can one country have a longer list?",
        f"Canada’s 2024 banana importer list had {national} national entries. The list for bananas from Costa Rica alone had {count}.",
        "Compare the national count with the Costa Rica bar for fresh or dried bananas excluding plantains, HS 080390. A firm may qualify for just one origin." + lists,
        "Canada’s 2024 national banana importer list had 13 entries. How many entries did the separate Costa Rica list have?",
        str(count), ["4", "13", "24"], [("National entries", national), ("Costa Rica entries", count), ("Difference in list lengths", count - national)])

    code = "180100"
    row = products[code]
    origins = row["entriesByOrigin"]
    assert not row["nationalEntries"]
    add("cocoa", record(code, "origin-chart"), "An empty list with trade behind it",
        f"Canada’s 2024 national cocoa bean importer list was empty. ISED still published lists for {len(origins)} origins. The US list had {origins['United States']} entries.",
        "Compare the national count with the origin chart for whole or broken cocoa beans, raw or roasted, HS 180100. No national names does not mean zero imports." + lists,
        "Canada’s 2024 national cocoa bean importer list was empty. For how many origins did ISED still publish importer lists?",
        str(len(origins)), ["0", "1", "26"], [("National entries", "0")] + list(origins.items()))

    code = "950510"
    row = products[code]
    origins = row["entriesByOrigin"]
    top = sorted(origins.items(), key=lambda pair: -pair[1])[:3]
    assert top[0][1] > top[1][1]
    add("christmas", record(code, "origin-chart"), "Christmas at the border",
        f"The {top[0][0]} had the longest published origin list for Canadian Christmas article imports in 2024, with {top[0][1]} importer entries.",
        "Rank the published lists by length for HS 950510, articles for Christmas festivities. Other holiday purchases can fall under different codes." + lists,
        "Which origin had the most published importer entries for Canadian Christmas articles under HS 950510 in 2024?",
        top[0][0], ["Taiwan", "Thailand", "China"], top + [("Published origin lists", len(origins))])

    for card in cards:
        code = card["record"].split("/hs-")[1][:6]
        if "report" in products[code]:
            card["source"] = products[code]["report"]
            card["method"] += " If the live table has changed, use the saved 2024 figures."
        card["input"] = "https://coolcode.ca/facts/inputs/" + INPUT.name
        card["options"].sort(key=lambda s: sha256((card["id"] + s).encode()).digest())
        if len(card["fact"]) > 160:
            raise ValueError(card["fact"])
    return cards


def save(path, data, check):
    text = json.dumps(data, ensure_ascii=False, indent=2) + "\n"
    if check:
        if text != path.read_text(encoding="utf-8"):
            raise SystemExit(f"Review changes in {path}")
    else:
        path.write_text(text, encoding="utf-8")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    source = parser.add_mutually_exclusive_group()
    source.add_argument("--checkout", type=Path, help="Verify or refresh the extract using the pinned Import Trail commit")
    source.add_argument("--download", action="store_true", help="Read the pinned files from GitHub")
    args = parser.parse_args()
    if args.checkout or args.download:
        save(INPUT, extract(args.checkout), args.check)
    save(OUTPUT, mine(json.loads(INPUT.read_text(encoding="utf-8"))), args.check)
