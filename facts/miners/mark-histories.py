"""Read filing dates and dated outcomes for named Canadian applications."""
import json
from datetime import date

from _bench_snapshot import generate
from _record_cards import collection


def mine(raw):
    data = json.loads(raw)
    rows = {r["number"]: r for r in data["records"]}
    assert data["checked_at"] == "2026-12-04" and len(rows) == 24
    cards, add = collection(
        "mark-histories", "Canadian trademark histories", "Canadian Intellectual Property Office",
        rows["0871883"]["source"], "CIPO records checked December 4, 2026",
    )
    first, later = rows["0607708"], rows["0871883"]
    assert first["name"] == later["name"] == "COFFEE CRISP"
    assert first["status"] == "ABANDONED" and later["registered"] == "1999-04-01"
    abandoned, = [a["date"] for a in first["actions"] if a["label"] == "Abandoned"]
    assert abandoned == "1992-08-07"
    add(
        "coffee", "trademarktrail/?a=0871883&b=0607708#compare", "One name, two ice cream applications",
        "One Canadian COFFEE CRISP ice cream application was abandoned in 1992. Another reached registration on April 1, 1999.",
        "Follow each application number through its own action history. These two records describe separate filings.",
        "What year did COFFEE CRISP application 0871883 reach registration in Canada?",
        "1999", ["1988", "1992", "1998"],
        [("0607708 abandoned", abandoned), ("0871883 filed", later["filed"]), ("0871883 registered", later["registered"])],
    )
    cards[-1]["evidence"][0]["url"] = first["source"]
    r = rows["0602758"]
    days = (date.fromisoformat(r["registered"]) - date.fromisoformat(r["filed"])).days
    assert r["status"] == "EXPUNGED" and r["name"] == "MR. DONAIR THE ORIGINAL & DESIGN"
    add(
        "donair", "trademarktrail/records/0602758/", "How long did a donair trademark take?",
        f"Canada’s MR. DONAIR THE ORIGINAL & DESIGN application took {days:,} days from filing to registration in 1991. CIPO later marked the registration expunged.",
        "Subtract the filing date from the registration date. The status belongs to this particular design application.",
        "How many calendar days elapsed between filing and registration for Canadian application 0602758?",
        f"{days:,}", ["129", "365", "2,910"],
        [("Filed", r["filed"]), ("Registered", r["registered"]), ("Status on December 4, 2026", r["status"])],
    )
    cards[-1]["source"] = r["source"]
    r = rows["0170580"]
    assert r["name"] == "BLUENOSE" and r["registered"] == r["filed"] == "1937-04-14"
    add(
        "bluenose", "trademarktrail/records/0170580/", "Two dates coincide for BLUENOSE",
        "Canada’s BLUENOSE trademark record 0170580 gives April 14, 1937 as both the filing and registration date.",
        "Compare the two dates printed in this historical record. They do not establish how long officials spent reviewing the application.",
        "Which year appears in both date fields on Canadian BLUENOSE application 0170580?",
        "1937", ["1921", "1949", "1967"],
        [("Filed", r["filed"]), ("Registered", r["registered"]), ("Registration", r["registration_number"])],
    )
    cards[-1]["source"] = r["source"]
    return cards


if __name__ == "__main__":
    generate("mark-histories", "trademarktrail", "976212dcf89619fd520214fb6e51c49a612812b1",
             "data/register.json", "df48387ffe3f40c5518592b7a38645b6f979e936c9443de8d11b5504bcfaf8ec", mine)
