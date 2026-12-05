"""Count House divisions separately from bills, votes cast and paired entries."""
import json
from urllib.parse import quote

from _bench_snapshot import generate
from _record_cards import collection


def without_nays(votes):
    return sorted(v["number"] for v in votes if v["totals"][0] > 0 and v["totals"][1] == 0)


def mine(raw):
    votes = [v for v in json.loads(raw)["votes"] if v["session"] == "45-1" and v["number"] <= 239]
    by_number = {v["number"]: v for v in votes}
    assert len(votes) == 239 and set(by_number) == set(range(1, 240))
    assert all([len(group) for group in v["roll"]] == v["totals"] for v in votes)
    source = "https://www.ourcommons.ca/members/en/votes/45/1/"
    cards, add = collection(
        "commons-divisions", "House of Commons divisions", "House of Commons of Canada",
        "https://www.ourcommons.ca/members/en/votes", "45th Parliament, first session, divisions 1–239 through December 3, 2026",
    )

    def record(query):
        return "voterecord/#q=" + quote(query)

    def cite(*numbers):
        for item, number in zip(cards[-1]["evidence"], numbers):
            item["url"] = source + str(number)
        cards[-1]["source"] = source + str(numbers[0])

    day = sorted(v["number"] for v in votes if v["date"] == "2026-12-01")
    bill = [n for n in day if by_number[n]["bill"] == "C-39"]
    assert day == list(range(216, 232)) and bill == day[1:]
    add("sixteen", record("2026-12-01"), "Sixteen recorded votes on one day",
        "The Canadian House of Commons recorded 16 divisions on December 1, 2026. Fifteen concerned the same bill, C-39.",
        "Filter the House records by date and count division numbers. Compare the bill field with the first motion of the day. One bill can generate many votes on separate amendments.",
        "How many of the House’s 16 recorded divisions on December 1, 2026 concerned Bill C-39?",
        len(bill), ["1", "8", "16"],
        [("#216", by_number[216]["subject"]), ("#217–231", "Bill C-39"), ("Total divisions", len(day))])
    cite(216, 217)

    day = [v for v in votes if v["date"] == "2025-06-20" and v["bill"] == "C-5"]
    amendments = sorted(v["number"] for v in day if "report stage amendment" in v["subject"].lower())
    assert len(day) == 12 and amendments == list(range(23, 32))
    add("amendments", record("C-5 2025-06-20"), "Nine amendment votes on one bill",
        "Canadian MPs held 12 recorded votes on Bill C-5 on June 20, 2025. Nine were on report stage amendments.",
        "Filter by bill number and date. Read the subject of each division and count only motions labelled report stage amendment. A vote against an amendment does not establish opposition to the bill.",
        "How many of the 12 House divisions on Bill C-5 on June 20, 2025 were about report stage amendments?",
        len(amendments), ["2", "5", "12"],
        [("#23–31", "Report stage amendments"), ("#32", "Concurrence at report stage"), ("#33–34", "Third reading stage")])
    cite(23, 32, 34)

    vote = by_number[46]
    assert vote["date"] == "2025-11-04" and vote["totals"] == [338, 0, 0]
    add("agreement", record("#46"), "A division with 338 yeas",
        "On November 4, 2025, Canada’s House of Commons recorded 338 yeas and no nays on a committee report.",
        "Open division 46 of the first session of the 45th Parliament. Its tally covers recorded participants. A member without an entry has no recorded position here.",
        "How many MPs voted yea in House division 46 on November 4, 2025, when no nays were recorded?",
        vote["totals"][0], ["164", "306", "343"],
        [("Motion", vote["subject"]), *zip(["Yea", "Nay", "Paired"], vote["totals"])])
    cite(46)

    day = sorted(v["number"] for v in votes if v["date"] == "2026-04-22")
    assert day == [100, 101, 102, 103] and all(by_number[n]["totals"][2] == 18 for n in day)
    add("paired", record("2026-04-22"), "Why the third column matters",
        "In each of four Canadian House divisions on April 22, 2026, 18 MPs were listed as paired, separately from the yeas and nays.",
        "Read the paired count for each division. The House lists individual members in this column. Keep those entries separate from votes cast and avoid summing them as distinct people across motions.",
        "How many individual paired members did the House list in each of its four recorded divisions on April 22, 2026?",
        18, ["9", "36", "72"],
        [(f"#{n}", "{} yea, {} nay, {} paired".format(*by_number[n]["totals"])) for n in day])
    cite(*day)

    unanimous = without_nays(votes)
    assert len(unanimous) == 20 and unanimous[-1] == 234
    add("no-nays", record("45-1"), "How often did the House record no nays?",
        "Of the first 239 recorded divisions in Canada’s 45th Parliament, 20 had at least one yea and no nays.",
        "Count divisions 1 through 239 in the first session where the yea tally is positive and the nay tally is zero. This excludes decisions made without a recorded division. Paired and absent members do not count as yeas.",
        "How many of the first 239 recorded divisions in Canada’s 45th Parliament had yeas but no nays?",
        len(unanimous), ["0", "4", "68"],
        [("Divisions examined", len(votes)), ("With yeas and no nays", len(unanimous)),
         ("Matching division numbers", ", ".join(map(str, unanimous)))])
    cards[-1]["evidence"][-1]["url"] = source + str(unanimous[-1])
    return cards


if __name__ == "__main__":
    generate("commons-divisions", "voterecord", "63c0490c92d84b0eee99ec87218b841109265409",
             "web/data/divisions.json", "47cfb77292f5c87257511c151452a3e513985eabf48aefee042f92ba0f07fca1", mine)
