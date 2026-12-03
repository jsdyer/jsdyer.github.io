"""Mine reported shipping-point deliveries from one Canadian Grain Commission edition.

From the hub root: python3 facts/miners/grain.py [--check]
Offline: python3 facts/miners/grain.py --csv /path/to/2024-25-grain-deliv-prairie-points.csv --check
Updating the edition requires reviewing the SHA-256, edition, linked tool snapshot and case selections.
Decimal kilotonnes are converted to integer kg before any ranking, addition or subtraction.
"""
import argparse
import csv
from collections import defaultdict
from decimal import Decimal
from fractions import Fraction
from hashlib import sha256
from io import StringIO
import json
from pathlib import Path
import re
from urllib.parse import urlencode
from urllib.request import urlopen

SOURCE = ("https://www.canada.ca/content/dam/cgc-ccg/documents/statistiques-statistics/"
          "grain-deliveries-prairie-points/2024-25-grain-deliv-prairie-points.csv")
DIGEST = "2d9cd0a8afbb2ee78bd7876b667ed50208b6d6d745110100a90e04ffc796d78c"
SNAPSHOT_URL = ("https://raw.githubusercontent.com/jsdyer/prairiegrain/"
                "efa356d7f11d7085c2c890d58d7d7137067a48e4/web/data/grain.json")
DEST = Path(__file__).resolve().parents[1] / "data" / "grain.json"
AB, MB, SK = "Alberta", "Manitoba", "Saskatchewan"
DISPLAY = {"Amber Durum": "amber durum", "Oat": "oats", "Faba bean": "faba beans",
           "Lentil": "lentils", "Sunflower": "sunflower seed", "Chick Peas": "chickpeas"}


def crop_label(crop):
    return DISPLAY.get(crop, crop.lower())


def year_label(year):
    return year[:4] + "–" + year[-2:]


def mass(kg):
    return f"{Decimal(kg) / 1000:,.3f}".rstrip("0").rstrip(".") + " t"


def whole(kg):
    return f"{Decimal(kg) / 1000:,.0f}"


def link(province, a, b, year, crop=None):
    params = {"a": f"{province}/{a}", "b": f"{province}/{b}", "year": year}
    if crop:
        params["crop"] = crop
    return "https://coolcode.ca/prairiegrain/?" + urlencode(params) + ("#province-ledger" if crop else "#comparison")


def rank(values):
    return sorted(values, key=lambda name: (-values[name], name))


def unique_first(values):
    names = rank(values)
    if not names or (len(names) > 1 and values[names[0]] == values[names[1]]):
        return None
    return names[0]


def evidence(label, value, url):
    return {"label": label, "value": value, "url": url}


class Archive:
    def __init__(self, raw):
        if sha256(raw).hexdigest() != DIGEST:
            raise ValueError("Unexpected Prairie Grain source edition or bytes")
        self.reports = defaultdict(dict)
        self.crops_at = defaultdict(dict)
        for row in csv.DictReader(StringIO(raw.decode("utf-8-sig"))):
            province = row["Province"].strip()
            # Matches Prairie Grain's station-key normalization.
            station = row["Station"].strip().upper().title()
            year, crop = row["crop_year"], row["grain"]
            kg = Decimal(row["deliveries_kT"]) * 1_000_000
            reports = self.reports[province, crop, year]
            if kg != int(kg) or kg < 0 or station in reports:
                raise ValueError(f"Unexpected quantity or duplicate station: {row}")
            reports[station] = int(kg)
            self.crops_at[province, station, year][crop] = int(kg)
        self.years = sorted({year for _, _, year in self.reports})
        self.crops = sorted({crop for _, crop, _ in self.reports})
        self.latest = self.years[-1]
        self.facts = []

    def ledger(self, p, c, y):
        stations = rank(self.reports[p, c, y])
        return link(p, stations[0], stations[min(1, len(stations)-1)], y, c)

    def add(self, key, title, fact, method, question, answer, distractors, record, rows):
        options = list(dict.fromkeys([answer, *distractors]))[:4]
        if len(options) != 4:
            raise ValueError(f"Too few choices for {key}")
        slug = "grain-" + re.sub(r"[^a-z0-9]+", "-", key.lower()).strip("-")
        options.sort(key=lambda opt: sha256((slug + ":" + opt).encode()).digest())
        self.facts.append(dict(id=slug, topic="Prairie grain", title=title, fact=fact, method=method,
                               question=question, options=options, answer=answer, record=record,
                               source=SOURCE, publisher="Canadian Grain Commission", evidence=rows,
                               snapshot="Grain Deliveries at Prairie Points, 2024–25 edition (2006–07 to 2024–25)",
                               input=SNAPSHOT_URL))

    def concentration(self, p, c):
        y = self.latest
        reports = self.reports[p, c, y]
        leader = unique_first(reports)
        names = rank(reports)
        total = sum(reports.values())
        share = 100 * reports[leader] / total
        crop = crop_label(c)
        url = self.ledger(p, c, y)
        options = names + sorted(station for place, station, year in self.crops_at if (place, year) == (p, y))
        rows = [evidence(leader, mass(reports[leader]), url),
                evidence(f"All {len(names)} reporting points in {p}", mass(total), url)]
        if len(names) > 1:
            rows.append(evidence(f"Second: {names[1]}", mass(reports[names[1]]), url))
        self.add(f"{p}-{c}-share-{y}", f"{leader} handled {share:.1f}% of {p}’s reported {crop}",
                 f"In {year_label(y)}, {leader} led {len(names)} reporting {p} shipping points for {crop}. "
                 f"It handled {whole(reports[leader])} of the {whole(total)} tonnes reported in that province.",
                 "Sum this crop’s published station rows for the province and year. Divide the leading station’s "
                 "unrounded quantity by that sum. The percentage describes deliveries to reporting points.",
                 f"Which shipping point handled {share:.1f}% of {p}’s reported {crop} in {year_label(y)}?",
                 leader, options, url, rows)

    def streak(self, p, c):
        y = self.latest
        leader = unique_first(self.reports[p, c, y])
        years = []
        for year in reversed(self.years):
            rows = self.reports.get((p, c, year), {})
            if len(rows) < 2 or unique_first(rows) != leader:
                break
            years.insert(0, year)
        if len(years) < 3:
            raise ValueError(f"Short or tied streak: {p}/{c}")
        crop = crop_label(c)
        url = self.ledger(p, c, y)
        checkpoints = [years[0], years[len(years)//2], years[-1]]
        rows = []
        for yr in checkpoints:
            values = self.reports[p, c, yr]
            rows.append(evidence(f"{year_label(yr)} · {leader}", f"1 of {len(values)} · {mass(values[leader])}",
                                 self.ledger(p, c, yr)))
        self.add(f"{p}-{c}-streak", f"{leader} led {p} for {crop} across {len(years)} crop years",
                 f"{leader} ranked first for reported {crop} deliveries in {p} every crop year from "
                 f"{year_label(years[0])} through {year_label(y)}. In the last year shown it handled {whole(self.reports[p,c,y][leader])} tonnes.",
                 "Rank this crop’s published shipping points separately for every crop year. Count backwards "
                 "from 2024–25 while the same point is the sole leader and at least two points have records. "
                 "The evidence shows the first, middle and latest years of that run.",
                 f"For how many consecutive crop years through 2024–25 did {leader} rank first for reported deliveries of {crop} in {p}?",
                 str(len(years)), [str(n) for n in [len(years)-2, max(2, len(years)//2), 19, 13, 5, 4, 3]],
                 url, rows)

    def close_finish(self, p, y):
        races = {}
        for c in self.crops:
            values = self.reports.get((p, c, y), {})
            stations = rank(values)
            if len(stations) < 4 or values[stations[1]] < 10_000_000:
                continue
            a, b = (values[n] for n in stations[:2])
            races[c] = Fraction(a-b, a)
        by_gap = sorted(races, key=races.get)
        c = by_gap[0]
        values = self.reports[p, c, y]
        a, b, *_ = rank(values)
        if races[c] == races[by_gap[1]] or not races[c] or len({values[n] for n in rank(values)[:3]}) < 3:
            raise ValueError("Tied finish")
        crop = crop_label(c)
        url = self.ledger(p, c, y)
        pct = float(races[c]) * 100
        rows = [evidence(a, mass(values[a]), url), evidence(b, mass(values[b]), url)]
        rows.extend(evidence(f"{crop_label(g).capitalize()} · first-to-second gap", f"{100 * float(races[g]):.2f}%",
                             self.ledger(p, g, y)) for g in by_gap[:3])
        self.add(f"{p}-{y}-close-finish", f"{a} edged {b} by {whole(values[a]-values[b])} tonnes of {crop}",
                 f"In {year_label(y)}, {crop} had {p}’s closest first-to-second finish among {len(races)} qualifying crops. "
                 f"{a} and {b} were separated by {pct:.2f}% of the leader’s deliveries.",
                 "For crops with at least four published shipping points and at least 10,000 tonnes at the runner-up, "
                 "subtract second-place tonnes from first-place tonnes and divide by the first-place total. Rank these proportions.",
                 f"At {p} shipping points in {year_label(y)}, which crop had the closest top two by percentage "
                 "among crops with four or more reporting points and a runner-up at 10,000 tonnes or more?",
                 crop.capitalize(), [crop_label(g).capitalize() for g in by_gap], url, rows)

    def change_year(self, p, c, direction):
        growth = direction == "rise"
        series = {y: sum(self.reports[p, c, y].values()) for y in self.years if self.reports.get((p,c,y))}
        gaps = {b: series[b]-series[a] for a,b in zip(self.years, self.years[1:]) if a in series and b in series}
        ranked = sorted(gaps, key=gaps.get, reverse=growth)
        y = ranked[0]
        if gaps[y] == gaps[ranked[1]] or (gaps[y] > 0) != growth:
            raise ValueError("No unique directional change")
        prior = self.years[self.years.index(y) - 1]
        url = self.ledger(p, c, y)
        crop = crop_label(c)
        rows = [evidence(f"{year_label(yr)} · {p} total", mass(series[yr]), self.ledger(p, c, yr)) for yr in (prior, y)]
        rows.append(evidence("Year-over-year " + direction, mass(abs(gaps[y])), url))
        movement = "rose" if growth else "fell"
        self.add(f"{p}-{c}-largest-{direction}", f"{year_label(y)} brought {p}’s biggest {direction} in deliveries of {crop}",
                 f"Reported deliveries of {crop} in {p} {movement} by {whole(abs(gaps[y]))} tonnes from {year_label(prior)} to "
                 f"{year_label(y)}. It was the largest one-year {direction} by tonnage in the 19-year edition.",
                 f"Sum all published {p} station rows for this crop in each crop year. Compare totals only for "
                 f"adjacent years with entries in both ({len(gaps)} comparisons), using absolute tonnage changes in the stated direction.",
                 f"In which crop year was the largest year-over-year {direction} in tonnes of {crop} reported by {p}’s shipping points? "
                 "Use the 2006–07 to 2024–25 series.", year_label(y),
                 [year_label(yr) for yr in ranked], url, rows)

    def new_leader(self, p, c):
        old, new = self.years[-2:]
        before, after = self.reports[p,c,old], self.reports[p,c,new]
        a, b = unique_first(before), unique_first(after)
        if a is None or b is None or a == b:
            raise ValueError(f"No leadership change: {p}/{c}")
        rows = []
        for year, values in ((old, before), (new, after)):
            url = link(p, b, a, year, c)
            for st in (a, b):
                value = mass(values[st]) if st in values else "No published row"
                rows.append(evidence(f"{year_label(year)} · {st}", value, url))
        crop = crop_label(c)
        self.add(f"{p}-{c}-new-leader", f"{b} overtook {a} for the largest reported deliveries of {crop} in {p}",
                 f"{a} led {p}’s reporting points for {crop} in {year_label(old)}. In {year_label(new)}, "
                 f"{b} ranked first among {len(after)} reporting points with {whole(after[b])} tonnes.",
                 "Rank published station quantities separately for each year. A missing station row is labelled as such.",
                 f"{a} led {p} in reported deliveries of {crop} in {year_label(old)}. Which shipping point ranked first in {year_label(new)}?",
                 b, [a, *rank(after), *rank(before)], link(p, b, a, new, c), rows)

    def crop_switch(self, p, st):
        start, end = self.years[0], self.latest
        before, after = self.crops_at[p,st,start], self.crops_at[p,st,end]
        old, new = unique_first(before), unique_first(after)
        if not old or not new or old == new:
            raise ValueError("Point did not change its leading crop")
        comparison = next(k for k in rank(self.reports[p, new, end]) if k != st)
        rows = []
        for y, values in ((start, before), (end, after)):
            for c in (old, new):
                value = mass(values[c]) if c in values else "No published row"
                rows.append(evidence(f"{year_label(y)} · {crop_label(c)}", value, link(p, st, comparison, y)))
        self.add(f"{p}-{st}-crop-switch", f"{st}’s leading crop changed from {crop_label(old)} to {crop_label(new)}",
                 f"At {st} in {p}, {crop_label(old)} led in {year_label(start)} with {whole(before[old])} tonnes. "
                 f"By {year_label(end)}, {crop_label(new)} led with {whole(after[new])} tonnes.",
                 "Compare this station’s highest published crop quantity in the earliest and latest years of "
                 "the edition, keeping wheat and amber durum in their separate source categories.",
                 f"{crop_label(old).capitalize()} led deliveries at {st}, {p}, in {year_label(start)}. "
                 f"Which crop ranked first there in {year_label(end)}?", crop_label(new).capitalize(),
                 [crop_label(c).capitalize() for c in [old, *rank(after), *rank(before)]], link(p, st, comparison, end), rows)


def mine(raw):
    a = Archive(raw)
    for p, c in ((MB,"Sunflower"),(AB,"Corn"),(SK,"Canola"),(MB,"Peas"),(SK,"Flaxseed"),
                 (MB,"Canaryseed"),(AB,"Chick Peas"),(SK,"Mustard Seed")):
        a.concentration(p,c)
    for p, c in ((AB,"Canola"),(MB,"Barley"),(AB,"Oat"),(SK,"Chick Peas"),(AB,"Lentil"),(SK,"Soybeans")):
        a.streak(p,c)
    for p, y in ((AB,a.latest),(MB,"2019-2020"),(SK,"2013-2014"),(AB,"2013-2014"),(SK,a.latest),(MB,"2013-2014")):
        a.close_finish(p,y)
    for p, c, direction in ((AB,"Amber Durum","rise"),(MB,"Soybeans","fall"),(SK,"Wheat","fall"),(MB,"Wheat","rise"),
                            (SK,"Soybeans","rise"),(AB,"Canola","fall"),(SK,"Lentil","rise")):
        a.change_year(p,c,direction)
    for p, c in ((MB,"Canola"),(SK,"Amber Durum"),(AB,"Barley"),(SK,"Canaryseed"),(MB,"Oat"),(AB,"Peas")):
        a.new_leader(p,c)
    for p, st in ((MB,"Winnipeg"),(AB,"Lethbridge"),(SK,"Wilkie"),(SK,"Valparaiso"),(MB,"Rosser"),(AB,"Nampa")):
        a.crop_switch(p,st)
    return a.facts


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--csv", type=Path)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    if args.csv:
        raw = args.csv.read_bytes()
    else:
        with urlopen(SOURCE, timeout=40) as response:
            raw = response.read()
    facts = mine(raw)
    if len({row["id"] for row in facts}) != len(facts):
        raise ValueError("Duplicate fact ID")
    content = json.dumps(facts, ensure_ascii=False, indent=2) + "\n"
    if args.check:
        if DEST.read_text(encoding="utf-8") != content:
            parser.exit(1, "Saved facts differ from the pinned source.\n")
    else:
        DEST.write_text(content, encoding="utf-8")
    print(f"{len(facts)} Prairie Grain facts checked against the 2024–25 source edition")


if __name__ == "__main__":
    main()
