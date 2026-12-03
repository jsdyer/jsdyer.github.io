"""Extract the leading pair in each riding and reconcile the candidate returns."""
import argparse
import hashlib
import io
import json
from pathlib import Path
import subprocess
import tarfile
from urllib.request import urlopen

REV = "32dc5409055f5c25f50a192b67c1d8f7ddefa34e"
REPO = "jsdyer/ballothistory"
DIGEST = "eb171aff3acbf5c5fb1598b6cca10c293487ae210d0c784dfd5f1a32651225b0"
TARGET = Path(__file__).resolve().parents[1] / "experiences/votes.json"


def snapshot(checkout):
    if checkout:
        archive = subprocess.check_output(["git", "-C", checkout, "archive", REV, "web/data"])
    else:
        with urlopen(f"https://codeload.github.com/{REPO}/tar.gz/{REV}", timeout=60) as response:
            archive = response.read()
    with tarfile.open(fileobj=io.BytesIO(archive)) as files:
        return {entry.name.split("web/data/", 1)[1]: files.extractfile(entry).read()
                for entry in files if entry.isfile() and "web/data/" in entry.name}


def candidate(label):
    # Drop the incumbent marker and keep the English affiliation from the return.
    name = label.split("/")[0].replace(" **", "")
    for party in ("Conservative", "Liberal", "Bloc Québécois", "Green Party", "NDP-New Democratic Party"):
        if name.endswith(" " + party):
            return name[:-len(party)].strip(), party.split("-")[0]
    raise ValueError(f"Review affiliation in {label}")


def extract(files):
    raw = files["group-10.json"]
    if hashlib.sha256(raw).hexdigest() != DIGEST:
        raise ValueError("Review the district summary for this edition")
    details = {}
    for path, content in files.items():
        if path.startswith("details/") and path.endswith(".json"):
            details.update(json.loads(content))
    districts = {}
    sources = set()
    for row in json.loads(raw):
        place, group, region, winner, first, gap, total, _, code, key, source = row
        candidates = sorted(details[key], key=lambda c: -c[1])
        if not (group == "Federal 2025" and key == f"fed-2025-{code}" and code not in districts
                and candidates[0][:2] == [winner, first] and first - candidates[1][1] == gap > 0
                and sum(c[1] for c in candidates) == total):
            raise ValueError(f"Check riding {code}")
        districts[code] = dict(name=place.split("/")[0].replace("--", "—"), region=region,
                               first=[*candidate(winner), first],
                               second=[*candidate(candidates[1][0]), first-gap], total=total)
        sources.add(source)
    if len(sources) != 1 or len(districts) != 343:
        raise ValueError("Review 2025 coverage and attribution")
    return dict(official=sources.pop(), snapshot=f"https://github.com/{REPO}/tree/{REV}/web/data",
                checked=json.loads(files["index.json"])["checked_at"][:10], districts=districts)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--checkout", type=Path)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    result = extract(snapshot(args.checkout))
    output = json.dumps(result, ensure_ascii=False, separators=(",", ":")).replace('},"', '},\n"') + "\n"
    if args.check:
        if TARGET.read_text(encoding="utf-8") != output:
            raise SystemExit("Rebuild and review votes.json")
    else:
        TARGET.parent.mkdir(exist_ok=True, parents=True)
        TARGET.write_text(output, encoding="utf-8")
    print(f"{len(result['districts'])} riding totals reconciled")
