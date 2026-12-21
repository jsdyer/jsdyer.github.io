"""Rebuild two Montréal CSVs in the current directory with Python 3.10+.
Run python3 beaubien.py, optionally with --live to compare the upstream CSV
and the cinema and park map links. No additional packages. Internet required.

By Jeffrey Dyer. Park records adapted from Ville de Montréal, Répertoire
historique des toponymes (CC BY 4.0, https://creativecommons.org/licenses/by/4.0/).
The new fields count repeated titles, add CoolCode links and calculate approximate
map distances. Map point sources appear in each row of the distances table.
Records checked December 21, 2026. Site layouts and published data can change.
"""
import csv
import hashlib
import html
import io
import itertools
import json
import math
import re
import sys
from collections import Counter
from urllib.request import Request, urlopen

BASE = "https://raw.githubusercontent.com/jsdyer/"
DIRECTORY = (BASE + "streetnamesakes/9e3049cea80a0500f7211c246a37396531b762c6/web/data/records.json",
             "7f0eb456f2693645f27d794afacc309d05f137e5aa16cf328cb0bc02167dc1df")
CINEMAS = (BASE + "cinematrail/e0cacfaaa953dbb907d890c4637d9b2c0d3327b4/web/venues.json",
           "ac6a5d160c42824c3ee5243b3ba5395888f2c2cf4c22ff6d49f8e130a25d6b11")
CITY = ("https://donnees.montreal.ca/dataset/2985215a-a049-4229-81bc-c22f99edb9f7/"
        "resource/ea5edde7-cdf6-4bc7-9f37-dd848ba359cb/download/toponymes.csv")
CINEMA = "https://cinemacinema.ca/fr/nous-joindre"
PARKS = "https://montreal.ca/lieux/"
# The cinema's maps link uses !3d and !4d for the pin. Coordinates after @
# specify the map centre and must not be used for this calculation.
PINS = [
    ("Cinéma Beaubien", "2396, rue Beaubien Est", CINEMA, 45.5481127, -73.5921254),
    ("Parc Molson", "2473, rue Beaubien Est", PARKS + "parc-molson", 45.548979809369, -73.591608270918),
    ("Parc Beaubien (Rosemont–La Petite-Patrie)", "6633, 6e Avenue",
     PARKS + "parc-beaubien", 45.553426794776, -73.591607809067),
    ("Parc Beaubien (Outremont)", "461, chemin de la Côte-Sainte-Catherine",
     PARKS + "parc-beaubien-outremont", 45.516198456334, -73.609443192694),
]


def fetch(url, checksum=None):
    with urlopen(Request(url, headers={"User-Agent": "CoolCode research check"}), timeout=60) as f:
        data = f.read()
    if checksum and hashlib.sha256(data).hexdigest() != checksum:
        raise ValueError("Check revision of " + url)
    return data.decode("utf-8-sig")


def verify_live(parks):
    live = csv.DictReader(io.StringIO(fetch(CITY)))
    actual = Counter((p["title"], p["designation_date"], tuple(sorted(filter(None, p["borough_names"].split(";")))))
                     for p in live if p["title"].startswith("parc "))
    expected = Counter((p["title"], p["date"], tuple(sorted(p["boroughs"]))) for p in parks)
    if actual != expected:
        raise ValueError("Check current city edition against the 7 December 2026 snapshot")
    for name, address, link, lat, lon in PINS:
        page = html.unescape(fetch(link)).replace("\xa0", " ")
        pattern = (r"maps/place/Cin%C3%A9ma\+Beaubien/[^\x22]*?!3d([\d.]+)!4d(-[\d.]+)" if link == CINEMA
                   else r'"latitude":([\d.]+),"longitude":(-[\d.]+)')
        pin = re.search(pattern, page)
        if not pin or tuple(map(float, pin.groups())) != (lat, lon) or address not in page:
            raise ValueError("Recheck the source for " + name)
    print("Confirmed city rows, addresses and pins")


def metres(p, q):
    lat, lon = map(math.radians, p[-2:])
    lat2, lon2 = map(math.radians, q[-2:])
    chord = (math.sin((lat-lat2)/2)**2 + math.cos(lat)*math.cos(lat2)*math.sin((lon-lon2)/2)**2)
    return round(2 * 6371008.8 * math.asin(math.sqrt(chord)))


def main():
    rows = json.loads(fetch(*DIRECTORY))
    parks = [r for r in rows if r["title"].startswith("parc ")]
    names = Counter(p["title"] for p in parks)
    assert len(rows) == 6211 and len(parks) == 893 and len(names) == 875
    assert Counter(names.values()) == {1: 859, 2: 14, 3: 2}
    assert {t for t in names if names[t] == 3} == {"parc Félix-Leclerc", "parc Ménard"}
    assert sum("Beaubien" in r["title"] for r in rows) == 7
    by_id = {r["id"]: r for r in rows}
    assert "Saint-Dominique" in by_id["330-80aea3a8a628b4d3"]["history"]
    assert "1879" in by_id["330-80aea3a8a628b4d3"]["history"]
    assert by_id["10284"]["date"] == "18 mars 1914"
    assert "Molson's Park" in by_id["10284"]["history"]
    cinema, = [r for r in json.loads(fetch(*CINEMAS))["venues"] if r["id"] == "beaubien"]
    assert cinema["site"] == PINS[0][1] and [r[0] for r in cinema["history"]] == [1937, 1941, 2000, 2001]
    if "--live" in sys.argv:
        verify_live(parks)
    with open("park-names.csv", "w", encoding="utf-8", newline="") as file:
        writer = csv.writer(file, lineterminator="\n")
        writer.writerow(["title", "rows_with_title", "boroughs", "designation_as_recorded", "record"])
        for p in sorted(parks, key=lambda p: (p["title"], p["id"])):
            t = p["title"]
            writer.writerow([t, names[t], " | ".join(p["boroughs"]), p["date"],
                             "https://coolcode.ca/streetnamesakes/?id=" + p["id"]])
    with open("park-distances.csv", "w", encoding="utf-8", newline="") as file:
        writer = csv.writer(file, lineterminator="\n")
        header = ["name", "address", "source", "latitude", "longitude"]
        writer.writerow([side + x for side in ["a_", "b_"] for x in header] + ["direct_metres"])
        distances = []
        for p, q in itertools.combinations(PINS, 2):
            distance = metres(p, q)
            writer.writerow([*p, *q, distance])
            distances.append(distance)
        assert distances == [104, 592, 3796, 494, 3901, 4366]
    print("893 records, 875 titles, 16 repeated. Distances in metres", distances)


if __name__ == "__main__":
    main()
