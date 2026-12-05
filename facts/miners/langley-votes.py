"""Trace specific House questions across the three federal ridings named for Langley."""
import json
from _bench_snapshot import generate
from _record_cards import collection

HOUSE = "https://www.ourcommons.ca/members/en/votes/45/1/"
VAN_POPTA = 105811


def mine(raw):
    data = json.loads(raw)
    profiles = data["profiles"]
    votes = {v["number"]: v for v in data["votes"] if v["session"] == "45-1"}

    def local(number):
        vote = votes[number]
        assert list(map(len, vote["roll"])) == vote["totals"]
        return {profiles[i][0]: (profiles[i][1], profiles[i][2], choice)
                for group, choice in zip(vote["roll"][:2], ("Yea", "Nay"))
                for i in group if "Langley" in profiles[i][2]}

    cards, add = collection("langley-votes", "Langley MPs in the House of Commons",
                            "House of Commons of Canada", HOUSE + "239",
                            "45th Parliament, first session · Recorded votes through December 3, 2026")
    earlier, later = votes[178], votes[239]
    assert earlier["bill"] == later["bill"] == "C-39"
    assert earlier["subject"].startswith("2nd reading") and later["subject"].startswith("3rd reading")
    assert [earlier["date"], later["date"]] == ["2026-10-08", "2026-12-03"]
    assert earlier["outcome"] == later["outcome"] == "Agreed To"
    assert [local(i)[VAN_POPTA][2] for i in (178, 239)] == ["Yea", "Nay"]
    add("readings", "voterecord/#mp=105811&q=C-39", "One bill, two answers",
        "Langley MP Tako Van Popta voted yea at second reading of Bill C-39 and nay at third reading in 2026. The House approved both motions.",
        "Compare divisions 178 and 239. The first asked MPs to approve the bill in principle. "
        "The second asked them to adopt it at third reading. Separate motions on amendments also appear in the search. The votes alone cannot explain an MP’s reasons.",
        "How did Tako Van Popta vote on Bill C-39 at second and third reading in 2026?",
        "Yea, then nay", ["Nay, then yea", "Yea both times", "Nay both times"],
        [(label, f'{local(v["number"])[VAN_POPTA][2]} · House {v["totals"][0]} to {v["totals"][1]}')
         for label, v in [("Second reading · October 8", earlier), ("Third reading · December 3", later)]])
    for evidence, number in zip(cards[-1]["evidence"], (178, 239)):
        evidence["url"] = HOUSE + str(number)

    tie = votes[94]
    assert tie["date"] == "2026-03-26" and "Public Accounts" in tie["subject"]
    assert tie["outcome"] == "Tie" and tie["totals"] == [164, 164, 10]
    assert local(94)[VAN_POPTA][2] == "Yea"
    add("tie", "voterecord/#mp=105811&q=%2394", "An even split",
        "On March 26, 2026, Langley MP Tako Van Popta was one of 164 yeas on a Public Accounts report. Exactly 164 MPs voted nay.",
        "Open division 94 on the eighth Public Accounts Committee report. The House lists ten paired entries separately. "
        "Adding only yeas and nays gives the number of votes in the tied roll call.",
        "How many yea and nay votes combined made up the March 26, 2026 tie on the Public Accounts report?",
        sum(tie["totals"][:2]), ["164", "318", "338"],
        list(zip(("Yea", "Nay", "Paired"), tie["totals"])))
    cards[-1]["source"] = HOUSE + "94"

    budget = votes[50]
    assert budget["date"] == "2025-11-17" and budget["subject"] == "Budgetary policy"
    assert budget["totals"] == [170, 168, 0] and budget["outcome"] == "Agreed To"
    region = sorted(local(50).values())
    assert len(region) == 3 and all(row[2] == "Nay" for row in region)
    add("budget", "voterecord/#q=%2350", "Three ridings share a place name",
        "All three MPs with Langley in their riding names voted nay on the November 17, 2025 budget motion. It passed by two votes.",
        "Open the list of members in division 50 and find Langley. Each match represents a different federal riding. "
        "Subtract 168 nays from 170 yeas to get the national margin.",
        "How many ridings with Langley in their names appear in the November 17, 2025 Commons budget vote?",
        len(region), ["1", "2", "4"],
        [(riding, f"{name} · {choice}") for name, riding, choice in region] + [("House result", "170 to 168")])
    cards[-1]["source"] = HOUSE + "50"
    return cards


if __name__ == "__main__":
    generate("langley-votes", "voterecord", "6aeca92f4f12178eb1de85aa51509b4d3a8dabc2",
             "web/data/divisions.json", "47cfb77292f5c87257511c151452a3e513985eabf48aefee042f92ba0f07fca1", mine)
