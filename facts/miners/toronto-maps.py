"""Reproduce five visual readings of Goad's Toronto insurance maps.

Run with --check, optionally --checkout PATH to a Toronto Fire Plates checkout.
The descriptions are human readings of the linked scans. Hash checks require
a fresh visual review before substituting any other image or plate index.
"""
import argparse
from hashlib import sha256
import json
from pathlib import Path
from urllib.parse import quote
from urllib.request import urlopen

REV = "b3fce0865507025336a788e0c6828c7bfb56e1cf"
RAW = f"https://raw.githubusercontent.com/jsdyer/torontofireplates/{REV}/"
OUT = Path(__file__).resolve().parents[1] / "data/toronto-maps.json"


def checked(path, digest, checkout):
    data = (checkout / path).read_bytes() if checkout else urlopen(RAW + path, timeout=60).read()
    if sha256(data).hexdigest() != digest:
        raise ValueError(f"Review the changed map input {path}")
    return data


def mine(checkout):
    index = json.loads(checked("data/plates.json",
        "2075d4a330c8c9a05b364ef585c6f7aca6353dcb59c7ed8bd8e9b2225eb1e8de", checkout))
    places = {p["slug"]: p for p in index["places"]}
    rows = []

    def add(slug, year, digest, title, fact, method, landmarks, question, answer, others):
        path = f"web/maps/{slug}-{year}.webp"
        checked(path, digest, checkout)
        place = places[slug]
        i = ("1884", "1890").index(year)
        plate, page = place["plates"][i], place["pages"][i]
        edition = index["editions"][year]
        source = "https://commons.wikimedia.org/wiki/" + quote("File:" + edition["file"])
        choices = sorted([answer, *others], key=lambda x: sha256((slug + x).encode()).digest())
        rows.append(dict(id="toronto-" + slug, topic="Toronto fire maps", title=title, fact=fact,
            question=question, answer=answer, options=choices,
            method=f"Select {year} in the map comparison. {method} This describes the printing on the map.",
            record=f"https://coolcode.ca/mapeditions/torontofireplates/results/{slug}/", source=source,
            publisher=f"Charles E. Goad · {year} atlas scan",
            evidence=[dict(label=label, value=value) for label, value in landmarks] + [
                dict(label="Full atlas scan", value=f"Plate {plate}, PDF page {page}",
                     url=edition["pdf"] + f"#page={page}")],
            snapshot=f"{edition['title']} · Library and Archives Canada {edition['record']} · Plate {plate}",
            input=RAW + path))

    add("front-street-rail-yards", "1884",
        "306016403982a074de249cee536ffd7879d37a078402da3cf9df3504ec310454",
        "Parliament faced a freight shed",
        "Goad’s 1884 Toronto map puts Ontario’s Parliament Buildings on Front Street West, directly across the street from a railway freight shed.",
        "Find John Street at Front. Read the label just east of John, then look across Front toward the railway tracks.",
        [("North of Front Street West", "Ontario Government, Parliament Buildings"),
         ("South of Front Street West", "Freight Shed")],
        "On Goad’s 1884 Front Street map, what faces Ontario’s Parliament Buildings across the street?",
        "A railway freight shed", ["A market hall", "A public library", "A hotel"])

    add("toronto-island", "1884",
        "385fd881416d2fecbdedaf571663e489e0407b74e939a3f80018304910a3212f",
        "A place to walk and swim",
        "An 1884 map of Toronto Island labels a lakeside strip “Promenade and Beach” and marks public bathing grounds right beside it.",
        "Follow the Lake Ontario shore. Zoom in just inland of the word “and” to read the smaller label.",
        [("Lake Ontario shoreline", "Promenade and Beach"), ("Adjacent parcel", "Public Bathing Grounds")],
        "What does Goad’s 1884 Toronto Island plan mark next to the promenade and beach?",
        "Public bathing grounds", ["A botanical garden", "A cattle market", "A railway station"])

    add("st-james-square", "1884",
        "6c07c18ed594cfa24450634ddef22b97d5d4542b0ad955ea1c1e53cc7ebd9990",
        "Two schools in a line",
        "On Toronto’s 1884 St. James Square map, the Model School sits between the Normal School and the Education Department.",
        "Start at Gould Street and read the three labels in the centre of the square in order as you move north.",
        [("Nearest Gould Street", "Education Dept."), ("Middle", "Model School"), ("North", "Normal School")],
        "Which label sits between the Education Department and the Normal School on the 1884 St. James Square map?",
        "Model School", ["Public Library", "Court House", "Post Office"])

    add("king-and-church", "1890",
        "a24c30ca9254c536e0ea193dafec6cde089a904b533a9b4e843fa04a14bc38fb",
        "Two courts on one block",
        "Goad’s 1890 Toronto map shows a Court House facing Adelaide Street and a separate Police Court facing Court Street on the same block.",
        "Find the block between Toronto and Church streets just north of Court Street. Read the two building labels.",
        [("Adelaide Street side", "Court House"), ("Court Street side", "Police Court")],
        "Which court does the 1890 map show on the Court Street side of the Court House block in Toronto?",
        "Police Court", ["Admiralty Court", "Probate Court", "County Court"])

    add("davisville-and-deer-park", "1890",
        "92be48566e2e57ebf0a7e04c21209929f499426f2efcf141463e561b70b45b1c",
        "Tracks across Mount Pleasant",
        "Goad’s 1890 Toronto map traces the Belt Line Railway from station grounds near Yonge Street into a curve across Mount Pleasant Cemetery.",
        "On the district map, follow the paired lines east from the station grounds near Yonge Street, then southeast across the cemetery label.",
        [("Line beside station grounds", "Belt Line Railway"), ("Land crossed", "Mount Pleasant Cemetery")],
        "Which Toronto cemetery does the Belt Line Railway cross on Goad’s 1890 map?",
        "Mount Pleasant", ["St. James", "Necropolis", "Prospect"])
    return rows


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--checkout", type=Path)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    text = json.dumps(mine(args.checkout), ensure_ascii=False, indent=2) + "\n"
    if args.check:
        if OUT.read_text(encoding="utf-8") != text:
            raise SystemExit("Toronto map facts differ from reviewed inputs")
    else:
        OUT.write_text(text, encoding="utf-8")
