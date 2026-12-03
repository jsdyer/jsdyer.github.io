"""Compare listings in the Post Office Department's 1 July 1874 directory."""
from collections import Counter

from culture_snapshot import card, evidence, run

BASE = "https://coolcode.ca/postmarkplaces/postal-directory-1874/"
REVISION = "19bbb1bd8963e9e9069a4c6639d1df018a5ccd9f"


def mine(read):
    data, url = read("web/postal-directory-1874/edition.json")
    if data["edition"] != "1874-07-01":
        raise ValueError("Review the postal edition")
    rows = data["offices"]

    def add(slug, path, page, *args):
        source = data["pageSource"] + f"#Page_{page}" if page else data["pageSource"]
        return dict(card("postmarks-" + slug, *args), topic="Canadian postal history",
                    record=BASE + path, source=source, publisher="Post Office Department via Project Gutenberg",
                    snapshot="List of Post Offices in Canada, 1 July 1874. Postmark Places transcription of ebook 60516.",
                    input=url)

    plain = [r for r in rows if r[0] == "Springfield"]
    way = [r for r in rows if r[0] == "Springfield, W. O."]
    count = len(plain + way)
    provinces = len({r[3] for r in plain + way})
    if Counter(r[3] for r in plain + way)["NB"] != 2 or not all(any(r[3] == "NB" for r in group) for group in (plain, way)):
        raise ValueError("Review New Brunswick Springfield listings")
    yield add("springfields", "?office=Springfield", 132, "Which Springfield?",
              f"Canada’s July 1874 postal directory lists {count} Springfields in {provinces} provinces. "
              "New Brunswick had both a Springfield and a Springfield way office.",
              "Count both exact printed names on page 132, then count distinct provinces. W. O. means way office.",
              "Including way offices, how many Springfield entries appear in Canada’s July 1874 postal directory?",
              count, [2, 4, 10],
              [evidence(name, ", ".join(r[3] for r in group), BASE + "?office=Springfield")
               for name, group in (("Springfield", plain), ("Springfield, W. O.", way))])

    victoria = [r for r in rows if r[0] == "Victoria"]
    if {r[3] for r in victoria} != {"BC", "PE"} or len(victoria) != 2 or victoria[1][5] != victoria[0][5] + 1:
        raise ValueError("Review Victoria offices")
    yield add("two-victorias", "?office=Victoria", victoria[0][5], "A Victoria on each coast",
              "Canada’s July 1874 postal directory lists Victoria in both British Columbia and Prince Edward Island, on consecutive printed pages.",
              "Keep only the exact office name Victoria. Compare the province, postmaster and printed page of both rows.",
              "Besides British Columbia, which province had a post office listed simply as Victoria in July 1874?",
              "Prince Edward Island", ["New Brunswick", "Ontario", "Nova Scotia"],
              [evidence(r[3] + " · " + r[4], f"Page {r[5]}", data["pageSource"] + f"#Page_{r[5]}") for r in victoria])

    counts = Counter(r[3] for r in rows)
    west = counts["BC"] + counts["MB"]
    if counts["PE"] <= 2 * west:
        raise ValueError("Review the island comparison")
    yield add("island", "prince-edward-island/", None, "An island with more than twice the listings",
              f"In July 1874, Canada’s postal directory listed {counts['PE']} offices in Prince Edward Island, "
              f"more than twice the {west} in British Columbia and Manitoba combined.",
              "Count directory rows by province, including way offices. Add Manitoba and British Columbia. "
              "The figures count listings, without adjusting for population or land area.",
              "How many Prince Edward Island offices appear in the July 1874 Canadian postal directory?",
              counts["PE"], [west, 90, 360],
              [evidence(name, f"{counts[key]} listings", BASE + name.lower().replace(" ", "-") + "/")
               for name, key in (("Prince Edward Island", "PE"), ("British Columbia", "BC"), ("Manitoba", "MB"))])

    savings = Counter(r[3] for r in rows if r[7])
    if set(savings) != {"ON", "QC"}:
        raise ValueError("Review savings marks")
    total = sum(savings.values())
    yield add("savings", "", None, "Post offices with a savings bank mark",
              f"Of {len(rows):,} entries in Canada’s July 1874 postal directory, {total} carry the savings bank mark. "
              "Every one is in Ontario or Quebec.",
              "Select the savings bank service in the directory and count the marked rows by province. "
              "This counts printed designations only. An unmarked entry cannot establish which other services were available.",
              "Which two provinces account for every savings bank mark in Canada’s July 1874 postal directory?",
              "Ontario and Quebec", ["Ontario and Manitoba", "Quebec and New Brunswick", "Nova Scotia and Ontario"],
              [evidence("Ontario", savings["ON"], BASE + "ontario/"),
               evidence("Quebec", savings["QC"], BASE + "quebec/"), evidence("All other listed provinces", 0)])

    changed, closed = len(data["renames"]), len(data["closures"])
    entry, = [r for r in data["renames"] if r[0] == "Etobicoke"]
    new = entry[3].rstrip(".")
    yield add("renames", "changes/", entry[4], "A new name for Etobicoke’s post office",
              f"Canada’s 1874 postal directory records {changed} name changes and {closed} closures in its appendices. "
              f"One Ontario office went from Etobicoke to {new}.",
              "Count rows separately in the two appendices. Read the old and new office names on the Etobicoke line. "
              "The change applies to the post office.",
              "What new post office name does Canada’s 1874 postal directory give for Etobicoke?",
              new, ["Allandale", "Palmerston", "Dixville"],
              [evidence("Name changes", changed), evidence("Closures listed", closed),
               evidence(f"Etobicoke · page {entry[4]}", new)])


if __name__ == "__main__":
    run("postmarks", "postmarkplaces", REVISION, mine)
