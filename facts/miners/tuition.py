"""Reproduce tuition comparisons from the pinned Tuition Trail edition."""
import json
import re
from urllib.parse import quote
from _bench_snapshot import generate

SOURCE = "https://www150.statcan.gc.ca/t1/tbl1/en/tv.action?pid=3710000301"
ALL = "Total, field of study"
YEAR = "2025/2026"


def slug(name):
    return re.sub("[^a-z0-9]+", "-", name.lower()).strip("-")


def mine(raw):
    edition = json.loads(raw)
    table = edition["tuition"]
    rows = []

    def fee(field, place, year=YEAR):
        value = table[field][place][year]
        if type(value) is not int or year in edition["preliminary"]:
            raise ValueError(f"Review unpublished or preliminary fee for {field}, {place}, {year}")
        url = (f"https://coolcode.ca/tuitiontrail/records/{slug(field)}/{slug(place)}/"
               f"?academic-year={quote(year, safe='')}#tuition-bands")
        name = "All fields" if field == ALL else field
        return value, {"label": f"{name} · {place} · {year}", "value": f"${value:,}", "url": url}

    def add(key, title, fact, method, question, answer, others, *cells):
        proof = [cell[1] for cell in cells]
        rows.append(dict(id="tuition-" + key, topic="Undergraduate tuition", title=title,
                         fact=fact, method=method + " Statistics Canada weights annual fees by enrolment "
                         "for full-time Canadian undergraduates. Figures are in current Canadian dollars "
                         "before aid or rebates. Residency can affect the fee a student pays.",
                         question=question, answer=answer, options=[answer, *others], evidence=proof,
                         record=proof[0]["url"], source=SOURCE, publisher="Statistics Canada",
                         snapshot="Table 37-10-0003-01 · Tuition Trail edition checked " + edition["checked_at"][:10]))

    old = fee("Law", "Canada", "2006/2007")
    new = fee("Law", "Canada")
    ratio = new[0] / old[0]
    if ratio <= 2:
        raise ValueError("Review the comparison with double tuition")
    add("law-2006-2025", "Two decades of law tuition",
        f"Average Canadian law tuition for domestic undergraduates more than doubled in current dollars, from ${old[0]:,} in 2006–07 to ${new[0]:,} in 2025–26.",
        "Divide the later national law average by the earlier one and round to two decimals.",
        "Before adjusting for inflation, how many times the 2006–07 average did Canadian undergraduates pay for law tuition in 2025–26?",
        f"{ratio:.2f} times", ["1.12 times", "1.59 times", "3.18 times"], new, old)

    starts = range(2006, 2025)
    series = [fee(ALL, "Ontario", f"{y}/{y+1}") for y in range(2006, 2026)]
    drop, y, before, after = max((a[0]-b[0], y, a, b) for y, a, b in zip(starts, series, series[1:]))
    end = f"{y+1}–{str(y+2)[-2:]}"
    add("ontario-drop-2006-2025", "Ontario’s largest one-year drop",
        f"Across all fields combined, Ontario’s average domestic undergraduate tuition fell ${drop:,} in {end}, its biggest annual drop from 2006–07 to 2025–26.",
        "Use the all-fields Ontario series. Subtract each year’s average from the preceding year’s average across 19 consecutive pairs and take the largest decrease.",
        "When did Ontario’s all-fields domestic undergraduate tuition average fall the most in one year between 2006–07 and 2025–26?",
        end, ["2009–10", "2015–16", "2021–22"], after, before)

    a = fee("Nursing", "Newfoundland and Labrador")
    b = fee("Nursing", "Quebec")
    gap = abs(a[0]-b[0])
    add("nursing-gap-2025", "A near tie in nursing",
        f"In 2025–26, just ${gap:,} separated Quebec and Newfoundland and Labrador on average domestic undergraduate nursing tuition.",
        "Take the absolute difference between the two provincial nursing averages for the same academic year.",
        "How far apart were Quebec and Newfoundland and Labrador’s average domestic undergraduate nursing fees in 2025–26?",
        f"${gap:,}", ["$230", "$460", "$2,300"], a, b)

    provinces = set(table["Education"]) - {"Canada", "Yukon", "Nunavut", "Northwest Territories"}
    if len(provinces) != 10:
        raise ValueError("Review provincial coverage")
    ranking = sorted(((fee("Education", p), p) for p in provinces), key=lambda pair: pair[0][0], reverse=True)
    (high, place), (second, runner) = ranking[:2]
    add("education-high-2025", "Where education tuition topped the provincial list",
        f"{place} had the highest average domestic undergraduate tuition in education among the ten provinces in 2025–26, at ${high[0]:,}.",
        f"Rank the ten provincial education averages for 2025–26, excluding Canada and territories. {runner} ranked second.",
        "Which province had the highest average domestic undergraduate tuition in education in 2025–26?",
        place, ["Nova Scotia", "Ontario", "New Brunswick"], high, second, fee("Education", "Ontario"))

    dentistry = fee("Dentistry", "Canada")
    medicine = fee("Medicine", "Canada")
    gap = dentistry[0] - medicine[0]
    add("dentistry-medicine-2025", "The gap between dentistry and medicine",
        f"In 2025–26, Canada’s domestic undergraduates faced average annual tuition of ${dentistry[0]:,} in dentistry, ${gap:,} above the average for medicine.",
        "Subtract the national medicine average from the national dentistry average. This compares one academic year and excludes other costs and differences in program length.",
        "How much higher was Canada’s average annual domestic undergraduate tuition in dentistry than in medicine in 2025–26?",
        f"${gap:,}", ["$1,185", "$5,185", "$21,185"], dentistry, medicine)
    return rows


if __name__ == "__main__":
    generate("tuition", "tuitiontrail", "0a4f9d72f6c9e9d1de82b0c460a89edabfd33020",
             "web/data/edition.json", "3229c77e1a43f1d8b57ba99df6a6ab6a1202be63ca8ffb24a8f138b53918b08b", mine)
