"""Rebuild the six quiz cards offline, or verify the extract against the saved 2025 shard."""
import argparse
from collections import Counter
from datetime import date
import gzip
from hashlib import sha256
import json
from pathlib import Path
from urllib.parse import urlencode

ROOT = Path(__file__).resolve().parents[1]
INPUT = ROOT / "inputs/cadors-2025-2026-12-06.json"
OUTPUT = ROOT / "data/aviation-reports.json"
DIGEST = "83844e1b788535a3be059c4131a9b741e1420c0e4f41c8e7089cba3642b93003"
BASE = "https://coolcode.ca/strangeskies/"
SOURCE = "https://open.canada.ca/data/en/dataset/a348c1d1-2392-4595-b5e2-c6a244a7e87f"
LABELS = dict(animal="Incursion - runway - animal", vehicle="Incursion - runway - vehicle",
              bird="Bird strike", unusual="Weather balloon, meteor, rocket, CIRVIS/UFO",
              lightning="Weather - lightning")


def extract(shard):
    raw = gzip.decompress(shard.read_bytes())
    if sha256(raw).hexdigest() != DIGEST:
        raise ValueError("Different edition. Review the updated reports before changing the pin.")
    reports = {}
    for row in json.loads(raw):
        if row[0] in reports or date.fromisoformat(row[1]).year != 2025:
            raise ValueError("Expected unique report numbers and 2025 occurrence dates")
        # Match Strange Skies search.mjs across report, orphan and aircraft labels.
        labels = row[17] + row[18] + row[20] + [pair for aircraft in row[19] for pair in aircraft[9]]
        english = {pair[0] for pair in labels}
        tags = [key for key, label in LABELS.items() if label in english]
        reports[row[0]] = dict(date=row[1], airport=row[3], country=row[6], light=row[9], tags=tags)
    return dict(publisher="Transport Canada", dataset=SOURCE,
                licence="https://open.canada.ca/en/open-government-licence-canada",
                edition="Strange Skies, 2026-12-06. All locations, occurrence year 2025.",
                shard=BASE + "data/records-2025.json.gz", uncompressedSHA256=DIGEST,
                totalBeforeSelectingLabels=len(reports), labels=LABELS,
                note="One row per CADORS number matching at least one selected label. Labels can overlap.",
                reports={key: row for key, row in reports.items() if row["tags"]})


def mine(data):
    if data["labels"] != LABELS or data["uncompressedSHA256"] != DIGEST:
        raise ValueError("Check the selected labels and edition")
    groups = {key: [row for row in data["reports"].values() if key in row["tags"]] for key in LABELS}
    cards = []

    def cell(key, label, count, query=""):
        params = dict(year="2025", event=LABELS[key], q=query)
        return dict(label=label, value=f"{count:,}", url=BASE + "#" + urlencode(params))

    def add(key, title, fact, method, question, answer, others, *evidence):
        options = sorted([answer, *others], key=lambda x: sha256((key + x).encode()).digest())
        cards.append(dict(id="aviation-" + key, topic="Aviation reports", title=title, fact=fact,
                          method=method + " Count each CADORS number once per label across all locations. "
                          "Reports can carry several labels. These counts cannot measure risk per flight.",
                          question=question, answer=answer, options=options, evidence=list(evidence),
                          record=evidence[0]["url"], publisher="Transport Canada", source=SOURCE,
                          snapshot="2025 occurrence dates · Strange Skies, 6 December 2026 · Live records can change.",
                          input="https://coolcode.ca/facts/inputs/" + INPUT.name))

    animals, vehicles = len(groups["animal"]), len(groups["vehicle"])
    if animals <= vehicles:
        raise ValueError("Review the direction of the runway comparison")
    add("runway", "Animals and vehicles nearly tied",
        f"Transport Canada’s 2025 runway incursion reports tagged animals {animals} times and vehicles {vehicles} times.",
        "Subtract the vehicle count from the animal count. A runway incursion does not imply a collision.",
        "How many more 2025 CADORS reports carried the animal runway incursion label than the vehicle label?",
        str(animals - vehicles), ["12", "52", "102"],
        cell("animal", "Animal incursions", animals), cell("vehicle", "Vehicle incursions", vehicles))

    birds = groups["bird"]
    months = Counter(row["date"][5:7] for row in birds)
    if months.most_common(1)[0][0] != "08" or months["08"] == months.most_common(2)[1][1]:
        raise ValueError("Review the peak month")
    add("bird-month", "The busiest month for bird strike reports",
        f"Transport Canada recorded {months['08']} bird strike reports for August 2025 and {months['01']} for January.",
        "Group the bird strike reports by occurrence month. The month links narrow the search by date text. Check the occurrence date in each result.",
        "Which month had the most bird strike reports in the 2025 CADORS extract?",
        "August", ["January", "June", "October"],
        cell("bird", "Full year", len(birds)), cell("bird", "August", months["08"], '"2025-08"'),
        cell("bird", "January", months["01"], '"2025-01"'))

    special = groups["unusual"]
    light = Counter(row["light"] for row in special)
    if set(light) != {"Day", "Night"}:
        raise ValueError("Review daylight coverage")
    add("daylight", "Unusual sightings in daylight",
        f"Transport Canada marked {light['Day']} of {len(special)} reports in its combined balloon, meteor, rocket and CIRVIS/UFO category as daytime events in 2025.",
        "Read the light field in the saved extract. Transport Canada groups several kinds of observations under one label. The label alone cannot identify an object.",
        "How many 2025 reports in the combined balloon, meteor, rocket and CIRVIS/UFO category did CADORS mark as daytime events?",
        str(light["Day"]), ["7", "14", "49"],
        cell("unusual", "Combined category", len(special)), cell("unusual", "Day", light["Day"]),
        cell("unusual", "Night", light["Night"]))

    airports = Counter(row["airport"] for row in birds)
    add("airports", "Bird strike reports at two airports",
        f"Among 2025 CADORS bird strike reports, {airports['CYVR']} listed Vancouver International and {airports['CYUL']} listed Montréal Trudeau.",
        "Match the airport field exactly to CYVR or CYUL. The live search returns extra matches because it also checks other fields. Traffic volumes differ between airports.",
        "Which airport code appeared in the airport field of more 2025 CADORS bird strike reports, CYVR or CYUL?",
        "Vancouver (CYVR)", ["Montréal (CYUL)", "They tied", "Neither code appeared"],
        cell("bird", "Vancouver · CYVR", airports["CYVR"], "CYVR"),
        cell("bird", "Montréal · CYUL", airports["CYUL"], "CYUL"))
    if airports["CYVR"] <= airports["CYUL"]:
        raise ValueError("Review airport comparison")

    lightning = groups["lightning"]
    july = sum(row["date"].startswith("2025-07") for row in lightning)
    add("lightning", "Lightning in July",
        f"Transport Canada’s 2025 archive lists {len(lightning)} reports with a lightning weather label. July accounts for {july} of them.",
        "Select the exact weather label and count July occurrence dates. A lightning label does not establish that lightning struck an aircraft.",
        "How many of the 2025 CADORS reports tagged for lightning had a July occurrence date?",
        str(july), ["2", "12", "19"],
        cell("lightning", "Full year", len(lightning)), cell("lightning", "July", july, '"2025-07"'))

    canada = sum(row["country"] == "Canada" for row in special)
    missing = sum(not row["country"] for row in special)
    if canada + missing != len(special):
        raise ValueError("Review country coverage")
    add("country", "Why two searches can disagree",
        f"Of {len(special)} reports in the 2025 CADORS balloon, meteor, rocket and CIRVIS/UFO category, {canada} list Canada. The other {missing} leave the country blank.",
        "The explorer includes every country. The unusual observations series requires Canada in the country field. A blank field leaves the country unknown. The combined label cannot tell us which object someone saw.",
        "Why does the Canada-only series omit some 2025 reports in the combined unusual observations category?",
        "Their country field is blank", ["They all list the United States", "They occurred at night", "They lack a report number"],
        cell("unusual", "All locations", len(special)),
        dict(label="Country recorded as Canada", value=str(canada), url=BASE + "records/unusual-observations/"),
        cell("unusual", "Country blank", missing))
    return cards


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--shard", type=Path, help="Re-extract the pinned records-2025.json.gz")
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    data = extract(args.shard) if args.shard else json.loads(INPUT.read_text())
    outputs = {OUTPUT: mine(data)}
    if args.shard:
        outputs[INPUT] = data
    for path, value in outputs.items():
        if path == INPUT:
            # One line per report makes the public snapshot easy to scan and diff.
            meta = {k: v for k, v in value.items() if k != "reports"}
            lines = [f'    "{key}": ' + json.dumps(row, ensure_ascii=False, separators=(",", ":"))
                     for key, row in value["reports"].items()]
            text = json.dumps(meta, ensure_ascii=False, indent=2)[:-2] + ',\n  "reports": {\n'
            text += ",\n".join(lines) + "\n  }\n}\n"
        else:
            text = json.dumps(value, ensure_ascii=False, indent=2) + "\n"
        if args.check:
            if path.read_text() != text:
                raise SystemExit(f"Review {path}")
        else:
            path.write_text(text)
