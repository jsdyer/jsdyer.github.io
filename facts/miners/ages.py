"""Reproduce age comparisons from the July 1 estimates used in Census Lens."""
import json
from _bench_snapshot import generate

BASE = "https://coolcode.ca/census-lens/ages/"
TABLE = "https://www150.statcan.gc.ca/t1/tbl1/en/tv.action?pid=1710014801"
REV = "2db1a66f766e07f0a342d66975c53a7c41efa014"
SHA = "f58acc6031ecd8f9e10e45cc2f1f539eb84b24413fec67a4f3c022870c070406"


def mine(raw):
    edition = json.loads(raw)
    places = edition["places"]
    years = range(2001, 2026)
    rows = []

    def data(code, year):
        return places[code]["years"][str(year)]

    def gap(code, year):
        r = data(code, year)
        return r["children"] - r["seniors"]

    def review(condition):
        if not condition:
            raise ValueError("Review the age comparisons for this edition")

    def cell(code, year, value=None):
        r = data(code, year)
        return dict(label=f"{places[code]['name']} · {year}",
                    value=value or f"{r['children']:,} aged 0–14 · {r['seniors']:,} aged 65+",
                    url=f"{BASE}{code.lower()}/#y{year}")

    def add(key, title, fact, method, question, answer, others, *proof):
        rows.append(dict(
            id="ages-" + key, topic="Population by age", title=title, fact=fact,
            method=method + " Statistics Canada estimates the population on July 1 using 2021 census "
            "metropolitan area (CMA) and census agglomeration (CA) boundaries. These areas can extend "
            "beyond city limits. Estimates can be revised.",
            question=question, answer=answer, options=[answer, *others], evidence=list(proof),
            record=proof[0]["url"], source=TABLE, publisher="Statistics Canada",
            snapshot="Table 17-10-0148-01 · Census Lens edition checked " + edition["checked"]))

    # Compare the published integers. Differences of one are properties of the estimates.
    ties = [(c, y) for c in places for y in years if gap(c, y) == 0]
    review(ties == [("2021S0504965", 2024)])
    c, y = ties[0]
    tied = data(c, y)["children"]
    add("terrace-tie", "An exact tie in Terrace",
        f"In 2024, the Terrace area of BC had the same estimated number of children under 15 and people aged 65 or older. Each group numbered {tied:,}.",
        f"Compare the two age counts in every area and year from 2001 through 2025. Terrace in {y} "
        f"was the only exact tie in {len(places) * len(years):,} pairs. The adjacent years show the change.",
        "Which BC area had exactly the same estimated number of children under 15 and residents aged 65+ in 2024?",
        "Terrace", ["Parksville", "Vernon", "Nanaimo"], cell(c, y), cell(c, y-1), cell(c, y+1))

    h, v = "2021S0503205", "2021S0503933"
    def first(c):
        return next(y for y in years if gap(c, y) < 0)
    y = first(h)
    review(y == first(v) and gap(h, y-1) > 0 and gap(v, y-1) > 0)
    add("two-coasts", "The same turning point on opposite coasts",
        f"In both metro Halifax and metro Vancouver, {y} was the first year since 2001 when the estimated population aged 65+ outnumbered children under 15.",
        "For each metro area, scan the series from 2001 for the first year with more people aged 65+ "
        f"than children aged 0–14. The margins that year were {-gap(h, y):,} in Halifax and {-gap(v, y):,} in Vancouver.",
        "Starting in 2001, when did residents aged 65+ first outnumber children under 15 in both the Halifax and Vancouver metro estimates?",
        str(y), ["2009", "2012", "2021"], cell(h, y-1), cell(h, y), cell(v, y-1), cell(v, y))

    def share(c, y, group):
        r = data(c, y)
        return 100 * r[group] / r["total"]

    def fraction(c, y, group):
        r = data(c, y)
        return cell(c, y, f"{r[group]:,} aged {'65+' if group == 'seniors' else '0–14'} "
                    f"out of {r['total']:,} · {share(c, y, group):.1f}%")

    ranked = sorted(places, key=lambda c: share(c, 2025, "seniors"))
    p, w = ranked[0], ranked[-1]
    review((p, w) == ("2021S0504860", "2021S0504939"))
    ratio = share(w, 2025, "seniors") / share(p, 2025, "seniors")
    add("parksville-wood-buffalo", "Two very different age profiles",
        f"In 2025, people aged 65+ made up {share(w, 2025, 'seniors'):.1f}% of BC’s Parksville area and "
        f"{share(p, 2025, 'seniors'):.1f}% of Alberta’s Wood Buffalo area, an almost eightfold difference.",
        f"These are the largest and smallest shares among {len(places)} areas in Census Lens. Divide each "
        f"65+ estimate by the local population, then divide the unrounded shares to get {ratio:.2f}.",
        "In the 2025 estimates, how many times as large was the share aged 65+ around Parksville as around Wood Buffalo?",
        "About 8 times", ["About 2 times", "About 4 times", "About 12 times"],
        fraction(w, 2025, "seniors"), fraction(p, 2025, "seniors"))

    a, b = sorted(places, key=lambda c: share(c, 2025, "children"), reverse=True)[:2]
    review((a, b) == ("2021S0504603", "2021S0504640"))
    add("manitoba-pair", "Manitoba takes the top two spots",
        f"Winkler and Thompson, both in Manitoba, had the largest estimated shares of children under 15 "
        f"among {len(places)} Canadian areas in Census Lens in 2025.",
        "Divide each area’s estimate for ages 0–14 by its all-ages estimate. Rank the unrounded shares "
        "from largest to smallest. Each area gets one entry regardless of population size.",
        "Which province had both of the top two areas for the share of residents under 15 in the 2025 Census Lens estimates?",
        "Manitoba", ["Alberta", "Saskatchewan", "Ontario"],
        fraction(a, 2025, "children"), fraction(b, 2025, "children"))

    t = "2021S0503535"
    review(data(t, 2025)["children"] > data(t, 2001)["children"] and
           share(t, 2025, "children") < share(t, 2001, "children"))
    increase = data(t, 2025)["children"] - data(t, 2001)["children"]
    add("toronto-count-share", "More children, a smaller share",
        f"Metro Toronto gained an estimated {increase:,} children under 15 from 2001 to 2025, yet their share "
        f"of the population fell from {share(t, 2001, 'children'):.1f}% to {share(t, 2025, 'children'):.1f}%.",
        "Subtract the earlier count of children from the later count. For the shares, divide each count "
        "by that year’s total population. Toronto’s overall population grew faster than its child population.",
        "What happened to metro Toronto’s estimated population under 15 between 2001 and 2025?",
        "The count rose and the share fell", ["The count fell and the share rose", "Both rose", "Both fell"],
        fraction(t, 2001, "children"), fraction(t, 2025, "children"))

    c = "2021S0504225"
    review(gap(c, 2004) == 1 and gap(c, 2005) < 0)
    r = data(c, 2004)
    add("cape-breton-one", "One apart in Cape Breton",
        f"Just one person separated the 2004 age estimates in the Cape Breton census agglomeration. Children under 15 numbered {r['children']:,} "
        f"and those aged 65+ numbered {r['seniors']:,}.",
        "Subtract the 65+ estimate from the child estimate for 2004. The next July, the older group led "
        f"by {-gap(c, 2005):,}. A difference of one in published estimates does not imply that level of precision.",
        "How far apart were the published 2004 estimates for ages 0–14 and 65+ in the Cape Breton census agglomeration?",
        "1 person", ["10 people", "100 people", "1,000 people"], cell(c, 2004), cell(c, 2005))

    c = "2021S0504755"
    ahead = [y for y in years if gap(c, y) > 0]
    review(ahead == list(range(2012, 2021)) and gap(c, 2011) < 0 and gap(c, 2021) < 0)
    add("weyburn-reversal", "Nine years between two switches",
        "Near Weyburn, Saskatchewan, children under 15 outnumbered people aged 65+ in every July estimate from 2012 to 2020. The older group led in 2011 and 2021.",
        "Compare the two counts each July and count the consecutive years when the younger group was larger. "
        "The first and last years both count.",
        "How many consecutive July estimates put children under 15 ahead of residents aged 65+ around Weyburn, starting in 2012?",
        f"{len(ahead)} years", ["3 years", "6 years", "12 years"],
        *(cell(c, y) for y in (2011, 2012, 2020, 2021)))

    def tally(year):
        n = sum(gap(c, year) > 0 for c in places)
        return n, dict(label=f"Areas with more children · {year}", value=f"{n} of {len(places)}", url=BASE)
    old, before = tally(2001)
    new, now = tally(2025)
    add("changing-majority", "How many areas still had more children?",
        f"Of {len(places)} Canadian areas in Census Lens, {old} had more children under 15 than people aged 65+ "
        f"in the 2001 estimates. By 2025, only {new} did.",
        "Count the areas where the younger group was strictly larger in each year. Each area counts once. "
        "The directory shows the latest totals. The pinned input contains both years for every area.",
        f"In how many of the {len(places)} Canadian areas in Census Lens did the 2025 estimates put ages 0–14 ahead of ages 65+?",
        str(new), ["52", "76", "124"], now, before)

    c = "2021S0503001"
    growth = data(c, 2025)["seniors"] / data(c, 2001)["seniors"]
    review(2.4 < growth < 2.5)
    add("st-johns-growth", "A growing older population in St. John’s",
        f"Metro St. John’s more than doubled its estimated population aged 65+, reaching {data(c, 2025)['seniors']:,} in 2025, "
        f"up from {data(c, 2001)['seniors']:,} in 2001.",
        f"Divide the later estimate for residents aged 65+ by the earlier estimate. The result is {growth:.2f}.",
        "How large was metro St. John’s estimated population aged 65+ in 2025 compared with 2001?",
        "About 2.4 times as large", ["About 1.1 times as large", "About 1.5 times as large", "About 3.2 times as large"],
        cell(c, 2001), cell(c, 2025))

    return rows


if __name__ == "__main__":
    generate("ages", "census-lens", REV, "web/data/age-estimates.json", SHA, mine)
