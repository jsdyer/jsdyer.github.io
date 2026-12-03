"""Rebuild Parks Canada attendance findings from a pinned Park Visits edition."""
from datetime import date
import json
import re

from _bench_snapshot import generate


def period(year):
    return year.replace("-", "–")


def record(place):
    slug = re.sub("[^a-z0-9]+", "-", place.lower()).strip("-")
    return f"https://coolcode.ca/parkvisits/places/{slug}/"


def mine(raw):
    data = json.loads(raw)
    years = data["years"]
    start, end = years[0], years[-1]
    if (start, end, len(years)) != ("2001-02", "2025-26", 25):
        raise ValueError("Review the fiscal years before updating this edition")
    rows = []
    park = " National Park"
    site = " National Historic Site"

    def count(place, year):
        value = data["sites"][place][year]
        if type(value) is not int or value < 0:
            raise ValueError(f"Missing or invalid attendance for {place}, {year}")
        return value

    def add(key, title, fact, method, question, answer, others, cells, extra=()):
        evidence = [{"label": f"{place} · {period(year)}",
                     "value": f"{count(place, year):,} visits", "url": record(place)}
                    for place, year in cells]
        evidence.extend(extra)
        # The exact record links carry the full series. For comparisons spanning
        # releases, make the other cited editions available alongside the main CSV.
        main_year = cells[0][1]
        source = data["sources"][main_year]
        other = {}
        for _, year in cells:
            url = data["sources"][year]
            if url != source:
                other.setdefault(url, year)
        for url, year in other.items():
            evidence.append({"label": "Parks Canada attendance file", "value": f"Includes {period(year)} (CSV)", "url": url})
        rows.append(dict(id="parks-" + key, topic="Parks and historic sites", title=title,
                         fact=fact, method=method + " Parks Canada counts visits, including repeats, "
                         "in April–March fiscal years. Counting methods can vary by site and year.",
                         question=question, answer=answer, options=[answer, *others], evidence=evidence,
                         record=record(cells[0][0]), source=source, publisher="Parks Canada",
                         snapshot="Park Visits · 2001–02 to 2025–26 · retrieved " + data["retrieved"]))

    a, b = "Aulavik" + park, "Tuktut Nogait" + park
    tie = count(a, end)
    if tie != count(b, end):
        raise ValueError("Review the northern tie")
    add("northern-tie", "A tie in the Northwest Territories",
        f"Aulavik and Tuktut Nogait national parks each recorded exactly {tie} visits in 2025–26.",
        "Compare the two national park rows in the same annual attendance file.",
        "How many visits did Parks Canada record at each of Aulavik and Tuktut Nogait in 2025–26?",
        str(tie), ["140", "1,400", "1,040"], [(a, end), (b, end)])

    p = "Halifax Citadel" + site
    y = next(y for y in years if count(p, y) >= 1_000_000)
    prior = max(years[:years.index(y)], key=lambda t: count(p, t))
    add("citadel-million", "The Citadel passes a million",
        f"Halifax Citadel recorded {count(p,y):,} visits in {period(y)}, its first million-visit year in the Parks Canada series starting in 2001–02.",
        f"Find the first annual count of at least one million. The highest earlier count was {count(p,prior):,} in {period(prior)}.",
        "Starting in 2001–02, which was the first fiscal year with a million recorded visits to Halifax Citadel?",
        period(y), ["2007–08", "2017–18", "2023–24"], [(p, y), (p, prior)])

    p = "Banff" + park
    days = (date.fromisoformat(data["coverageEnd"]) - date.fromisoformat(data["coverageStart"])).days + 1
    total = sum(count(p, y) for y in years)
    daily = round(total / days)
    add("banff-daily", "What a quarter century looks like per day",
        f"Banff National Park logged {total:,} visits from April 2001 through March 2026. That averages {daily:,} visits per calendar day.",
        f"Sum all 25 annual counts and divide by {days:,} calendar days, including leap days. Round to the nearest visit. Actual daily attendance varies.",
        "About how many visits per calendar day did Banff National Park average from April 2001 through March 2026?",
        f"{daily:,}", ["976", "4,120", "24,400"], [(p, end), (p, start)],
        [{"label": "All 25 years", "value": f"{total:,} visits over {days:,} days", "url": record(p)}])

    a, b = "Bruce Peninsula" + park, "Fathom Five National Marine Park"
    y = next(y for y in years if count(a, y) > count(b, y))
    prev = years[years.index(y)-1]
    gap = count(a, y) - count(b, y)
    add("bruce-edges-ahead", "Two parks near Tobermory change places",
        f"In {period(y)}, Bruce Peninsula National Park edged Fathom Five by {gap:,} visits, its first lead in the Parks Canada series starting in 2001–02.",
        "Compare the two annual series in order. In the first year Bruce Peninsula led, subtract Fathom Five’s count from Bruce Peninsula’s.",
        f"How many more visits did Bruce Peninsula National Park record than Fathom Five National Marine Park in {period(y)}?",
        f"{gap:,}", ["119", "11,900", "119,000"], [(a, y), (b, y), (a, prev), (b, prev)])

    p = "Grasslands" + park
    ratio = count(p, end) / count(p, start)
    add("grasslands-growth", "A change on the Saskatchewan prairie",
        f"Grasslands National Park recorded {count(p,start):,} visits in 2001–02 and {count(p,end):,} in 2025–26, about {ratio:.1f} times as many.",
        "Divide the final annual count by the initial count and round to one decimal place. The intervening years include declines.",
        "How many times its 2001–02 visit count did Grasslands National Park record in 2025–26?",
        f"About {ratio:.1f} times", ["About 1.3 times", "About 2.1 times", "About 5.6 times"], [(p, end), (p, start)])

    a, b = "Lachine Canal" + site, "Rideau Canal" + site
    early = count(b, start) - count(a, start)
    late = count(a, end) - count(b, end)
    if min(early, late) <= 0:
        raise ValueError("Review the canal comparison")
    add("canal-reversal", "Two canals trade the lead",
        f"The Rideau Canal led the Lachine Canal by {early:,} recorded visits in 2001–02. In 2025–26, Lachine led by {late:,}.",
        "Compare the two historic sites at each endpoint. These figures describe site attendance and cannot be used to count boats through the locks.",
        "Which canal historic site trailed the Rideau Canal in recorded visits in 2001–02 but led it by 2025–26?",
        "Lachine Canal", ["Chambly Canal", "Saint-Ours Canal", "Sault Ste. Marie Canal"],
        [(a, end), (b, end), (a, start), (b, start)])

    p = "Fort Langley" + site
    peak, second = sorted(years, key=lambda y: count(p, y), reverse=True)[:2]
    add("fort-langley-peak", "Fort Langley’s standout year",
        f"Fort Langley National Historic Site recorded {count(p,peak):,} visits in {period(peak)}, {count(p,peak)-count(p,second):,} more than its next busiest year from 2001–02 through 2025–26.",
        "Sort all 25 annual counts from highest to lowest and subtract the second count from the first.",
        "Which fiscal year brought the most recorded visits to Fort Langley National Historic Site from 2001–02 through 2025–26?",
        period(peak), ["2001–02", "2019–20", "2025–26"], [(p, peak), (p, second)])

    p = "Wood Buffalo" + park
    peak, second = sorted(years, key=lambda y: count(p, y), reverse=True)[:2]
    add("wood-buffalo-peak", "An unusual peak year",
        f"Wood Buffalo National Park’s busiest year in the 2001–02 to 2025–26 series was {period(peak)}, with {count(p,peak):,} recorded visits.",
        "Compare all 25 annual counts. The two largest are shown below. The attendance table alone cannot explain the peak.",
        f"Which of these national parks peaked at {count(p,peak):,} visits in {period(peak)} in the 2001–02 to 2025–26 series?",
        "Wood Buffalo", ["Banff", "Fundy", "Prince Edward Island"], [(p, peak), (p, second)])

    a, b = "Fundy" + park, "Kouchibouguac" + park
    differences = {y: count(a, y) - count(b, y) for y in years}
    if min(differences.values()) <= 0:
        raise ValueError("Review the New Brunswick lead")
    closest = min(differences, key=differences.get)
    add("new-brunswick-gap", "The closest year in New Brunswick",
        f"Fundy National Park recorded more visits than Kouchibouguac every year from 2001–02 to 2025–26. The smallest gap was {differences[closest]:,} visits in {period(closest)}.",
        "Subtract Kouchibouguac’s annual count from Fundy’s in every year. All differences are positive. Select the smallest.",
        "When were the recorded visit counts for Fundy and Kouchibouguac national parks closest from 2001–02 through 2025–26?",
        period(closest), ["2001–02", "2017–18", "2025–26"], [(a, closest), (b, closest)])

    p = "Cape Spear Lighthouse" + site
    high = max(years, key=lambda y: count(p, y))
    add("cape-spear", "A Newfoundland lighthouse draws a crowd",
        f"Cape Spear Lighthouse National Historic Site recorded {count(p,high):,} visits in {period(high)}, its highest count from 2001–02 through 2025–26.",
        "Find the maximum in the 25 annual counts for the historic site. The site count does not tell us how many people entered the lighthouse itself.",
        f"Which Newfoundland historic site recorded {count(p,high):,} visits in {period(high)}?",
        "Cape Spear Lighthouse", ["Signal Hill", "Castle Hill", "Red Bay"], [(p, high), (p, end)])
    return rows


if __name__ == "__main__":
    generate("parks", "parkvisits", "e859257027ad4eb4c501ac59fe00b8e5b8d36b8f",
             "web/data/edition.json", "ed8ed5d424ab1949654ad1e59ab6c6c62f6b8a0091269f7284964fe6b231f91c", mine)
