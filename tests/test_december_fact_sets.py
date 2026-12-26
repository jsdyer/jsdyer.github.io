"""Check the five December 18 quiz sets and optionally replay the pinned tool revisions."""
import csv
import json
from decimal import Decimal
from pathlib import Path
import subprocess
import sys
import unittest
from urllib.parse import urlsplit

FACTS = Path(__file__).resolve().parents[1] / "facts"
sys.path.insert(0, str(FACTS.parent / "scripts"))
from measurement import record_owner
TOOLS = json.loads((FACTS.parent / "data/tools.json").read_text())
SUBJECTS = ("five-comparisons", "five-to-try", "nunavut-basket", "public-snapshots", "travel-records")
CARDS = {row["id"]: row for slug in SUBJECTS
         for row in json.loads((FACTS / "data" / (slug + ".json")).read_text())}


def evidence(key):
    return [e["value"] for e in CARDS[key]["evidence"]]


def numbers(key):
    return [Decimal(value.strip("$%").replace(",", "").removesuffix(" dates")) for value in evidence(key)]


class DecemberFacts(unittest.TestCase):
    def test_all_tools_have_an_opening(self):
        prompts = json.loads((FACTS / "prompts.json").read_text())
        records = list(CARDS.values())
        tools = {urlsplit(r["record"]).path.split("/")[1] for r in records}
        self.assertEqual(len(tools), 18)
        self.assertEqual({urlsplit(r["record"]).path.split("/")[1] for r in records
                          if r["id"] in prompts or r.get("browseQuestion")}, tools)
        for slug in SUBJECTS:
            rows = json.loads((FACTS / "data" / (slug + ".json")).read_text())
            self.assertEqual(len(rows), 5)
            for row in rows:
                tool = record_owner(FACTS.parent, TOOLS, row["record"])
                self.assertRegex(row["input"], rf"^https://github.com/jsdyer/{tool}/blob/[a-f0-9]{{40}}/")
                self.assertTrue(all(e["url"].startswith("https://") for e in row["evidence"]))

    def test_worked_answers(self):
        def answer(key, expected):
            self.assertEqual(CARDS[key]["answer"], str(expected), key)

        def difference(key):
            a, b = numbers(key)
            return abs(a - b)

        answer("compare-barrels", f"{468 - 268} L")
        answer("compare-plates", f"{Decimal('200.8') - Decimal('-182.6')} km/s")
        answer("compare-airports", f"{Decimal('24.6') - Decimal('16.0')} °C")
        answer("compare-render", f"{80 * 12 // 8} W")
        answer("compare-bike", f"${(100 + 5 * (2 * 1125 - 2110) - 420) // 5}")
        answer("snap-wineries", difference("snap-wineries"))
        total, *parts = numbers("snap-manufacturers")
        answer("snap-manufacturers", total - sum(parts))
        answer("snap-overlap", evidence("snap-overlap")[1])
        answer("snap-four-hours", f"{difference('snap-four-hours')} points")
        answer("snap-centres", evidence("snap-centres")[1])
        answer("travel-highway-three", difference("travel-highway-three"))
        answer("travel-peace-arch", difference("travel-peace-arch"))
        a, b, neither, total = numbers("travel-margaretsville")
        answer("travel-margaretsville", total - a - b - neither)
        answer("travel-mobile-rows", evidence("travel-mobile-rows")[1])
        self.assertEqual(evidence("travel-wharf"), ["F G", "Fl G 3s"])
        answer("travel-wharf", "Every 3 seconds")
        eggs = numbers("basket-eggs")
        answer("basket-eggs", " and ".join(str(y) for y, price in enumerate(eggs, 2013) if eggs.count(price) == 2))
        for key in ("basket-milk", "basket-bread"):
            answer(key, f"${difference(key)}")
        answer("basket-apples", evidence("basket-apples")[1])
        a, b = numbers("basket-potatoes")
        self.assertLess(a, b)
        answer("basket-potatoes", f"Arctic Bay by ${b - a}")
        answer("try-lighthouse", f"{150 * 18 / 1800} m")
        answer("try-fridge", f"Repair saves ${(1200 // 10 - 30) * 5 - 400}")
        answer("try-gamecube", evidence("try-gamecube")[0])
        answer("try-argyle", evidence("try-argyle")[2])
        answer("try-garry", evidence("try-garry")[1])


def replay(workspace):
    """Read historical blobs only. A newer working tree cannot change the expected edition."""
    def pinned(key):
        _, _, repo, _, sha, path = urlsplit(CARDS[key]["input"]).path.split("/", 5)
        data = subprocess.check_output(["git", "-C", workspace / repo, "show", sha + ":" + path])
        return json.loads(data) if path.endswith(".json") else data.decode()

    def check(key, actual):
        expected = numbers(key)
        if expected != actual:
            raise ValueError(f"{key} expected {expected}, got {actual}")

    weather = pinned("compare-airports")["stations"]
    highs = [weather[k]["days"][181][0] for k in ("1108447", "8202250")]
    if evidence("compare-airports") != [f"{v:.1f} °C" for v in highs]:
        raise ValueError("Check the July 1 maximum temperatures")
    plates = list(csv.DictReader(pinned("compare-plates").splitlines()))
    speeds = [r["helium_kms"] for r in plates if r["plate"] in ("7282", "7301")]
    if speeds != ["200.8", "-182.6"]:
        raise ValueError("Check Table A2")
    rain = pinned("compare-barrels")
    for i, station in enumerate(("1102912", "8202251")):
        days = next(s for s in rain["stations"] if s["id"] == station)["months"]["2025-07"]
        totals = []
        for capacity in (200, 400):
            stored = supplied = 0
            for mm in days:
                litres = 0 if mm == "T" else Decimal(str(mm)) * 50 * Decimal("0.8")
                stored = min(capacity, stored + litres)
                draw = min(stored, 20)
                stored -= draw
                supplied += draw
            totals.append(supplied)
        if tuple(totals) != [(268, 468), (600, 600)][i]:
            raise ValueError("Check the rain barrel simulation")
    if "watts: 80" not in pinned("compare-render") or "surprise:420" not in pinned("compare-bike"):
        raise ValueError("Check the published example inputs")

    licences = pinned("snap-wineries")["rows"]
    check("snap-wineries", [len({r[0] for r in licences if r[2] == "Winery" and r[4].strip().upper() == city})
                            for city in ("KELOWNA", "LANGLEY")])
    check("snap-manufacturers", [len({r[0] for r in licences if r[idx] == label}) for idx, label in
                                 ((1, "Manufacturer"), (2, "Winery"), (2, "Brewery"), (2, "Distillery"))])
    care = next(e for e in pinned("snap-overlap")["editions"] if e["month"] == "2025-12")
    check("snap-overlap", [care["dated"], care["overlap"]["shared"]])
    ssc = list(csv.DictReader(pinned("snap-four-hours").splitlines()))
    check("snap-four-hours", [Decimal(r["Monthly Value"].strip("%")) for r in ssc
                               if "under SSC control" in r["Metric"] and r["Date"] in ("31/10/2025", "31/10/2026")])
    centres = [r for r in ssc if "impacting legacy data centre" in r["Metric"] and r["Fiscal Year"] == "2026-2027"]
    check("snap-centres", [sum(int(r["Monthly Value"]) for r in centres), int(centres[-1]["Cumulative YTD"])])
    road = pinned("travel-highway-three")["years"]
    check("travel-highway-three", [road[y]["roads"]["route:Highway 3"]["11"]["closed"][0] for y in ("2021", "2025")])
    standards = pinned("travel-peace-arch")
    port = next(p for p in standards["ports"] if p["name"] == "Douglas (Peace Arch)")
    check("travel-peace-arch", [Decimal(port["values"][standards["months"].index(m)]) / 100
                                for m in ("2024-08", "2025-08")])
    ns = next(e["regions"]["NS"] for e in pinned("travel-mobile-rows") if e["regions"]["NS"]["fileDate"] == "2026-12-03")
    check("travel-mobile-rows", [ns["rows"], ns["segments"]])
    text = pinned("travel-margaretsville")
    for n, phrase in zip(numbers("travel-margaretsville"), ("listed Eastlink without", "listed Rogers without", "listed neither", "segments with")):
        if f"{n} {phrase}" not in text:
            raise ValueError("Check the Margaretsville comparison")
    lights = pinned("travel-wharf")
    for issue, page, rhythm, period in [("2009", 68, "F", None), ("2023-08", 82, "Fl", 3)]:
        col = next(j for j, e in enumerate(lights["editions"]) if e["issue"] == issue)
        row = next(r for r in lights["lights"]["486"] if r["pages"][col] == page)
        if (row["rhythm"], row["period"], row["colour"]) != (rhythm, period, "G"):
            raise ValueError("Check LL 486 in " + issue)
    nu = pinned("basket-eggs")
    for key, pos in [("basket-eggs", 2), ("basket-milk", 0), ("basket-bread", 16),
                     ("basket-apples", 17), ("basket-potatoes", 20)]:
        values = []
        for item in CARDS[key]["evidence"]:
            label, cell = item["label"].split(" · ")
            place, year = label.rsplit(" ", 1)
            data = nu["years"][year]
            row = data["places"][place]
            if cell != row["column"] + str(5 + pos) or item["url"] != nu["sources"][data["source"]]["workbook"]:
                raise ValueError("Check worksheet references for " + key)
            values.append(Decimal(row["prices"][pos]) / 100)
        check(key, values)


if __name__ == "__main__":
    if sys.argv[1:2] == ["--workspace"]:
        replay(Path(sys.argv[2]))
        del sys.argv[1:3]
    unittest.main()
