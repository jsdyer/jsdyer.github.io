"""Read seven Lower Mainland school histories from BC's 24th public schools report."""
from decimal import Decimal
import re

from culture_snapshot import card, evidence, run

REVISION = "5cf8fff319997a66b282f0bddc31e31105ce21be"
BASE = "https://coolcode.ca/schoolhouseledger/schools/"


def link(name):
    return BASE + re.sub("[^a-z]+", "-", name.lower()) + "/"


def mine(read):
    data, url = read("web/data/edition.json")
    schools = data["schools"]
    if len(schools) != 7 or data["count"] != 38 or data["end"] != 1895:
        raise ValueError("Review school and year coverage")

    def year(name, end):
        return schools[name]["years"][str(end)]

    def scan(name):
        return data["source"] + "#page=" + str(schools[name]["page"])

    def row(name, end):
        values = year(name, end)
        label = f"{name.replace(',', '')} · {end-1}–{end%100:02d}"
        value = f"{values['enrolled']} enrolled, {values['daily']:.2f} present on average"
        return evidence(label, value, link(name))

    def add(name, key, *args):
        page = schools[name]["printed"]
        return dict(card("schools-" + key, *args), topic="Historic BC schools",
                    record=link(name), source=scan(name), input=url,
                    publisher="Province of British Columbia via the Internet Archive",
                    snapshot=f"24th Annual Report of the Public Schools of British Columbia, 1894–95. "
                             f"The scan opens at printed page {page}. Schoolhouse Ledger checked the report on {data['retrieved']}.")

    c, a, k, l = "Cloverdale", "Aldergrove", "Port Kells", "Langley"
    first, last = year(c, 1890), year(c, 1895)
    ratio = last["daily"] / first["daily"]
    if not 3.8 < ratio < 4 or last["enrolled"] >= 2 * first["enrolled"]:
        raise ValueError("Review Cloverdale trend")
    yield add(c, "cloverdale", "A much fuller classroom",
              f"From 1889–90 to 1894–95, average daily attendance at Cloverdale school in BC nearly quadrupled. "
              f"Enrolment rose from {first['enrolled']} to {last['enrolled']}.",
              "Divide the later daily average by the earlier one. Enrolment counts everyone registered during the school year.",
              "How many times its 1889–90 level was Cloverdale’s average daily attendance in 1894–95?",
              f"{ratio:.2f} times", ["1.78 times", "2.31 times", "5.04 times"],
              [row(c, 1890), row(c, 1895)])

    x, y = year(a, 1894), year(k, 1894)
    if x["daily"] != y["daily"]:
        raise ValueError("Check the attendance tie")
    yield add(k, "tie", "A tie to two decimal places",
              f"In 1893–94, Aldergrove and Port Kells in BC both averaged {x['daily']:.2f} pupils present per day. "
              f"Aldergrove enrolled {x['enrolled']} pupils and Port Kells {y['enrolled']}.",
              "Compare the two daily averages as printed on pages 260 and 315. Subtract the smaller enrolment from the larger.",
              "Aldergrove and Port Kells tied for average daily attendance in 1893–94. How far apart were their enrolments?",
              f"{x['enrolled']-y['enrolled']} pupils", ["2 pupils", "6 pupils", "22 pupils"],
              [row(a, 1894), row(k, 1894)])

    x, y = year(l, 1890), year(l, 1895)
    if x["enrolled"] != y["enrolled"] or y["daily"] <= x["daily"]:
        raise ValueError("Review Langley endpoints")
    yield add(l, "langley", "The same number on the roll",
              f"Langley school in BC enrolled {x['enrolled']} pupils in both 1889–90 and 1894–95. "
              f"Average daily attendance rose from {x['daily']:.2f} to {y['daily']:.2f}.",
              "Compare the first and last rows on printed page 297. The totals do not identify individual children.",
              "How many pupils did Langley school enrol in both 1889–90 and 1894–95?",
              x["enrolled"], [23, 35, 44], [row(l, 1890), row(l, 1895)])

    totals = {}
    for end in (1892, 1894, 1895):
        group = [year(n, end) for n in schools]
        totals[end] = (sum(r["enrolled"] for r in group), sum(Decimal(str(r["daily"])) for r in group))
    old, new = totals[1894], totals[1895]
    if old[0] <= new[0] or new[1] <= old[1]:
        raise ValueError("Review direction of change")
    yield add(c, "opposite-directions", "Fewer enrolments, fuller classrooms",
              f"Across seven BC schools, enrolment fell from {old[0]} to {new[0]} between 1893–94 and 1894–95, "
              f"yet their combined daily average rose from {old[1]:.2f} to {new[1]:.2f}.",
              "Open the seven school histories and add each column separately for both years. The sum uses each school’s "
              "own daily average. A pupil who transferred could appear on two rolls.",
              "Across Schoolhouse Ledger’s seven BC schools, what happened to total enrolments and summed daily averages from 1893–94 to 1894–95?",
              "Enrolments fell and attendance rose", ["Both rose", "Both fell", "Enrolments rose and attendance fell"],
              [evidence(label, f"{n} enrolments, summed daily averages {avg:.2f}", BASE)
               for label, (n, avg) in (("1893–94", old), ("1894–95", new))]
              + [evidence("Transcribed figures for all seven schools", "Open the pinned edition", url)])

    recent = [(n, year(n, 1895)) for n in schools]
    salaries = {r["salary"] for _, r in recent}
    costs = {r["spending"] for _, r in recent}
    if len(salaries) != 1 or len(costs) != 1:
        raise ValueError("Review common amounts")
    pay, cost = salaries.pop(), costs.pop()
    yield add(k, "salary", "Seven schools, one pay figure",
              f"BC’s 1894–95 report lists the same monthly teacher salary (${pay}) and annual expenditure "
              f"(${cost}) for all seven schools in Schoolhouse Ledger.",
              "Compare the salary and expenditure lines on printed pages 260, 274, 297, 298, 305, 315 and 333. "
              "These are historical dollars. The report gives a monthly salary and a separate annual school total.",
              "What monthly teacher salary did BC report at all seven Schoolhouse Ledger schools in 1894–95?",
              f"${pay}", ["$30", "$75", "$100"],
              [evidence(f"{n} · printed page {schools[n]['printed']}", f"${pay} monthly, ${cost} annual expenditure", scan(n))
               for n in (k, c, "Surrey Centre")] + [evidence("All seven schools", "Compare spending and salary in the saved edition", url)])

    ordered = sorted(recent, key=lambda pair: pair[1]["enrolled"])
    small, large = ordered[0], ordered[-1]
    if (small[0], large[0]) != (k, c):
        raise ValueError("Review enrolment extremes")

    def per_head(pair):
        return round(pair[1]["spending"] / pair[1]["enrolled"])
    yield add(k, "per-pupil", "The same spending spread over different rolls",
              f"In 1894–95, Port Kells and Cloverdale in BC each spent ${cost}. That works out to about "
              f"${per_head(small)} per enrolled pupil at Port Kells and ${per_head(large)} at Cloverdale.",
              "Divide each school’s reported annual expenditure by its enrolment and round to the nearest whole historical dollar. "
              "The report also prints a different cost based on average attendance.",
              "Which BC school enrolled more pupils for the same annual expenditure as Port Kells in 1894–95, with roughly $10 per enrolment?",
              c, [l, a, "Surrey Centre"], [row(k, 1895), row(c, 1895),
                  evidence("Port Kells expenditure", f"${cost}", scan(k)), evidence("Cloverdale expenditure", f"${cost}", scan(c))])

    gain = new[0] - totals[1892][0]
    part = last["enrolled"] - year(c, 1892)["enrolled"]
    yield add(c, "growth", "Where the extra enrolments were",
              f"From 1891–92 to 1894–95, seven schools in Langley and Surrey, BC, gained {gain} enrolments in total. "
              f"Cloverdale alone gained {part}, about {part/gain:.0%} of the net increase.",
              "Use the same seven school histories at both endpoints. Subtract the first total from the last, then divide "
              "Cloverdale’s gain by that difference. Some schools lost enrolments.",
              "Roughly what share of the net enrolment gain across Schoolhouse Ledger’s seven BC schools from 1891–92 to 1894–95 came from Cloverdale?",
              f"{part/gain:.0%}", ["20%", "40%", "60%"], [row(c, 1892), row(c, 1895),
                  evidence("All seven · 1891–92", totals[1892][0], BASE), evidence("All seven · 1894–95", new[0], BASE)])

    east = "Langley, East"
    ratios = sorted((r["daily"]/r["enrolled"], n, end)
                    for n, school in schools.items() for end, r in school["years"].items())
    peak, name, end = ratios[-1]
    if (name, end) != (east, "1890") or peak == ratios[-2][0] or len(ratios) != 38:
        raise ValueError("Review highest attendance ratio")
    yield add(east, "east", "The highest daily average relative to enrolment",
              f"In 1889–90, BC’s Langley East school averaged {peak:.0%} of its roll in class each day. "
              f"That was the highest share in Schoolhouse Ledger’s 38 school-year records.",
              "Divide each daily average by enrolment and rank all 38 available school-year rows. Round only after ranking. "
              "This ratio cannot tell us what fraction of school days an individual child attended.",
              "Which school had the highest daily attendance relative to enrolment in Schoolhouse Ledger’s 38 historical BC records?",
              "Langley East", [c, k, "Mud Bay"], [row(east, 1890), row(ratios[-2][1], int(ratios[-2][2])),
                  evidence("Highest ratio", f"{peak:.2%}", scan(east)), evidence("All 38 rows", "Compare the seven school histories", BASE)])


if __name__ == "__main__":
    run("schools", "schoolhouseledger", REVISION, mine)
