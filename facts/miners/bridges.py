"""Reproduce historical comparisons from Bridge Ledger's two Nova Scotia releases."""
from collections import defaultdict
from datetime import date
import json

from _bench_snapshot import generate


def history(bridge, level):
    # Match Bridge Ledger's profile rules, including its same-day conflict check.
    by_day = defaultdict(dict)
    for visit in bridge["visits"]:
        refs = visit["evidence"]
        if (visit["level"] == level and visit["finalised"] and visit["rating"] is not None
                and refs and not any(ref["inError"] for ref in refs)):
            by_day[visit["date"]].setdefault(visit["rating"], visit)
    return [next(iter(group.values())) for _, group in sorted(by_day.items()) if len(group) == 1]


def mine(raw):
    data = json.loads(raw)
    bridges = {b["id"]: b for b in data["bridges"]}
    rows = []
    general = {1: "Poor", 2: "Fair", 3: "Good"}

    def record(code):
        return f"https://coolcode.ca/bridgeledger/bridges/{code.lower()}/"

    def add(key, title, fact, question, answer, others, method, *pairs, year_filter=None):
        evidence = []
        for code, level, expected in pairs:
            visits = history(bridges[code], level)
            if [(v["date"], v["rating"]) for v in visits] != expected:
                raise ValueError(f"Review {code}, level {level}")
            scale = "general" if level == "1" else "detailed"
            for visit in visits:
                if year_filter and not visit["date"].startswith(year_filter):
                    continue
                rating = visit["rating"]
                ref = max(visit["evidence"], key=lambda r: r["release"])
                year, page = str(ref["release"]), ref["page"]
                url = data["sources"][year] + f"#page={page}"
                value = general[rating] if level == "1" else f"{rating}/9"
                evidence.append(dict(label=f"{bridges[code]['name']} ({code}) · {visit['date']}",
                                     value=f"{scale} · {value} · {year} release, p. {page}", url=url))
        source = evidence[-1]["url"]
        for code in dict.fromkeys(p[0] for p in pairs[1:] if p[0] != pairs[0][0]):
            if len(evidence) < 6:
                evidence.append(dict(label=code, value="Open the second inspection history", url=record(code)))
        rows.append(dict(id="bridges-" + key, topic="Nova Scotia bridge inspections", title=title,
                         fact=fact, question=question, answer=answer, options=[answer, *others],
                         method=method + " These finalised ratings describe the inspection dates only.",
                         evidence=evidence, record=record(pairs[0][0]), source=source,
                         publisher="Nova Scotia Public Works",
                         snapshot="Bridge Ledger · 2020 and 2023 releases · checked " + data["retrieved"]))

    a, b = history(bridges["HFX074"], "2")
    rise = b["rating"] - a["rating"]
    add("dillmans", "A five-point jump at Dillmans",
        f"Halifax County’s Dillmans bridge went from {a['rating']} to {b['rating']} out of 9 on detailed inspections in 2016 and 2021, reaching the top of the scale.",
        "How many points did the detailed inspection rating rise at Dillmans in Halifax County from 2016 to 2021?",
        str(rise), ["1", "3", "7"],
        "Subtract the earlier Level 2 score from the later one. The two scores alone cannot explain the change.",
        ("HFX074", "2", [("2016-06-22", 4), ("2021-11-21", 9)]))

    same = [("2019-06-25", 3), ("2022-05-27", 3)]
    add("three-on-the-same-day", "Three bridges on the same two days",
        "Shad Bay, Slaunwhite and Terrence Bay in Halifax County all earned Good on general bridge inspections on the same two days, June 25, 2019 and May 27, 2022.",
        "Which general rating did Shad Bay, Slaunwhite and Terrence Bay share on both June 25, 2019 and May 27, 2022?",
        "Good", ["Fair", "Poor", "They differed"],
        "Match the dates across the three structure IDs. All six Level 1 entries carry code 3, meaning Good.",
        *((code, "1", same) for code in ("HFX146", "HFX147", "HFX153")))

    add("morton-hollow", "Two scales tell different stories",
        "At Morton Hollow Bridge in Annapolis County, the general rating rose from Poor in 2020 to Fair in 2023. Detailed inspections in both years gave it 4 out of 9.",
        "What happened to Morton Hollow Bridge’s detailed score from 2020 to 2023 while its general rating rose?",
        "It stayed at 4", ["It rose to 5", "It fell to 3", "It stayed at 6"],
        "Compare each scale separately. The general inspections took place in April, while the detailed visits fell in March 2020 and May 2023.",
        ("ANN009", "1", [("2020-04-03", 1), ("2023-04-18", 2)]),
        ("ANN009", "2", [("2020-03-18", 4), ("2023-05-12", 4)]))

    brook = [("2020-04-22", 3), ("2023-04-26", 2)]
    add("two-creeks", "Matching inspection calendars",
        "Anderson Brook and Bloody Creek bridges in Annapolis County shared both inspection dates and general ratings, Good on April 22, 2020 and Fair on April 26, 2023.",
        "Which Annapolis County bridge matched Anderson Brook’s general inspection dates and ratings in both 2020 and 2023?",
        "Bloody Creek", ["Allain Creek", "Foster Brook", "Morton Hollow"],
        "Match both dates and the Level 1 labels in the two histories. The records do not say why the ratings changed.",
        ("ANN002", "1", brook), ("ANN003", "1", brook))

    first, second = [history(bridges[code], "2") for code in ("ANN007", "ANN008")]
    old, new = [x["rating"] - y["rating"] for x, y in zip(first, second)]
    add("clementsport-gap", "A widening gap in Annapolis County",
        f"Clementsport #1 led Foster Brook by {old} point in their August 2018 detailed bridge ratings. The gap grew to {new} points in 2022 as Clementsport again scored 7/9.",
        "How far apart were the 2022 detailed inspection scores at Clementsport #1 and Foster Brook?",
        f"{new} points", ["Tied", "1 point", "3 points"],
        "Subtract Foster Brook’s Level 2 score from Clementsport’s in each year. Both 2018 visits fell on August 15. The 2022 visits were in different months.",
        ("ANN007", "2", [("2018-08-15", 7), ("2022-09-01", 7)]),
        ("ANN008", "2", [("2018-08-15", 6), ("2022-06-22", 5)]))

    add("trickway", "Both ends of the general scale",
        "The Trickway bridge in Halifax County received ratings at both ends of the general inspection scale, Good in June 2019 and Poor in August 2022.",
        "Which general ratings did Nova Scotia record for Trickway in June 2019 and August 2022, in that order?",
        "Good then Poor", ["Poor then Good", "Good then Fair", "Fair then Poor"],
        "Read the two Level 1 entries. Good and Poor bracket the middle category, Fair. The observations do not date any intervening change.",
        ("HFX154", "1", [("2019-06-04", 3), ("2022-08-03", 1)]))

    early = [date.fromisoformat(history(bridges["ANN006"], level)[0]["date"]) for level in "12"]
    days = (early[1] - early[0]).days
    add("chute", "Back-to-back visits at Chute Bridge",
        "Chute Bridge in Annapolis County had inspections on consecutive days in April 2020. The general visit gave it Good and the detailed visit gave it 4 out of 9.",
        "How many days separated the general and detailed inspections at Chute Bridge in April 2020?",
        str(days), ["0", "7", "14"],
        "Subtract April 20 from April 21. The two visits used different scales, so the scores cannot measure an overnight change.",
        ("ANN006", "1", [("2020-04-20", 3), ("2023-04-21", 2)]),
        ("ANN006", "2", [("2020-04-21", 4), ("2022-05-09", 3)]), year_filter="2020")

    add("bridgetown", "Two visits in one year at Bridgetown",
        "Bridgetown Bridge in Nova Scotia earned Good in April 2020 and 5 out of 9 that December. Inspectors used a different scale on the second visit.",
        "Which detailed score went alongside Bridgetown Bridge’s Good general rating in 2020?",
        "5 out of 9", ["3 out of 9", "7 out of 9", "9 out of 9"],
        "Select the 2020 row in each history. General inspections use three categories. Detailed inspections use scores from 0 to 9.",
        ("ANN004", "1", [("2020-04-17", 3), ("2023-04-25", 3)]),
        ("ANN004", "2", [("2016-07-12", 6), ("2020-12-08", 5)]), year_filter="2020")
    return rows


if __name__ == "__main__":
    generate("bridges", "bridgeledger", "b4ba98cfdfb38b42817c99639db04d4aa94396aa",
             "web/data/edition.json", "637a898c9b45bff6510f9ed9815f833dfdc4ad9d08e259f259d70848842b6364", mine)
