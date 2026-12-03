"""Rebuild the early internet quiz from FreeNet Echo's cited milestones.

Use --check to compare, with optional --checkout PATH for an offline run.
The opening dates refer to the networks' own accounts, independent of when
a web archive first captured their homepages.
"""
import argparse
from datetime import date
from hashlib import sha256
import json
from pathlib import Path
from urllib.request import urlopen

REV = "ca74460c124bfaec475fc0f2ee3cc1d7c05d9667"
INPUT = f"https://raw.githubusercontent.com/jsdyer/freenet-echo/{REV}/web/config.json"
DIGEST = "4ec9c9ef065753d67970a5a03382d7a4fbc654e3b2069d6f77df696bf0919b62"
OUT = Path(__file__).resolve().parents[1] / "data/early-internet.json"


def mine(data):
    if sha256(data).hexdigest() != DIGEST:
        raise ValueError("Review changes to FreeNet Echo milestones before replacing the snapshot")
    profiles = {p["id"]: p for p in json.loads(data)["networks"]}
    rows = []

    def add(key, title, events, publisher, fact, method, question, answer, others):
        left = events[0][0]
        right = next((name for name, _ in events if name != left), "ottawa" if left != "ottawa" else "halifax")
        evidence = []
        for name, when in events:
            profile = profiles[name]
            event, = [row for row in profile["history"] if row[0] == when]
            url = f"https://coolcode.ca/freenet-echo/?left={left}&right={right}#milestone-{name}-{when}"
            evidence.append(dict(label=profile["name"] + " · " + when, value=event[1], url=url))
            if name != left:
                evidence.append(dict(label="Second network history", value=profile["name"], url=profile["source"]))
        source = profiles[left]["source"]
        if len(evidence) == 1:
            evidence.append(dict(label="Document", value=publisher, url=source))
        rows.append(dict(id="internet-" + key, topic="Early Canadian internet", title=title,
            fact=fact, method=method, question=question, answer=answer,
            options=sorted([answer, *others], key=lambda x: sha256((key + x).encode()).digest()),
            record=evidence[0]["url"], source=source, publisher=publisher, evidence=evidence,
            snapshot="FreeNet Echo · Historical milestones · " + ", ".join(d for _, d in events),
            input=INPUT))

    ottawa = ("ottawa", "1993-02-01")
    halifax = ("halifax", "1994-06-16")
    gap = (date.fromisoformat(halifax[1]) - date.fromisoformat(ottawa[1])).days
    add("opening-gap", "Two public openings", [halifax, ottawa], "Chebucto Community Net history",
        f"Halifax’s Chebucto Community Net went public on June 16, 1994, exactly {gap} days after Ottawa’s National Capital FreeNet formally opened.",
        "Subtract Ottawa’s formal opening on February 1, 1993 from Halifax’s public launch on June 16, 1994. Both network histories are linked below.",
        "How many days separated the public openings of Ottawa’s National Capital FreeNet and Halifax’s Chebucto Community Net?",
        f"{gap} days", ["50 days", "365 days", "730 days"])

    add("library", "Library modems before opening day", [("ottawa", "1992-09"), ottawa],
        "National Capital FreeNet history",
        "Ottawa’s National Capital FreeNet received donated modems for the public library in September 1992, months before its formal opening.",
        "Read the September donation in the network history alongside the February public opening. The donation date does not establish when patrons first went online.",
        "Which Ottawa institution was the September 1992 donation of FreeNet modems and communications equipment meant to connect?",
        "Ottawa Public Library", ["National Gallery of Canada", "Ottawa City Hall", "National Arts Centre"])

    add("toronto-accounts", "Thousands of accounts in Toronto",
        [("toronto", "1994-12-29"), ("toronto", "1994-11-03")], "Canadian Community Networks Directory",
        "Toronto Free-Net already had about 14,000 activated accounts by December 29, 1994, according to the Canadian Community Networks Directory.",
        "Read the Toronto entry’s December count of activated accounts. The directory lists applications separately and does not measure how often people logged in.",
        "Roughly how many activated accounts did the directory report for Toronto Free-Net on December 29, 1994?",
        "14,000", ["1,400", "27,000", "140,000"])

    add("calgary", "High-speed service in 1996", [("shaw", "1996-11-12")], "Shaw filing with the SEC",
        "Shaw dates the launch of its high-speed internet service to November 12, 1996, in Calgary.",
        "Find November 12 in Shaw’s filing. The company identifies the city and launch date for its own service.",
        "In which city does Shaw say it launched high-speed internet service on November 12, 1996?",
        "Calgary", ["Edmonton", "Vancouver", "Winnipeg"])

    add("sympatico", "Two portals, one address", [("sympatico", "2004-06-09")], "BCE annual filing with the SEC",
        "Bell Canada and Microsoft combined their web portals at Sympatico.MSN.ca on June 9, 2004, according to BCE’s annual filing.",
        "Find the Sympatico.MSN.ca launch in BCE’s filing. The launch date precedes the reporting year of the filing.",
        "Which company partnered with Bell Canada to launch the combined Sympatico portal in June 2004?",
        "Microsoft", ["Yahoo", "AOL", "Google"])
    return rows


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--checkout", type=Path)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    data = (args.checkout / "web/config.json").read_bytes() if args.checkout else urlopen(INPUT, timeout=60).read()
    text = json.dumps(mine(data), ensure_ascii=False, indent=2) + "\n"
    if args.check:
        if OUT.read_text(encoding="utf-8") != text:
            raise SystemExit("Early internet facts differ from reviewed inputs")
    else:
        OUT.write_text(text, encoding="utf-8")
