"""Reproduce Terminal Pulse facts from selected, pinned airport histories."""
import argparse
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
import json
from pathlib import Path
import subprocess
from urllib.parse import urlencode
from urllib.request import urlopen

REV = "15c5353b8a737c8a551847977b4ac6d75fb74d61"
DIGEST = "a408b4393abcf07a23e1f65b1ed29b930866b40edfc8aa7a6388a08ccafda980"
BASE = "https://coolcode.ca/terminalpulse/"
ROOT = Path(__file__).resolve().parents[1]
# A file may contain several airports. Select the exact series within each.
SERIES = {
    "YUL": (1, "annual-Montréal/Pierre Elliott Trudeau International, Quebec"),
    "YWG-month": (120, "monthly-Winnipeg/James Armstrong Richardson International, Manitoba"),
    "YHZ-month": (125, "monthly-Halifax/Robert L Stanfield International, Nova Scotia"),
    "YYJ": (193, "annual-Victoria International, British Columbia"),
    "YLW": (223, "annual-Kelowna, British Columbia"),
    "YYC": (225, "annual-Calgary International, Alberta"),
    "YWG": (237, "annual-Winnipeg/James Armstrong Richardson International, Manitoba"),
    "YHZ": (242, "annual-Halifax/Robert L Stanfield International, Nova Scotia"),
    "YYZ": (37, "annual-Toronto/Lester B Pearson International, Ontario"),
    "YVR": (56, "annual-Vancouver International, British Columbia"),
    "YOW": (81, "annual-Ottawa/Macdonald-Cartier International, Ontario"),
    "YEG": (97, "annual-Edmonton International, Alberta"),
}
NAMES = dict(YUL="Montréal Trudeau", YWG="Winnipeg", YHZ="Halifax Stanfield",
             YYJ="Victoria", YLW="Kelowna", YYC="Calgary", YYZ="Toronto Pearson",
             YVR="Vancouver", YOW="Ottawa", YEG="Edmonton")


def load(checkout):
    def read(pair):
        path = f"web/data/details/{pair[0]}.json"
        if checkout:
            return subprocess.check_output(["git", "-C", checkout, "show", f"{REV}:{path}"])
        with urlopen(f"https://raw.githubusercontent.com/jsdyer/terminalpulse/{REV}/{path}", timeout=60) as response:
            return response.read()

    with ThreadPoolExecutor(4) as pool:
        blobs = list(pool.map(read, SERIES.values()))
    if sha256(b"".join(blobs)).hexdigest() != DIGEST:
        raise ValueError("Review the pinned airport histories")
    histories = {}
    for (key, (_, name)), blob in zip(SERIES.items(), blobs):
        values = json.loads(blob)[name]
        history = {period: counts for period, *counts in values}
        if len(history) != len(values):
            raise ValueError(f"Duplicate period for {name}")
        histories[key] = history
    return histories


def mine(data):
    rows = []

    def count(code, period, sector=0):
        period = str(period)
        monthly = "-" in period
        key = code + ("-month" if monthly else "")
        value = data[key][period][sector]
        if type(value) is not int or value < 0:
            raise ValueError(f"Review {key} {period} sector {sector}")
        sector_name = ["total", "domestic", "transborder", "other international"][sector]
        if sector:
            url = BASE + "?" + urlencode(dict(group="Annual passenger movements", q=code))
        else:
            ranking = "screened-passenger-rankings" if monthly else "busiest-canadian-airports"
            url = BASE + f"results/{ranking}/?period={period}"
        return value, {"label": f"{NAMES[code]} · {period} · {sector_name}", "value": f"{value:,}", "url": url}, key

    def add(key, title, fact, method, question, answer, others, *cells):
        monthly = cells[0][2].endswith("-month")
        table = "23-10-0312-01" if monthly else "23-10-0253-01"
        measure = ("Monthly counts cover passengers screened at security. Month lengths differ." if monthly else
                   "Annual movements count passengers boarding and leaving aircraft. One person can count more than once.")
        files = ", ".join(f"{SERIES[key][0]}.json" for key in dict.fromkeys(cell[2] for cell in cells))
        options = [answer, *others]
        options.sort(key=lambda x: sha256((key + x).encode()).digest())
        if len(fact) > 160 or len(set(options)) != 4:
            raise ValueError(f"Review {key}")
        rows.append(dict(id="airports-" + key, topic="Airport traffic", title=title, fact=fact,
                         method=f"{method} {measure} The linked edition stores these figures in {files}.",
                         question=question, answer=answer, options=options, evidence=[c[1] for c in cells],
                         record=cells[0][1]["url"], publisher="Statistics Canada",
                         source="https://www150.statcan.gc.ca/t1/tbl1/en/tv.action?pid=" + table.replace("-", ""),
                         snapshot=f"Table {table} · Terminal Pulse edition checked 3 December 2026",
                         input=f"https://github.com/jsdyer/terminalpulse/tree/{REV}/web/data/details"))

    a, b = count("YWG", "2019-04"), count("YHZ", "2019-04")
    gap = a[0] - b[0]
    add("winnipeg-halifax", "A near tie at security",
        f"Winnipeg and Halifax each screened over 147,000 airport passengers in April 2019. Winnipeg finished just {gap:,} ahead.",
        "Subtract the Halifax count from Winnipeg’s in the April screening table.",
        "How many more passengers went through airport security in Winnipeg than in Halifax in April 2019?",
        f"{gap:,}", ["7,300", "730", "13,700"], a, b)

    months = data["YHZ-month"]
    if set(months) != {f"{y}-{m:02}" for y in range(2019, 2027) for m in range(1, 11 if y == 2026 else 13)}:
        raise ValueError("Review screening coverage")
    peak = max(months, key=lambda m: count("YHZ", m)[0])
    a, b = count("YHZ", peak), count("YHZ", "2026-02")
    if peak != "2026-08" or a[0] <= 2*b[0]:
        raise ValueError("Review Halifax peak")
    add("halifax-summer", "Halifax’s busiest screening month",
        f"Halifax Stanfield screened {a[0]:,} passengers in August 2026, more than twice its February total and the most in any month from January 2019 to October 2026.",
        "Rank all 94 monthly Halifax totals. Compare the peak with February of the same year.",
        "Which month had the most security screenings at Halifax Stanfield from January 2019 to October 2026?",
        "August 2026", ["July 2019", "December 2024", "March 2025"], a, b)

    years = range(2008, 2026)
    def combined_gap(y):
        return count("YVR", y)[0] + count("YUL", y)[0] - count("YYZ", y)[0]

    year = next(y for y in years if combined_gap(y) > 0)
    add("two-against-pearson", "Two airports catch Toronto",
        f"Vancouver and Montréal Trudeau airports together overtook Toronto Pearson in passenger movements in {year}, a first in the 2008–2025 records.",
        f"For every year from 2008 through 2025, add Vancouver and Montréal and subtract Pearson. The gap swung from {combined_gap(year-1):+,} to {combined_gap(year):+,}.",
        "In the 2008–2025 records, when did Vancouver and Montréal Trudeau first exceed Toronto Pearson’s passenger movements together?",
        str(year), ["2010", "2017", "2021"], *(count(c, y) for y in (year, year-1) for c in ("YVR","YUL","YYZ")))

    a, b, c, d = [count(code, 2025) for code in ("YYC","YEG","YWG","YOW")]
    total = b[0]+c[0]+d[0]
    gap = a[0]-total
    add("calgary-three", "Calgary against three airports combined",
        f"Calgary International recorded {gap:,} more passenger movements in 2025 than Edmonton, Winnipeg and Ottawa airports combined.",
        f"Add Edmonton, Winnipeg and Ottawa ({total:,}) and subtract that sum from Calgary.",
        "Which of these airports recorded more passenger movements in 2025 than Edmonton, Winnipeg and Ottawa combined?",
        "Calgary International", ["Halifax Stanfield", "Victoria International", "Kelowna"], a,b,c,d)

    streak = 1 + max(y for y in years if count("YLW",y)[0] <= count("YYJ",y)[0])
    gap = count("YLW",2025)[0] - count("YYJ",2025)[0]
    add("kelowna-streak", "Kelowna and Victoria trade places",
        f"Kelowna had more passenger movements than Victoria International every year from {streak} through 2025. The 2025 gap was {gap:,}.",
        "Compare the two airport totals year by year. Find the last year Victoria was level or ahead, then subtract Victoria’s 2025 count from Kelowna’s.",
        "When did Kelowna’s unbroken run ahead of Victoria in annual airport passenger movements through 2025 begin?",
        str(streak), ["2010", "2013", "2021"], *(count(c,y) for y in (streak-1,streak,2025) for c in ("YLW","YYJ")))

    a,b,c = [count(code,2022) for code in ("YHZ","YWG","YOW")]
    if not a[0] > 3_000_000 > b[0] > c[0]:
        raise ValueError("Review 2022 order")
    add("halifax-three-million", "The three-million mark",
        "Of Halifax, Winnipeg and Ottawa, only Halifax’s main airport crossed three million passenger movements in 2022.",
        "Compare the three airport totals with 3,000,000 in the 2022 ranking.",
        "Which of Halifax, Winnipeg and Ottawa recorded over three million passenger movements at its main airport in 2022?",
        "Halifax alone", ["Ottawa alone", "Winnipeg alone", "All three"], a,b,c)

    sector_help = "Open Passenger history by period and sector in Terminal Pulse. "
    a,b = count("YUL",2025,3),count("YUL",2025)
    share = 100*a[0]/b[0]
    add("montreal-overseas", "Nearly half of Montréal’s traffic",
        f"International routes outside the US accounted for {share:.1f}% of passenger movements at Montréal Trudeau in 2025.",
        sector_help + "Divide Other international by the total for 2025 and multiply by 100. Statistics Canada counts US traffic separately as transborder.",
        "Roughly what share of Montréal Trudeau’s 2025 passenger movements was on international routes outside the US?",
        f"{share:.0f}%", ["19%", "32%", "71%"], a,b)

    a,b,c,d = count("YVR",2025),count("YVR",2019),count("YVR",2025,1),count("YVR",2019,1)
    gain = a[0]-b[0]
    loss = c[0]-d[0]-gain
    add("vancouver-split", "Two directions at Vancouver",
        f"Vancouver airport counted {gain:,} more passenger movements in 2025 than in 2019, even as international traffic including the US fell by {loss:,}.",
        sector_help + "Subtract domestic from total in each year to include both international sectors. Compare 2025 with 2019 for each measure.",
        "At Vancouver International, which totals grew from 2019 to 2025 when traffic is split into domestic and international movements?",
        "Domestic only", ["International only, including US", "Both", "Neither"], c,d,a,b)

    year = next(y for y in years if count("YYZ",y,3)[0] > count("YYZ",y,1)[0])
    a,b = count("YYZ",year,3),count("YYZ",year,1)
    add("pearson-crossover", "A change in Toronto’s route mix",
        f"In {year}, Toronto Pearson counted {a[0]-b[0]:,} more non-US international passenger movements than domestic ones, the first such lead in the 2008–2025 series.",
        sector_help + "Compare Other international with Domestic for each year from 2008 to 2025. Transborder traffic is separate. Subtract Domestic in the first year it falls behind.",
        "When did Toronto Pearson first record more non-US international passenger movements than domestic ones in the 2008–2025 series?",
        str(year), ["2012", "2017", "2020"], a,b,count("YYZ",year-1,3),count("YYZ",year-1,1))
    low = min(years, key=lambda y: count("YVR", y)[0])
    high = max(years, key=lambda y: count("YVR", y)[0])
    a, b = count("YVR", low), count("YVR", high)
    assert (low, high, a[0], b[0]) == (2021, 2025, 7000547, 26013167)
    add("vancouver-range", "Vancouver’s quietest and busiest years",
        f"Vancouver International’s annual passenger movements ranged from a 2008–2025 low of {a[0]:,} in 2021 to a high of {b[0]:,} in 2025.",
        "Compare annual totals at YVR. Select a year on the chart to see its count.",
        "Which year had the fewest passenger movements at Vancouver International in the 2008–2025 series?",
        str(low), ["2009", "2020", "2022"], a, b)
    rows[-1]["record"] = BASE + "?group=Annual+passenger+movements&q=YVR#traffic"
    return rows


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--checkout", type=Path, help="Local Terminal Pulse checkout with the pinned revision")
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    content = json.dumps(mine(load(args.checkout)), indent=2, ensure_ascii=False) + "\n"
    target = ROOT / "data/airports.json"
    if args.check:
        if target.read_text(encoding="utf-8") != content:
            raise SystemExit("Airport facts differ from the pinned edition")
    else:
        target.write_text(content, encoding="utf-8")
