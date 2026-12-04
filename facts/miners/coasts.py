"""Reproduce December 2026 facts from pinned CoolCode extracts and the station inventory."""

import argparse
import json
from pathlib import Path
from urllib.request import urlopen
import subprocess

ROOT = Path(__file__).resolve().parents[2]
REV = "a8d193a690a1f8e785990a52efc38ad67584306e"
SITE = "https://coolcode.ca/"
RAW = f"https://raw.githubusercontent.com/jsdyer/jsdyer.github.io/{REV}/data/v2-"
REGISTER = "https://data.novascotia.ca/Arts-Culture-and-History/Marine-Heritage-Shipwrecks-Database/rq3a-h5hk"


def require(ok):
    if not ok:
        raise ValueError("The source changed. Review the text, choices and evidence together.")


def card(slug, topic, key, title, fact, method, question, choices, record, source, publisher, edition, evidence):
    options = choices.split("|")
    items = [dict(label=k, value=str(v), **({"url": url[0]} if url else {})) for k, v, *url in evidence]
    return dict(
        id=slug + "-" + key,
        topic=topic,
        title=title,
        fact=fact,
        method=method,
        question=question,
        options=options,
        answer=options[0],
        record=SITE + record,
        source=source,
        publisher=publisher,
        evidence=items,
        snapshot=edition,
        input=RAW + slug + ".json",
    )


def wrecks(data):
    days = data["days"]

    def vessel(day, name):
        (row,) = [r for r in days[day] if r["name"] == name]
        return row

    def make(key, title, fact, method, question, choices, row, evidence):
        return card(
            "wrecks",
            "Shipwrecks",
            key,
            title,
            fact,
            method,
            question,
            choices,
            "shipwrecks/#wreck=" + row["id"],
            REGISTER,
            "Maritime Museum of the Atlantic",
            f"Nova Scotia marine heritage register, updated {data['updated']}, checked {data['checked']}. "
            "Contains information licensed under the Open Government Licence – Nova Scotia.",
            evidence,
        )

    day = "1873-08-24"
    rows = days[day]
    stranded = sum(r["event"] == "Stranded" for r in rows)
    require((len(rows), stranded) == (54, 40))
    yield make(
        "strandings",
        "One Sunday in the register",
        "Nova Scotia’s shipwreck register has 54 entries dated August 24, 1873. It describes 40 of them as strandings.",
        "Count the entries on that date, then count those marked Stranded. Some vessels in the register survived. Mary Jane is one of the strandings.",
        "How many Nova Scotia marine heritage entries carry the date August 24, 1873?",
        "54|14|27|108",
        vessel(day, "Mary Jane"),
        [("Stranded", stranded), ("Other entries", len(rows) - stranded)],
    )

    ruby = vessel(day, "Ruby")
    require(
        ruby["details"]["Cargo"] == "Salt and flour"
        and ruby["details"]["Voyage To"] == "Magdalen Islands"
        and ruby["place"] == "Port Hood Harbour"
        and ruby["event"] == "Wrecked"
    )
    yield make(
        "ruby",
        "Salt and flour for the islands",
        "The schooner Ruby was carrying salt and flour from Halifax to the Magdalen Islands when it wrecked in Port Hood Harbour on August 24, 1873.",
        "Read the Ruby entry’s voyage, cargo and location fields together.",
        "What was the schooner Ruby carrying when it wrecked in Port Hood Harbour in 1873?",
        "Salt and flour|Coal|Shingles|Horses and grain",
        ruby,
        [
            ("From", ruby["details"]["Voyage from"]),
            ("Bound for", ruby["details"]["Voyage To"]),
            ("Cargo", ruby["details"]["Cargo"]),
        ],
    )

    mill = vessel(day, "Allen W. Woodward")
    require(
        "two boilers" in mill["details"]["Cargo"]
        and mill["place"] == "Annapolis River"
        and mill["event"] == "Grounded"
    )
    yield make(
        "boilers",
        "A mill in the making",
        "When the schooner Allen W. Woodward grounded in the Annapolis River in 1873, its cargo included two boilers for a new mill.",
        "Read the cargo description in the August 24 entry. The register calls this grounding an incident.",
        "Which river appears in the register for the schooner carrying two mill boilers in August 1873?",
        "Annapolis|Miramichi|Fraser|Saint John",
        mill,
        [("Location", mill["place"]), ("Cargo", mill["details"]["Cargo"])],
    )

    harbour = "1916-12-16"
    names = [r["name"] for r in days[harbour] if r["place"] == "Lockeport Harbour" and r["event"] == "Stranded"]
    require(set(names) == {"Lily M. Hodge", "Mariana", "Nellie J. Banks"})
    yield make(
        "lockeport",
        "Three names in one harbour",
        "Nova Scotia’s register lists three vessels stranded in Lockeport Harbour on December 16, 1916, including the Nellie J. Banks.",
        "Match the exact location Lockeport Harbour. A fourth stranding, Dawson, lists only Lockeport and is left out.",
        "Which harbour appears on three Nova Scotia stranding entries dated December 16, 1916?",
        "Lockeport Harbour|Halifax Harbour|Port Hood Harbour|Yarmouth Harbour",
        vessel(harbour, "Nellie J. Banks"),
        [(name, "Stranded", SITE + "shipwrecks/#wreck=" + vessel(harbour, name)["id"]) for name in names],
    )

    curaca = vessel("1917-12-06", "Curaca")
    require(
        curaca["details"]["Cargo"] == "Horses and grain"
        and curaca["event"] == "Sank"
        and curaca["place"] == "Halifax Harbour"
    )
    yield make(
        "curaca",
        "A cargo from Saint John",
        "The Curaca carried horses and grain when it sank in Halifax Harbour on December 6, 1917. Its voyage began in Saint John, New Brunswick.",
        "Read the voyage origin and cargo fields on the Curaca entry.",
        "What cargo does the register list for the Curaca in Halifax Harbour on December 6, 1917?",
        "Horses and grain|Salt and flour|Fish and ice|Coal and lumber",
        curaca,
        [("Origin", curaca["details"]["Voyage from"]), ("Cargo", curaca["details"]["Cargo"])],
    )

    sunk = [r for r in days["1976-02-02"] if r["event"] == "Sank" and r["place"] == "Yarmouth Harbour"]
    require({r["name"] for r in sunk} == {"Don Lew", "Spitfire"})
    yield make(
        "yarmouth",
        "Two entries on Groundhog Day",
        "On Groundhog Day in 1976, two vessels sank in Yarmouth Harbour, Nova Scotia. The register names them Don Lew and Spitfire.",
        "Match February 2, Yarmouth Harbour and the event Sank in the provincial register.",
        "Which harbour appears on the sinking records for both Don Lew and Spitfire on February 2, 1976?",
        "Yarmouth Harbour|Sydney Harbour|Halifax Harbour|Lockeport Harbour",
        sunk[0],
        [(r["name"], r["place"], SITE + "shipwrecks/#wreck=" + r["id"]) for r in sunk],
    )


def holidays(data):
    rows = data["years"]["2026"]
    places = data["places"]

    def make(key, day, title, fact, question, choices, evidence):
        return card(
            "holidays",
            "Canadian holidays",
            key,
            title,
            fact,
            "Compare the dated entries in the 2026 Canada Holidays calendars. These lists vary in scope. "
            "Check the provincial or territorial rules for closures, pay and substitute days.",
            question,
            choices,
            "holidayclock/canadian-holiday-map.html?year=2026&day=2026-" + day,
            "https://canada-holidays.ca/api/v1/holidays?year=2026",
            "Canada Holidays",
            "Holiday Clock calendar extract saved " + data["saved"],
            evidence,
        )

    def dates(code):
        return {r["day"] for r in rows if code in r["places"]}

    bc, ns = dates("BC"), dates("NS")
    require(len(bc) == 11 and len(ns) == 6 and ns < bc)
    yield make(
        "two-coasts",
        "02-16",
        "Six dates in common",
        "All six dates on Nova Scotia’s 2026 general paid holiday list also appear on B.C.’s statutory list. B.C. has five more.",
        "How many of Nova Scotia’s six general paid holiday dates also appear on B.C.’s 2026 statutory list?",
        "All six|Five|Four|Three",
        [
            ("Nova Scotia", len(ns), places["NS"]["url"]),
            ("British Columbia", len(bc), places["BC"]["url"]),
            ("Extra B.C. dates", ", ".join(sorted(bc - ns))),
        ],
    )

    examples = [
        (
            "february",
            "02-16",
            "Four names for one Monday",
            "Eight provinces share a holiday date on February 16, 2026. The names are Family Day, Louis Riel Day, Islander Day and Heritage Day.",
            "Which province calls its February 16, 2026 holiday Islander Day?",
            "Prince Edward Island|Nova Scotia|Manitoba|New Brunswick",
            {"Louis Riel Day": "MB", "Islander Day": "PE", "Heritage Day": "NS", "Family Day": "AB BC NB ON SK"},
        ),
        (
            "may",
            "05-18",
            "Two names in May",
            "On May 18, 2026, Québec’s National Patriots’ Day falls on the same Monday as Victoria Day in Ontario.",
            "Which Québec holiday shares a date with Ontario’s Victoria Day in 2026?",
            "National Patriots’ Day|Saint-Jean-Baptiste Day|Heritage Day|Discovery Day",
            {"National Patriots’ Day": "QC", "Victoria Day": "AB BC MB NT NU ON SK YT"},
        ),
        (
            "north",
            "06-21",
            "A June Sunday in the North",
            "June 21, 2026 falls on a Sunday. Both Yukon and the Northwest Territories list National Indigenous Peoples Day on that date.",
            "Which June date appears for National Indigenous Peoples Day in both Yukon and the Northwest Territories in 2026?",
            "June 21|June 1|June 24|June 30",
            {"National Indigenous Peoples Day": "NT YT"},
        ),
        (
            "august",
            "08-03",
            "A holiday named for home",
            "Three provinces give August 3, 2026 their own names in Holiday Clock. It’s British Columbia Day, New Brunswick Day and Saskatchewan Day.",
            "Which province joins B.C. and New Brunswick in naming its August 3, 2026 holiday after itself in Holiday Clock?",
            "Saskatchewan|Alberta|Manitoba|Ontario",
            {
                "British Columbia Day": "BC",
                "New Brunswick Day": "NB",
                "Saskatchewan Day": "SK",
                "Civic Holiday": "NT NU",
            },
        ),
        (
            "september",
            "09-30",
            "Two names for September 30",
            "Holiday Clock lists Orange Shirt Day in Manitoba and the National Day for Truth and Reconciliation in B.C. on September 30, 2026.",
            "What name appears on Holiday Clock’s Manitoba calendar for September 30, 2026?",
            "Orange Shirt Day|Heritage Day|Discovery Day|Louis Riel Day",
            {"National Day for Truth and Reconciliation": "BC NT PE YT", "Orange Shirt Day": "MB"},
        ),
    ]
    for key, day, title, fact, question, choices, expected in examples:
        names = {r["name"]: " ".join(sorted(r["places"])) for r in rows if r["day"] == "2026-" + day}
        require(names == expected)
        evidence = [
            (name, codes.replace(" ", ", "), places[codes.split()[0]]["url"]) for name, codes in names.items()
        ]
        if len(names) == 1:
            evidence = [(places[c]["name"], next(iter(names)), places[c]["url"]) for c in ("NT", "YT")]
        if key == "may":
            evidence = [
                (places[c]["name"], name, places[c]["url"])
                for c, name in (("QC", "National Patriots’ Day"), ("ON", "Victoria Day"))
            ]
        yield make(key, day, title, fact, question, choices, evidence)


def harbour(data):
    def make(key, port, day, title, fact, question, choices, evidence):
        p = data[port]
        return card(
            "harbour",
            "Cruise schedules",
            key,
            title,
            fact,
            "Use the saved schedule in port local time. A call is a planned visit. Ships can change times or cancel. "
            "For overlap, start at the latest arrival and stop at the earliest departure among the named ships.",
            question,
            choices,
            f"portwindow/?port={port}&date={day}#timeline",
            (
                "https://claalaska.com/?page_id=1250"
                if port in ("VAN", "VIC")
                else "https://www.sydneyport.ca/cruiseschedule"
            ),
            "Cruise Line Agencies of Alaska" if port in ("VAN", "VIC") else "Port of Sydney",
            f"{p['name']} schedule, checked {p['checked_at'][:10]}. Edition {p['edition'] or 'undated'}.",
            evidence,
        )

    def intervals(port, day, n, start, end):
        rows = [(name, a, b) for name, a, b in data[port]["days"][day] if a is not None and b is not None]
        require(len(rows) == n and max(a for _, a, b in rows) == start and min(b for _, a, b in rows) == end)
        return [(name, f"{a//60:02}:{a%60:02}–{b//60:02}:{b%60:02}") for name, a, b in rows]

    yield make(
        "victoria",
        "VIC",
        "2027-05-07",
        "Four ships in the evening",
        "Victoria’s May 7, 2027 cruise schedule puts four ships in port together from 9 to 11 p.m. The last of the four is due at 9 p.m.",
        "For how long do all four scheduled Victoria cruise calls overlap on May 7, 2027?",
        "Two hours|One hour|Four hours|Six hours",
        intervals("VIC", "2027-05-07", 4, 1260, 1380),
    )
    yield make(
        "sydney",
        "SYD",
        "2026-09-10",
        "A lunch hour in Sydney",
        "Sydney, Nova Scotia, scheduled three cruise ships together from noon to 2 p.m. on September 10, 2026. Their arrival times spanned five hours.",
        "When did all three scheduled Sydney cruise calls overlap on September 10, 2026?",
        "Noon to 2 p.m.|7 to 9 a.m.|2 to 4 p.m.|6 to 8 p.m.",
        intervals("SYD", "2026-09-10", 3, 720, 840),
    )
    yield make(
        "twins",
        "VAN",
        "2027-04-24",
        "Matching timetables",
        "Vancouver’s April 24, 2027 schedule gives Zaandam and Koningsdam identical calls. Both are due at 7 a.m. and scheduled to leave at 4 p.m.",
        "How long is each scheduled Vancouver call for Zaandam and Koningsdam on April 24, 2027?",
        "Nine hours|Seven hours|Ten hours|Twelve hours",
        intervals("VAN", "2027-04-24", 2, 420, 960),
    )
    yield make(
        "vancouver",
        "VAN",
        "2027-05-14",
        "A full working day together",
        "Vancouver’s May 14, 2027 schedule gives Celebrity Edge, Seabourn Encore and Anthem of the Seas eight and a half hours together in port.",
        "When does the scheduled overlap of Celebrity Edge, Seabourn Encore and Anthem of the Seas begin in Vancouver on May 14, 2027?",
        "7:30 a.m.|6 a.m.|7 a.m.|4 p.m.",
        intervals("VAN", "2027-05-14", 3, 450, 960),
    )
    calls = [
        (d, a, b) for d, rows in data["LOU"]["days"].items() for name, a, b in rows if name == "SCENIC ECLIPSE"
    ]
    require(sorted(calls) == [("2026-09-09", 720, 1020), ("2026-09-17", 720, 1110)])
    yield make(
        "louisbourg",
        "LOU",
        calls[0][0],
        "Two noons in Louisbourg",
        "Scenic Eclipse was due in Louisbourg, Nova Scotia, at noon on both September 9 and 17, 2026. The second scheduled visit was 90 minutes longer.",
        "Which ship had two noon arrivals on the September 2026 Louisbourg schedule?",
        "Scenic Eclipse|Viking Polaris|Zuiderdam|Celebrity Edge",
        [(d, f"{b-a} minutes") for d, a, b in calls],
    )
    dates = sorted(d for d, rows in data["SYD"]["days"].items() if any(name == "ZUIDERDAM" for name, a, b in rows))
    require(len(dates) == 19 and dates[0] == "2026-04-28")
    yield make(
        "return",
        "SYD",
        dates[0],
        "A regular visitor to Cape Breton",
        "The Port of Sydney’s April 2026 schedule put Zuiderdam on the calendar for 19 different dates that season, starting April 28.",
        "How many dates listed Zuiderdam in Sydney, Nova Scotia’s April 2026 edition of the season schedule?",
        "19|6|11|28",
        [("Dates listing Zuiderdam", len(dates)), ("First date", dates[0]), ("Last date", dates[-1])],
    )


def snow(data):
    examples = [
        (
            "christmas",
            "1108447",
            "2008-12",
            "A white Christmas in Vancouver",
            "Vancouver airport recorded no snow on the ground for the first 13 days of December 2008. On Christmas Day the depth was 41 cm.",
            "How deep was the snow at Vancouver airport on Christmas Day 2008?",
            "41 cm|11 cm|29 cm|No snow",
            {1: 0, 13: 0, 14: 11, 25: 41},
        ),
        (
            "halifax",
            "8202250",
            "2004-02",
            "Two days at Stanfield",
            "Halifax Stanfield recorded 10 cm of snow on the ground on February 18, 2004. Two days later the reading was 75 cm.",
            "How much did the snow depth increase at Halifax Stanfield from February 18 to 20, 2004?",
            "65 cm|24 cm|41 cm|75 cm",
            {18: 10, 19: 34, 20: 75},
        ),
        (
            "metre",
            "8403505",
            "2020-01",
            "Ten days above a metre",
            "St. John’s airport recorded more than a metre of snow on the ground for ten straight days in January 2020, including one estimated reading.",
            "How long was the January 2020 run above a metre at St. John’s airport, including the estimated reading?",
            "Ten days|Three days|Six days|Twelve days",
            {17: 45, 18: 115, 20: 125, 26: 115, 27: 107, 28: 84},
        ),
        (
            "montreal",
            "7025250",
            "1971-03",
            "One centimetre short",
            "Montréal’s airport station recorded exactly 99 cm of snow on the ground four days running in March 1971. The next reading was 102 cm.",
            "Which depth did the Montréal airport station report four days running from March 8 to 11, 1971?",
            "99 cm|58 cm|89 cm|102 cm",
            {8: 99, 9: 99, 10: 99, 11: 99, 12: 102},
        ),
        (
            "pearson",
            "6158733",
            "1999-01",
            "Two matching peaks at Pearson",
            "Toronto Pearson’s snow depth reached 67 cm on January 15 and 16, 1999. By January 19 the station recorded 28 cm.",
            "How much lower was Toronto Pearson’s snow depth on January 19 than on January 16, 1999?",
            "39 cm|12 cm|28 cm|67 cm",
            {15: 67, 16: 67, 17: 55, 18: 40, 19: 28},
        ),
        (
            "leap",
            "8202250",
            "2004-02",
            "Back to the same depth on leap day",
            "Halifax Stanfield recorded 25 cm of snow on the ground on February 2 and 29, 2004. In between, the depth reached 81 cm.",
            "Which date between February 2 and leap day in 2004 had the 81 cm snow depth reading at Halifax Stanfield?",
            "February 23|February 12|February 18|February 28",
            {2: 25, 23: 81, 29: 25},
        ),
    ]
    for key, code, month, title, fact, question, choices, expected in examples:
        (r,) = [x for x in data if x["station"] == code and x["month"] == month]
        days = r["days"]
        require(all(days[d - 1][0] == cm for d, cm in expected.items()))
        if key == "christmas":
            require(all(d[0] == 0 and not d[1] for d in days[:13]))
        if key == "metre":
            require(all(d[0] > 100 for d in days[17:27]) and sum(d[1] == "E" for d in days[17:27]) == 1)
        evidence = [
            (f"{month}-{d:02}", f"{cm} cm" + (" (estimate)" if days[d - 1][1] == "E" else ""))
            for d, cm in expected.items()
        ]
        yield card(
            "snow",
            "Snow depth",
            key,
            title,
            fact,
            f"Read the daily snow depth at {r['name']} ({code}). Each reading measures snow already on the ground. "
            "Settling and melting can change depth as well as fresh snowfall.",
            question,
            choices,
            f"weatherarchive/?a={code}&from={month}-01&through={month}-{len(days)}&metric=SNOW_ON_GROUND#station-comparison",
            r["url"],
            "Environment and Climate Change Canada",
            "Daily climate records in the December 4, 2026 extract.",
            evidence,
        )


STATION_REV = "271dd4733ff4e84f8c4cddf992fa7f7e96580af5"
STATION_INPUT = f"https://raw.githubusercontent.com/jsdyer/weatherarchive/{STATION_REV}/data/stations.json"


def stations(data):
    rows = data["stations"]
    by_id = {r[0]: r for r in rows}
    source = "https://api.weather.gc.ca/collections/climate-stations/items?f=json"

    def make(key, title, fact, question, choices, examples):
        evidence = [
            (f"{name} · {province} · {code}", f"{first} to {last}", source + "&CLIMATE_IDENTIFIER=" + code)
            for code, name, province, first, last in examples
        ]
        row = card(
            "stations",
            "Weather stations",
            key,
            title,
            fact,
            "Search the federal station inventory by name and compare climate IDs, provinces and first and last daily dates. "
            "Records can have gaps. Two IDs can cover overlapping dates at one airport.",
            question,
            choices,
            "weatherarchive/#station-comparison",
            "https://api.weather.gc.ca/collections/climate-stations",
            "Environment and Climate Change Canada",
            "Weather Archive daily station inventory saved " + data["asOf"],
            evidence,
        )
        row["input"] = STATION_INPUT
        return row

    named = [r for r in rows if r[1] == "HALIFAX STANFIELD INT'L A"]
    require(len(named) == 3 and sorted(r[3][:4] for r in named) == ["1953", "2012", "2019"])
    yield make(
        "stanfield",
        "One airport name, three records",
        "Three Canadian climate IDs share the Halifax Stanfield airport station name. Their daily records begin in 1953, 2012 and 2019.",
        "How many climate IDs share the Halifax Stanfield airport station name in the December 2026 daily inventory?",
        "Three|Two|Four|Seven",
        sorted(named, key=lambda r: r[3]),
    )

    pair = [by_id[k] for k in ("1108447", "1108395")]
    require(pair[0][4] == "2013-06-12" and pair[1][3] == "2013-06-13")
    yield make(
        "vancouver",
        "Consecutive dates at Vancouver airport",
        "One Vancouver airport climate ID ends its daily record on June 12, 2013. Another starts the very next day.",
        "In which year do Vancouver airport climate IDs 1108447 and 1108395 meet on consecutive June dates?",
        "2013|2001|1998|2020",
        pair,
    )

    named = [r for r in rows if r[1] == "CORNWALL"]
    require(sorted(r[2] for r in named) == ["NS", "ON", "ON", "ON", "ON"])
    yield make(
        "cornwall",
        "Five Cornwalls in the index",
        "Five daily climate records carry the exact station name Cornwall in Canada’s December 2026 inventory. Four are in Ontario and one is in Nova Scotia.",
        "Four daily records named Cornwall are in Ontario. Where is the fifth in the December 2026 inventory?",
        "Nova Scotia|Alberta|Québec|Prince Edward Island",
        named,
    )

    pair = [by_id[k] for k in ("1104550", "1104570")]
    require(pair[0][3] == "1878-01-01" and pair[1][3] == "2023-04-24")
    yield make(
        "langley",
        "Langley before 1900",
        "The daily climate record named Langley, B.C., starts on New Year’s Day 1878. The one named Langley Regional starts 145 years later, in 2023.",
        "Which year opens the daily record for the B.C. station named simply Langley?",
        "1878|1900|1953|1987",
        pair,
    )

    named = [r for r in rows if r[1] == "CHIPMAN"]
    require(sorted(r[2] for r in named) == ["AB", "NB", "NB", "NB"])
    yield make(
        "chipman",
        "A name on two sides of Canada",
        "Search Canada’s daily climate records for the station name Chipman and you’ll find it in both Alberta and New Brunswick.",
        "Which western province shares the weather station name Chipman with New Brunswick?",
        "Alberta|British Columbia|Manitoba|Saskatchewan",
        named,
    )

    first = sorted(rows, key=lambda r: r[3])[:2]
    require(first[0][1:4] == ["TORONTO", "ON", "1840-03-01"] and first[1][3] == "1865-01-01")
    yield make(
        "toronto",
        "An 1840 start",
        "Toronto has the earliest daily start date in Weather Archive’s December 2026 station inventory. Its record begins on March 1, 1840.",
        "Which station has the earliest daily start date in Weather Archive’s December 2026 inventory?",
        "Toronto|Stratford|Halifax Stanfield|Langley",
        first,
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    parser.add_argument("--checkout", type=Path, help="Read a local copy of the pinned hub revision")
    parser.add_argument(
        "--weather",
        type=Path,
        help="Use a pinned Weather Archive checkout instead of downloading the station inventory",
    )
    args = parser.parse_args()
    for slug, build in (
        ("wrecks", wrecks),
        ("holidays", holidays),
        ("harbour", harbour),
        ("snow", snow),
        ("stations", stations),
    ):
        path = f"data/v2-{slug}.json"
        if slug == "stations":
            raw = (
                (args.weather / "data/stations.json").read_bytes()
                if args.weather
                else urlopen(STATION_INPUT, timeout=60).read()
            )
        else:
            raw = (
                (args.checkout / path).read_bytes()
                if args.checkout
                else subprocess.check_output(["git", "show", REV + ":" + path], cwd=ROOT)
            )
        rows = list(build(json.loads(raw)))
        output = ROOT / "facts/data" / (slug + ".json")
        content = json.dumps(rows, ensure_ascii=False, indent=2) + "\n"
        if args.check:
            if output.read_text(encoding="utf-8") != content:
                raise SystemExit(f"Review changed facts in {output}")
        else:
            output.write_text(content, encoding="utf-8")
        print(slug, len(rows))


if __name__ == "__main__":
    main()
