"""Reproduce riding comparisons from the 45th federal general election."""
import json
from urllib.parse import urlencode

from _bench_snapshot import generate

REV = "32dc5409055f5c25f50a192b67c1d8f7ddefa34e"
SHA = "eb171aff3acbf5c5fb1598b6cca10c293487ae210d0c784dfd5f1a32651225b0"
BASE = "https://coolcode.ca/ballothistory/?"


def review(condition):
    if not condition:
        raise ValueError("Review the 2025 federal riding comparisons")


def mine(raw):
    data = json.loads(raw)
    districts = {r[8]: r for r in data}
    review(len(data) == len(districts) == 343 and {r[1] for r in data} == {"Federal 2025"})
    review(len({r[10] for r in data}) == 1)
    rows = []

    def proof(r, value):
        name = r[0].split("/")[0].replace("--", "—")
        url = BASE + urlencode({"group": r[1], "q": r[9]})
        return dict(label=f"{name} · 2025", value=value, url=url)

    def votes(r):
        return proof(r, f"{r[4]:,} for the winner · {r[4]-r[5]:,} for the runner-up · margin of {r[5]:,}")

    def share(r):
        return proof(r, f"{r[4]:,} of {r[6]:,} valid votes · {100*r[4]/r[6]:.2f}%")

    def turnout(r):
        return proof(r, f"{r[7]:.1f}% turnout")

    def add(key, title, fact, method, question, answer, others, *evidence):
        rows.append(dict(id="elections-" + key, topic="Federal elections", title=title, fact=fact,
                         method=method, question=question, answer=answer, options=[answer, *others],
                         evidence=list(evidence), record=evidence[0]["url"], source=data[0][10],
                         publisher="Elections Canada",
                         snapshot="April 28, 2025 federal general election · Ballot History checked November 30, 2026"))

    k, y = districts["59016"], districts["47014"]
    review(k[4] == y[4] and y[5] > 20*k[5])
    add("same-count", "Two winners with exactly the same vote count",
        f"Kelowna and Yorkton—Melville both elected MPs with {k[4]:,} votes in 2025. One won by {k[5]:,} votes and the other by {y[5]:,}.",
        "Compare the winner totals in BC and Saskatchewan, then subtract each runner-up’s votes. "
        "The margin in Yorkton—Melville was more than 20 times the margin in Kelowna.",
        "Which Saskatchewan riding elected its MP with exactly as many votes as Kelowna in 2025?",
        "Yorkton—Melville", ["Regina—Lewvan", "Souris—Moose Mountain", "Regina—Wascana"], votes(k), votes(y))

    r = min(data, key=lambda x: abs(2*x[4]-x[6]))
    review(r[8] == "47006" and 2*r[4]-r[6] == 7)
    rest = r[6]-r[4]
    add("seven", "Seven votes ahead of everyone else combined",
        f"In Regina—Lewvan’s 2025 federal race, the winner beat the runner-up by {r[5]:,} votes but all other candidates combined by just {r[4]-rest}.",
        f"Subtract {r[4]:,} from the {r[6]:,} valid votes to get the combined opposition vote. "
        "That gives a different comparison from the usual margin over second place.",
        "By how many votes did the 2025 Regina—Lewvan winner outpoll all other candidates combined?",
        str(r[4]-rest), ["41", "309", "3,095"], votes(r), proof(r, f"{rest:,} votes for all other candidates combined"))

    top = sorted(data, key=lambda x: -x[7])
    review([r[8] for r in top[:3]] == ["11004", "35020", "11001"] and top[2][7] < 80)
    add("turnout", "Only two ridings above 80%",
        f"Only two Canadian ridings topped 80% turnout in the 2025 federal election. Malpeque reached {top[0][7]}% and Carleton reached {top[1][7]}%.",
        "Sort reported turnout across all 343 ridings. Cardigan came third, a percentage point below 80%. "
        "Turnout measures participation and includes rejected ballots.",
        "Which riding had Canada’s highest reported turnout in the 2025 federal election?",
        "Malpeque", ["Carleton", "Cardigan", "Charlottetown"], *map(turnout, top[:3]))

    w = districts["35118"]
    review(w[5] == 4)
    add("four-votes", "Four votes out of more than seventy thousand",
        f"Windsor—Tecumseh—Lakeshore recorded {w[6]:,} valid votes in the 2025 federal election. Just {w[5]} separated the top two candidates.",
        "Subtract the runner-up’s count from the winner’s count. The district total includes votes for the other candidates too.",
        "How many votes separated first and second in Windsor—Tecumseh—Lakeshore in the 2025 federal election?",
        str(w[5]), ["40", "400", "4,000"], votes(w), share(w))

    c = max(data, key=lambda x: x[6])
    north = [districts[k] for k in ("60001", "61001", "62001")]
    total = sum(r[6] for r in north)
    review(c[8] == "35020" and c[6] > total)
    add("territories", "One Ontario riding and three territories",
        f"In the 2025 federal election, Ontario’s Carleton riding recorded {c[6]:,} valid votes. Yukon, the Northwest Territories and Nunavut together recorded {total:,}.",
        f"Carleton had the most valid votes of any riding. Add the totals for the three territorial ridings "
        f"and subtract from Carleton’s count to get a difference of {c[6]-total:,}. These totals exclude rejected ballots.",
        "Which riding recorded the most valid votes in Canada’s 2025 federal election?",
        "Carleton", ["Ottawa Centre", "Sherwood Park—Fort Saskatchewan", "Halifax"],
        *(proof(r, f"{r[6]:,} valid votes") for r in [c, *north]))

    ranked = sorted(data, key=lambda x: x[4]/x[6])
    low, high = ranked[0], ranked[-1]
    review((low[8], high[8]) == ("24018", "47012"))
    add("shares", "How much of the vote won a seat?",
        f"In Canada’s 2025 federal election, winning shares ranged from {100*low[4]/low[6]:.1f}% in Chicoutimi—Le Fjord to {100*high[4]/high[6]:.1f}% in Souris—Moose Mountain.",
        "Divide each winning count by all valid votes in that riding. Rank the 343 fractions before rounding. "
        "A candidate can win with less than half if every other candidate has fewer votes.",
        "About what share of valid votes was the smallest winning share in Canada’s 2025 federal election?",
        f"{100*low[4]/low[6]:.1f}%", ["24.1%", "44.1%", "50.1%"], share(low), share(high))

    a, b = districts["24069"], districts["59040"]
    review(a[5] == b[5] and a[4] != b[4])
    add("matching-margins", "The same margin in Montréal and Vancouver",
        f"Saint-Léonard—Saint-Michel and Vancouver Quadra had identical winning margins in the 2025 federal election. Both winners finished {a[5]:,} votes ahead.",
        "Compare first and second place in each riding. The winning totals differ, but subtracting the runner-up’s votes gives the same gap.",
        "Which Vancouver riding matched Saint-Léonard—Saint-Michel’s winning margin in the 2025 federal election?",
        "Vancouver Quadra", ["Vancouver Kingsway", "Vancouver East", "Vancouver Centre"], votes(a), votes(b))

    island = sorted((r for r in data if r[2] == "Prince Edward Island"), key=lambda r: r[6])
    small = island[0]
    review(len(island) == 4 and small[8] == "11002" and small[5] > max(r[5] for r in island[1:]))
    add("island", "The fewest votes and the widest lead on PEI",
        f"Charlottetown had PEI’s fewest valid votes in the 2025 federal election ({small[6]:,}) and its largest winning margin ({small[5]:,} votes).",
        "Rank the four Prince Edward Island ridings twice, first by valid votes and then by the winner’s lead over second place in votes.",
        "Which PEI riding had the biggest winning margin in votes in the 2025 federal election?",
        "Charlottetown", ["Egmont", "Malpeque", "Cardigan"],
        *(proof(r, f"{r[6]:,} valid votes · margin of {r[5]:,}") for r in island))

    a, b = districts["24032"], districts["35095"]
    review(a[4] == b[4] and 2*a[4] < a[6] and 2*b[4] > b[6])
    add("majority", "One vote count, two different shares",
        f"In 2025, {a[4]:,} federal votes won both La Prairie—Atateken and Scarborough North. Only in Scarborough North was that more than half the valid vote.",
        "Divide the identical winning count by each riding’s valid vote total. The smaller total in Scarborough North gives the winner a larger share.",
        "Two MPs each won 29,418 votes in 2025. Where did that count exceed half the riding’s valid votes?",
        "Scarborough North only", ["La Prairie—Atateken only", "Both ridings", "Neither riding"], share(a), share(b))
    return rows


if __name__ == "__main__":
    generate("elections", "ballothistory", REV, "web/data/group-10.json", SHA, mine)
