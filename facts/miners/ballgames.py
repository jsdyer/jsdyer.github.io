"""Verify four 1990s game rows and derive three Canadian baseball questions."""
import argparse
import csv
from hashlib import sha256
import io
import json
from pathlib import Path
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1]
ORIGIN = "https://coolcode.ca"
INPUT = ROOT / "inputs/ballgames-2026-12-18.json"
OUTPUT = ROOT / "data/ballgames.json"
ARCHIVE = "https://www.retrosheet.org/gamelogs/gl1990_99.zip"
DIGEST = "ecb10a5813a9dc32384b1750356517e52f5a30174ba2a9d41ee2f51f0664988f"
PARKS = "https://www.retrosheet.org/ballparks.zip"
PARK_DIGEST = "4588225047e5fa6212f11248fff2d89bf250377e2354ff05cf9cd2222144af16"
NOTICE = ('The information used here was obtained free of charge from and is copyrighted by '
          'Retrosheet. Interested parties may contact Retrosheet at "www.retrosheet.org".')
KEYS = ("OAK199604010", "TOR199706300", "TOR199707010", "TOR199707020")


def extract(path, parks):
    raw = path.read_bytes()
    if sha256(raw).hexdigest() != DIGEST:
        raise ValueError("Review changes against the December 18 edition first")
    games = {}
    with ZipFile(io.BytesIO(raw)) as z:
        for year in (1996, 1997):
            with io.TextIOWrapper(z.open(f"gl{year}.txt"), encoding="latin-1", newline="") as text:
                for r in csv.reader(text, strict=True):
                    key = r[6] + r[0] + r[1]
                    if key not in KEYS:
                        continue
                    if key in games or len(r) != 161 or len(r[19]) != len(r[20]):
                        raise ValueError(f"Unexpected row for {key}")
                    # All selected line scores contain one digit per inning.
                    runs = [int(r[9]), int(r[10])]
                    if [sum(map(int, line)) for line in r[19:21]] != runs:
                        raise ValueError(f"Unexpected inning scores for {key}")
                    games[key] = dict(away=r[3], home=r[6], runs=runs, park=r[16],
                                      attendance=int(r[17]), lines=r[19:21])
    if set(games) != set(KEYS):
        raise ValueError("Missing game")
    listing = parks.read_bytes()
    if sha256(listing).hexdigest() != PARK_DIGEST:
        raise ValueError("Review the ballpark directory edition first")
    with ZipFile(io.BytesIO(listing)) as z:
        with io.TextIOWrapper(z.open("ballparks.csv"), encoding="latin-1", newline="") as text:
            sites = {row[0]: row[1:5] for row in csv.reader(text, strict=True)
                     if row and row[0] in {"LAS01", "TOR02"}}
    return dict(notice=NOTICE, retrieved="2026-12-18", archive=ARCHIVE, sha256=DIGEST,
                parks_archive=PARKS, parks_sha256=PARK_DIGEST, sites=sites, games=games)


def record(key):
    return f"{ORIGIN}/ballparkdiary/#game={key}"


def box(key):
    club, year, day = key[:3], key[3:7], key[7:]
    return f"https://www.retrosheet.org/boxesetc/{year}/B{day}{club}{year}.htm"


def cards(data):
    vegas, june, july, extra = KEYS
    a, b, c, d = [data["games"][key] for key in KEYS]
    difference = c["attendance"] - b["attendance"]
    innings = len(d["lines"][0])
    if (data["notice"] != NOTICE or data["sha256"] != DIGEST
            or data["parks_sha256"] != PARK_DIGEST
            or data["sites"][a["park"]][:3] != ["Cashman Field", "", "Las Vegas"]
            or data["sites"]["TOR02"][1:3] != ["Skydome", "Toronto"]
            or a["park"] != "LAS01" or a["runs"] != [9, 6] or a["away"] != "TOR"
            or any(g["away"] != "MON" or g["home"] != "TOR" or g["park"] != "TOR02" for g in (b, c, d))
            or b["runs"] != c["runs"] or c["runs"] != [2, 1] or difference != 13006
            or d["runs"] != [6, 7] or innings != 13 or d["lines"][1][-1] != "1"):
        raise ValueError("Recheck the quiz choices and game descriptions")

    def card(name, key, title, fact, question, choices, method, evidence):
        return dict(id="ballgames-" + name, topic="Blue Jays and Expos", title=title, fact=fact,
                    question=question, options=choices, answer=choices[0], method=method,
                    publisher="Retrosheet box score", source=box(key), record=record(key),
                    input=f"{ORIGIN}/facts/inputs/{INPUT.name}",
                    snapshot="Retrosheet regular-season game logs, 1990–99. Retrieved December 18, 2026. " + NOTICE,
                    evidence=[dict(label=label, value=value, url=box(k) if k else PARKS) for k, label, value in evidence])

    return [
        card("crowd", july, "Same score, different crowd",
             f"Montréal beat Toronto 2–1 on both June 30 and July 1, 1997. The Canada Day crowd at SkyDome was {difference:,} larger.",
             "The Expos beat Toronto 2–1 twice in two days in 1997. How much did attendance rise on Canada Day?",
             [f"{difference:,}", "3,006", "10,306", "23,006"],
             "Compare MON at TOR on the two dates in gl1997.txt. Subtract June 30 attendance (field 18) from July 1. Fields 10 and 11 give the final scores.",
             [(june, "June 30 attendance", f"{b['attendance']:,}"),
              (july, "July 1 attendance", f"{c['attendance']:,}")]),
        card("innings", extra, "A long night for the Canadian rivals",
             f"On July 2, 1997, it took {innings} innings for the Blue Jays to beat the Expos 7–6. Toronto scored the winning run in the bottom of the last inning.",
             "How many innings did the Blue Jays and Expos play at SkyDome on July 2, 1997?",
             [str(innings), "9", "11", "15"],
             "Read the MON and TOR line scores in fields 20 and 21 of gl1997.txt for July 2. Each digit here gives one inning’s runs. The clubs were tied after 12.",
             [(extra, "Montréal by inning", d["lines"][0]), (extra, "Toronto by inning", d["lines"][1])]),
        card("venue", vegas, "Oakland’s home game in Nevada",
             "Oakland was the home team when the Blue Jays won 9–6 on April 1, 1996. The teams played at Cashman Field in Las Vegas.",
             "Which city hosted the Blue Jays’ April 1, 1996 game against Oakland?",
             ["Las Vegas", "Oakland", "Toronto", "Phoenix"],
             "In gl1996.txt, find TOR at OAK on April 1. Read the park code in field 17 separately from the home club in field 7. Match LAS01 to Cashman Field in the Retrosheet ballpark directory.",
             [(vegas, "Home team", "Oakland Athletics"), (None, "Ballpark directory · LAS01", "Cashman Field"),
              (vegas, "Reported attendance", f"{a['attendance']:,}")])
    ]


def output(path, data, check):
    text = json.dumps(data, ensure_ascii=False, indent=2) + "\n"
    if check:
        if path.read_text(encoding="utf-8") != text:
            raise ValueError(f"Unexpected change in {path.name}")
    else:
        path.write_text(text, encoding="utf-8")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    parser.add_argument("--archive", type=Path, help="Original gl1990_99.zip from Retrosheet")
    parser.add_argument("--parks", type=Path, help="Matching ballparks.zip from Retrosheet")
    args = parser.parse_args()
    if bool(args.archive) != bool(args.parks):
        parser.error("Use both --archive and --parks to check the original records")
    if args.archive:
        output(INPUT, extract(args.archive, args.parks), args.check)
    output(OUTPUT, cards(json.loads(INPUT.read_text(encoding="utf-8"))), args.check)
