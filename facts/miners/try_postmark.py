"""Derive a mail-matching puzzle from three reviewed Langley office histories."""
import argparse
from datetime import date, timedelta
from hashlib import sha256
import json
from pathlib import Path
import subprocess
from urllib.request import urlopen

REV = "bb270ce9efaf960ca5ccbbbe61f8a7452d1eca7b"
PATH = "sources/records.json"
URL = f"https://raw.githubusercontent.com/jsdyer/postmarkplaces/{REV}/{PATH}"
SHA = "288937d05a0fc6b83a76ce141dac5be533ef20797576d4ada676ff97992842a1"
OFFICES = ("station-innes", "station-prairie", "station-fort")
# Each row identifies the sample, its mate, and a decoy by office and day.
# These are simulated dates in the recorded name spans, not surviving letters.
DEALS = (
    (0, "1911-05-15", 0, "1911-05-16", 1, "1911-05-16"),
    (2, "1912-07-01", 2, "1912-06-30", 1, "1912-06-30"),
    (1, "1911-05-16", 1, "1911-05-17", 0, "1911-05-15"),
    (1, "1955-06-01", 1, "1955-05-31", 2, "1912-06-30"),
    (0, "1883-11-01", 0, "1911-05-14", 1, "1911-05-18"),
    (2, "1911-05-16", 2, "1912-07-02", 1, "1955-06-02"),
    (1, "1955-06-02", 1, "1955-06-01", 2, "1912-06-29"),
    (0, "1912-07-01", 0, "1911-05-15", 1, "1911-05-17"),
)


def build(records):
    offices = []
    for key in OFFICES:
        entry, = [r for r in records if r["id"] == key]
        first, last = entry["names"]
        if entry["closed"] or entry["region"] != "Langley, BC":
            raise ValueError("Recheck office histories")
        start = first["from"]
        lower = start or entry["before"]
        if date.fromisoformat(lower) >= date.fromisoformat(last["from"]):
            raise ValueError("Recheck postal dates")
        offices.append(dict(id=key, start=lower, before=start is None, old=first["name"],
                            new=last["name"], change=last["from"]))
    sources = {r["source"] for r in records if r["id"] in OFFICES}
    source, = sources
    if not source.startswith("https://web-docs.tol.ca/") or not source.endswith("#page=65"):
        raise ValueError("Verify the Township of Langley source page")
    if offices[0]["change"] != offices[1]["start"] or offices[0]["old"] != offices[1]["old"]:
        raise ValueError("Review the transfer date")

    def mark(index, day):
        when = date.fromisoformat(day)
        active = []
        for office in offices:
            if when < date.fromisoformat(office["start"]):
                active.append(None)
            else:
                active.append(office["new"] if day >= office["change"] else office["old"])
        if not active[index] or active.count(active[index]) != 1:
            raise ValueError("Each mark needs one distinct match in the archive")
        return dict(office=index, day=day, name=active[index])

    deals = []
    for a, ad, b, bd, c, cd in DEALS:
        if a != b or a == c or ad == bd:
            raise ValueError("Check card pairing")
        deals.append([mark(a, ad), mark(b, bd), mark(c, cd)])
    if date.fromisoformat(deals[0][0]["day"]) + timedelta(days=1) != date.fromisoformat(offices[0]["change"]):
        raise ValueError("Check the opening puzzle")
    return dict(input=URL, source=source, offices=offices, deals=deals)


def extract(raw):
    if sha256(raw).hexdigest() != SHA:
        raise ValueError("Review the Postmark Places edition before rebuilding the postmark story")
    return build(json.loads(raw)["offices"])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--checkout", type=Path, help="Local postmarkplaces repository")
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    if args.checkout:
        raw = subprocess.check_output(["git", "-C", args.checkout, "show", f"{REV}:{PATH}"])
    else:
        with urlopen(URL, timeout=60) as response:
            raw = response.read()
    text = json.dumps(extract(raw), indent=2) + "\n"
    target = Path(__file__).resolve().parents[1] / "experiences/postmark.json"
    if args.check:
        if target.read_text(encoding="utf-8") != text:
            raise SystemExit(f"Regenerate {target}")
    else:
        target.write_text(text, encoding="utf-8")
    print("Langley office histories and postmark pairs verified")
