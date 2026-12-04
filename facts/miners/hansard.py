"""Reproduce House word counts for two fixed windows in the English Hansard."""
from culture_snapshot import card, evidence, run

REVISION = "fd50458e1cbab2df561ec24747e6f71185f44326"
BASE = "https://coolcode.ca/hansardlines/history/"
HOUSE = "https://www.ourcommons.ca"


def mine(read):
    data, url = read("web/data/history.json")
    rows = sorted(data["rows"])
    earlier = [r for r in rows if r[0] < "2025-03-04"][-50:]
    later = [r for r in rows if r[0] >= "2025-03-04"][:50]
    if len(earlier) != 50 or len(later) != 50:
        raise ValueError("Need two complete windows")

    def add(key, terms, title, statement, question, others):
        record = BASE + key + "/"
        indices = {data["phrases"].index(t) for t in terms}
        def window(group):
            mentions = sum(n for row in group for i,n,_ in row[5] if i in indices)
            words = sum(row[4] for row in group)
            rate = mentions * 10000 / words
            sample, anchor = next((r,anchor) for r in group for i,_,anchor in r[5] if i in indices and anchor)
            day, parliament, session, sitting = sample[:4]
            link = f"{HOUSE}/DocumentViewer/en/{parliament}-{session}/house/sitting-{sitting}/hansard#Int-{anchor}"
            return f"{mentions:,}", [
                evidence(f"{group[0][0]} to {group[-1][0]}", f"{mentions:,} mentions in {words:,} words · {rate:.2f} per 10,000", record),
                evidence("Read an example", day, link)]
        a, first = window(earlier)
        b, second = window(later)
        method = ("Count exact matches in the English edition, including translations. Divide the total by all indexed words in each window and multiply by 10,000. "
                  "The 50 Canadian House sittings before March 4, 2025 end December 17, 2024. The next 50 start May 26, 2025, after an election. "
                  "Mentions can repeat in one speech and the counts cannot establish a cause.")
        row = card("hansard-"+key, title, statement.format(a=a,b=b), method, question, b, others, first+second)
        return dict(row,topic="House of Commons debates",record=record,source=HOUSE+"/en/parliamentary-business",
                    publisher="House of Commons of Canada",snapshot="Hansard Lines · English debates · December 4, 2026 edition",input=url)

    yield add("tariffs", ["tariff","tariffs"], "Tariffs across two Parliaments",
              "Canada’s English Hansard used “tariff” or “tariffs” {a} times in the 50 House sittings before March 4, 2025 and {b} times in the next 50.",
              "How often did “tariff” or “tariffs” appear in the English debates of Canada’s first 50 House sittings after March 4, 2025?",
              ["396","794","2,428"])
    yield add("trade-war", ["trade war"], "Two words in the Commons",
              "“Trade war” appeared {a} times in Canada’s English Hansard in the 50 House sittings before March 4, 2025 and {b} times in the next 50.",
              "How often did “trade war” appear in Canada’s English Hansard in the first 50 House sittings after March 4, 2025?",
              ["4","23","184"])
    yield add("ferries", ["ferries"], "Ferries in the parliamentary record",
              "Canada’s English Hansard used the word “ferries” {a} times in the last 50 House sittings of 2024 and {b} times in the first 50 of 2025.",
              "How many times did the plural “ferries” appear in Canada’s English Hansard in the first 50 House sittings of 2025?",
              ["2","16","42"])


if __name__ == "__main__":
    run("hansard", "hansardlines", REVISION, mine)
