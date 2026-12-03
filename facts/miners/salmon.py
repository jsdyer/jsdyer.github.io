"""Mine Pacific salmon facts from Salmon Lines' pinned DFO NuSEDS snapshot.

At the hub root run `python3 facts/miners/salmon.py` to fetch the pinned inputs,
or `python3 facts/miners/salmon.py --checkout ../round-salmonlines` for an offline build.
Append `--check` to either command to compare the output with the checked-in deck.
"""
import argparse
from concurrent.futures import ThreadPoolExecutor
import gzip
from hashlib import sha256
from itertools import groupby
import json
from pathlib import Path
from random import Random
from statistics import median
from urllib.request import urlopen


OUT = Path(__file__).resolve().parents[1] / "data" / "salmon.json"
COMMIT = "13a0e292a97fa9139311c305edf539aa9d02edb5"
RAW = f"https://raw.githubusercontent.com/jsdyer/salmonlines/{COMMIT}/snapshot/"
DIGEST = "17a00cd93d02a9e7c2ceb8c74588a93392f20de9f9b39b01e2451680ec7ea15b"
PROFILE = "https://coolcode.ca/salmonlines/series/"
FIRST, LAST = 2000, 2025
SPAN = f"{FIRST}–{LAST}"
ADULT = "natural adult spawner estimate"
COVERAGE = "Use numerical estimates only, retaining explicit zeros. Survey effort and methods can change between seasons."

# Short labels preserve the river and named run. Each ID is one DFO population/waterbody pair.
NAMES = {
    "46239-220": "Adams River late sockeye", "46246-220": "Adams River Chinook Run 1",
    "51710-957": "Koeye River sockeye", "40021-1208": "Cowichan River chum",
    "41434-1369": "Conuma River pink salmon", "52625-1112": "Nimpkish River sockeye Run 1",
    "46893-291": "Horsefly River summer sockeye", "696-62": "Chilliwack River fall Chinook",
    "41438-1369": "Conuma River Chinook", "40024-1208": "Cowichan River fall Chinook",
    "49209-561": "Nanika River sockeye", "46843-286": "Chilko River summer sockeye",
    "41432-1369": "Conuma River coho", "46845-286": "Chilko River coho",
    "46895-291": "Horsefly River coho", "41436-1369": "Conuma River chum",
    "46328-229": "Seymour River early summer sockeye", "46329-229": "Seymour River late sockeye",
    "48113-621": "Bear River Chinook near Smithers",
}


def inputs(checkout):
    files = sorted(["source.json", "index.json.gz", *(f"observations-{i}.json.gz" for i in range(16))])

    def read(name):
        if checkout:
            return (checkout / "snapshot" / name).read_bytes()
        with urlopen(RAW + name, timeout=45) as response:
            return response.read()

    with ThreadPoolExecutor(max_workers=5) as pool:
        payloads = dict(zip(files, pool.map(read, files)))
    if sha256(b"".join(payloads.values())).hexdigest() != DIGEST:
        raise ValueError("Expected the pinned Salmon Lines edition")
    input_index = {row[0]: row for row in json.loads(gzip.decompress(payloads['index.json.gz']))}
    series = {}
    for key in NAMES:
        shard = shard_file(key)
        if shard not in series:
            series[shard] = json.loads(gzip.decompress(payloads[shard]))
    rows = {key: {r[0]: r for r in series[shard_file(key)][key] if FIRST <= r[0] <= LAST} for key in NAMES}
    return json.loads(payloads['source.json']), input_index, rows


def shard_file(key):
    return f"observations-{int(key.split('-')[0]) % 16}.json.gz"


def profile(key, year):
    return f"{PROFILE}{key}/?year={year}#survey-strips"


def num(value):
    return f"{value:,.3f}".rstrip("0").rstrip(".")


def adults(rows, key):
    return {year: row[1] for year, row in rows[key].items() if row[1] is not None}


def evidence(key, year, value, label="natural adult spawners"):
    return {"label": f"{NAMES[key]} · {year} · {label}", "value": num(value), "url": profile(key, year)}


def year_options(year, years):
    others = sorted(set(years) - {year}, key=lambda y: (abs(y - year), y))
    return [str(y) for y in others[:3]]


def card(meta, slug, key, year, title, fact, question, answer, choices, method, proof):
    options = list(dict.fromkeys([answer, *choices]))[:4]
    if len(options) != 4 or not 2 <= len(proof) <= 6:
        raise ValueError(f"Invalid choices or evidence for {slug}")
    Random(slug).shuffle(options)
    return dict(id="salmon-" + slug, topic="Salmon", title=title, fact=fact, question=question,
                answer=answer, options=options, method=method, record=profile(key, year),
                source=meta['url'], publisher="Fisheries and Oceans Canada (DFO)", evidence=proof,
                snapshot="DFO NuSEDS · " + meta['edition'], input=RAW + shard_file(key))


def peaks(meta, rows):
    cards = []
    for key, ask_year in [("51710-957", True), ("40021-1208", False), ("41434-1369", True),
                          ("52625-1112", False), ("46246-220", True)]:
        r = adults(rows, key)
        ranked = sorted(r, key=r.get, reverse=True)
        year = ranked[0]
        assert r[year] > r[ranked[1]]
        name = NAMES[key]
        answer = str(year) if ask_year else num(r[year])
        question = (f"Which DFO analysis year had the highest {ADULT} for {name} in {SPAN}?" if ask_year else
                    f"What was the highest {ADULT} DFO published for {name} in {SPAN}?")
        choices = year_options(year, r) if ask_year else [num(r[year] * n // 100) for n in [110, 85, 125]]
        cards.append(card(meta, f"peak-{key}", key, year, f"{name} peaked at an estimated {num(r[year])} adults",
                          f"DFO estimated {num(r[year])} adults spawning naturally in {year}, the highest of the {len(r)} numerical estimates for {name} in {SPAN}.",
                          question, answer, choices, f"Rank the {ADULT} for this population and waterbody by DFO analysis year. " + COVERAGE,
                          [evidence(key, y, r[y]) for y in ranked[:4]]))
    return cards


def changes(meta, rows):
    cards = []
    for key, sign in [("46893-291", 1), ("696-62", -1), ("41438-1369", 1)]:
        r = adults(rows, key)
        pairs = sorted(((sign * (v - r[y-1]), y) for y, v in r.items() if y-1 in r), reverse=True)
        (change, year), runner = pairs[:2]
        assert change > runner[0] and change > 0
        word = "rise" if sign == 1 else "drop"
        name = NAMES[key]
        candidates = [f"{y - 1}–{y}" for _, y in pairs[1:4]]
        proof = [evidence(key, y, r[y]) for y in (year-1, year, runner[1]-1, runner[1])]
        cards.append(card(meta, f"change-{key}", key, year, f"A one-year {word} of {num(change)} for {name}",
                          f"The largest one-year {word} in the {ADULT} for {name} was {num(change)}, from {num(r[year-1])} in {year-1} to {num(r[year])} in {year}. DFO had {len(pairs)} consecutive-year pairs in {SPAN}.",
                          f"Which pair of consecutive DFO years saw the biggest {word} in the {ADULT} for {name} in {SPAN}?",
                          f"{year-1}–{year}", candidates, f"Subtract the earlier estimate from the later one for adjacent analysis years on the same measure. Gaps break a pair. " + COVERAGE, proof))
    return cards


def streaks(meta, rows):
    cards = []
    for key, floor in [("40024-1208", 17000), ("49209-561", 10000), ("46843-286", 500000), ("41432-1369", 10000)]:
        r = adults(rows, key)
        groups = [list(g) for high, g in groupby(range(FIRST, LAST+1), lambda y: y in r and r[y] >= floor) if high]
        groups.sort(key=len, reverse=True)
        best = groups[0]
        assert len(groups) == 1 or len(best) > len(groups[1])
        n = len(best)
        start, end = best[0], best[-1]
        candidates = [f"{i} years" for i in (n+1, n-1, n+3)]
        # For long streaks, link the ends, lowest included estimate, and the observations just outside the run.
        within = set(best) if n <= 4 else {start, end, min(best, key=r.get)}
        proof_years = sorted(within | {y for y in (start-1, end+1) if y in r})
        name = NAMES[key]
        cards.append(card(meta, f"streak-{key}", key, start, f"{name} stayed at or above {num(floor)} for {n} years",
                          f"From {start} through {end}, the {ADULT} for {name} was at least {num(floor)} each year. This was the longest such run among {len(r)} numeric estimates in {SPAN}.",
                          f"For how many consecutive years did the {ADULT} for {name} stay at or above {num(floor)} at its longest stretch in {SPAN}?",
                          f"{n} years", candidates, f"Count consecutive DFO analysis years at or above {num(floor)} on this measure. A missing year, blank or lower value ends a run. " + COVERAGE,
                          [evidence(key, y, r[y]) for y in proof_years]))
    return cards


def comparisons(meta, index, rows):
    cards = []
    for a, b, ask_count in [("46845-286", "46895-291", False), ("40021-1208", "41436-1369", True),
                            ("46328-229", "46329-229", False)]:
        ra, rb = adults(rows, a), adults(rows, b)
        assert index[a][3] == index[b][3]
        years = sorted(ra.keys() & rb.keys())
        ranked = sorted(years, key=lambda y: abs(ra[y] - rb[y]), reverse=True)
        name_a, name_b = NAMES[a], NAMES[b]
        first, second = ranked[:2]
        proof = [evidence(k, y, r[y]) for y in (first, second) for k, r in ((a, ra), (b, rb))]
        method = f"Match DFO analysis years with numerical natural adult spawner estimates at both named populations. {COVERAGE}"
        if ask_count:
            wins = sum(ra[y] > rb[y] for y in years)
            fact = f"The {ADULT} was higher for {name_a} than for {name_b} in {wins} of {len(years)} years with both values in {SPAN}. The largest gap was in {first}, at {num(ra[first])} versus {num(rb[first])}."
            title = f"Cowichan’s chum estimate led in {wins} matched years"
            question = f"In how many of {len(years)} comparable years in {SPAN} did the {ADULT} for {name_a} exceed that for {name_b}?"
            answer, choices = str(wins), [str(wins-i) for i in (4, 7, 11)]
            method += " Count strictly higher estimates, leaving ties out of that count."
        else:
            gap = abs(ra[first]-rb[first])
            assert gap > abs(ra[second]-rb[second])
            pair = "The two Seymour sockeye runs" if a == "46328-229" else "Chilko and Horsefly coho estimates"
            title = f"{pair} were furthest apart in {first}"
            fact = f"In {first}, DFO estimated {num(ra[first])} natural adult spawners for {name_a} and {num(rb[first])} for {name_b}. Their gap of {num(gap)} was the largest in {len(years)} matched years in {SPAN}."
            question = f"In which year was the gap between natural adult spawner estimates for {name_a} and {name_b} largest in {SPAN}?"
            answer, choices = str(first), year_options(first, years)
            method += " Rank the absolute difference between the two estimates."
        cards.append(card(meta, f"paired-{a}-{b}", a, first, title, fact, question, answer, choices, method, proof))
    return cards


def medians(meta, rows):
    cards = []
    for key in ("48113-621", "46328-229", "40024-1208"):
        r = adults(rows, key)
        blocks = [list(range(start, start+5)) for start in (2000, 2020)]
        middle = [sorted(ys, key=r.__getitem__)[2] for ys in blocks]
        first, recent = (r[y] for y in middle)
        assert [first, recent] == [median([r[y] for y in years]) for years in blocks]
        delta = abs(recent-first)
        direction = "higher" if recent > first else "lower"
        name = NAMES[key]
        # These date links lead to the observed middle value in each complete five-year block.
        proof = [{"label": f"{ys[0]}–{ys[-1]} · adult estimates in year order",
                  "value": " · ".join(num(r[y]) for y in ys), "url": profile(key, ys[0])} for ys in blocks]
        proof += [evidence(key, y, r[y], "middle of the five adult estimates") for y in middle]
        cards.append(card(meta, f"medians-{key}", key, middle[1], f"The five-year median for {name} was {num(delta)} {direction}",
                          f"For {name}, the median {ADULT} was {num(first)} in 2000–2004 and {num(recent)} in 2020–2024. Each period has five published estimates.",
                          f"What was the median {ADULT} for {name} in 2020–2024?",
                          num(recent), [num(first), num(delta), num(max(r[y] for y in blocks[1]))],
                          "Sort each period’s five adult estimates from lowest to highest and take the middle one. Both five-year windows must be complete. " + COVERAGE, proof))
    return cards


def close_readings(meta, rows):
    out = []
    a = "46239-220"
    r = adults(rows, a)
    ranked = sorted(r, key=r.get, reverse=True)
    top = sorted(ranked[:4])
    gaps = {y-x for x, y in zip(top, top[1:])}
    assert len(gaps) == 1 and r[ranked[3]] > r[ranked[4]]
    gap = gaps.pop()
    out.append(card(meta, "adams-four-peaks", a, top[0], f"The four biggest Adams River late sockeye estimates fell {gap} years apart",
                    f"The four highest natural adult spawner estimates in the {SPAN} Adams River late sockeye series fell in {top[0]}, {top[1]}, {top[2]} and {top[3]}. Each date was {gap} years after the one before it.",
                    f"How far apart were the four highest natural adult spawner estimates for Adams River late sockeye when ordered by date in {SPAN}?",
                    f"{gap} years", ["2 years", "3 years", "5 years"], f"Rank the {len(r)} observed estimates, take the four largest, order their years by date and subtract adjacent dates. " + COVERAGE,
                    [evidence(a, y, r[y]) for y in top]))
    pink = "41434-1369"
    first, second = (rows[pink][y] for y in (2012, 2017))
    assert meta['presence'][first[5]] == meta['presence'][second[5]] == 'NONE OBSERVED'
    assert first[1] is None and second[1] == 0
    year = second[0]
    out.append(card(meta, "pink-blank-and-zero", pink, year, "Two Conuma pink salmon surveys, one numerical zero",
                    f"In {first[0]} and {year}, DFO recorded ‘none observed’ for adult presence in the Conuma River pink salmon series. The adult spawner estimate was blank in {first[0]} and explicitly zero in {year}.",
                    f"Which of these Conuma River pink salmon analysis years had a published natural adult spawner estimate of zero?",
                    str(year), [str(y) for y in (first[0], 2016, 2019)], "Read the adult-presence field separately from the numerical estimate. A survey reporting no adults can leave the estimate blank.",
                    [{"label": f"{first[0]} · natural adult spawners", "value": "No estimate", "url": profile(pink, first[0])},
                     evidence(pink, year, second[1])]))
    for key, year, measure, label in [(a, 2024, 2, "total natural spawner"),
                                     ("40024-1208", 2025, 3, "total return to river")]:
        row = rows[key][year]
        name = NAMES[key]
        all_fields = ["natural adult spawners", "total natural spawners", "total return to river"]
        if measure == 2:
            options = [row[1], rows[key][year-1][1], row[2]-row[1]]
            title = f"{num(row[1])} adults and {num(row[2])} total natural spawners on the Adams River"
            fact = f"DFO estimated {num(row[1])} naturally spawning adults for {name} in {year}. Its total natural spawner estimate, which also includes jacks, was {num(row[2])}."
        else:
            options = [row[1], row[2], rows[key][year-1][3]]
            title = f"Three estimates for the same {name} season"
            fact = f"For {name} in {year}, DFO estimated {num(row[1])} natural adult spawners, {num(row[2])} total natural spawners including jacks, and a total return to river of {num(row[3])}."
        out.append(card(meta, f"measures-{key}", key, year, title, fact,
                        f"What was DFO’s {label} estimate for {name} in {year}?", num(row[measure]), [num(v) for v in options],
                        "Read the separately named fields in the same population, waterbody and analysis year. Total natural spawners include jacks. Total return to river is a broader freshwater measure that can include broodstock and other removals.",
                        [evidence(key, year, row[i], all_fields[i-1]) for i in range(1,measure+1)]))
    return out


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--checkout", type=Path)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    meta, index, rows = inputs(args.checkout)
    cards = peaks(meta, rows) + changes(meta, rows) + streaks(meta, rows) + comparisons(meta, index, rows) + medians(meta, rows) + close_readings(meta, rows)
    if len({c['id'] for c in cards}) != len(cards):
        raise ValueError("Repeated fact ID")
    content = json.dumps(cards, ensure_ascii=False, indent=2) + "\n"
    if args.check:
        if OUT.read_text(encoding="utf-8") != content:
            raise SystemExit("Salmon facts differ from pinned source.")
    else:
        OUT.parent.mkdir(parents=True, exist_ok=True)
        OUT.write_text(content, encoding="utf-8")
    print(f"{len(cards)} salmon facts")


if __name__ == "__main__":
    main()
