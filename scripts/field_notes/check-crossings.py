"""By Jeffrey Dyer. Run beside crossing-points.csv (Python 3.10+, no packages).
python3 check-crossings.py                 # offline tests of the published extract
python3 check-crossings.py --live          # also rebuild against two editions and Transport Canada
Online sources may change. Investigate differences rather than overwriting the dated extract.
Contains information licensed under the Open Government Licence – Canada.
Sources: Transport Canada Grade Crossings Inventory, 2023, and RODS_EN (TSB records).
"""
import csv
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
import io
import json
from math import radians, sin, cos, asin, sqrt
from pathlib import Path
import sys
from urllib.parse import urlencode
from urllib.request import urlopen

ROOT = Path(__file__).resolve().parent
RAW = "https://raw.githubusercontent.com/jsdyer/"
RAIL = RAW + "railcrossings/4efe96acfb3f3b013344ade6dc66e0094f800e5b/web/data/"
ATLAS = RAW + "occurrenceatlas/2a9335941272b6ceca2ddb9a38a4615323c2b01e/web/data/rail.json"
FIELDS = ("occ_no,province,near_location,subd_mileage,crossing_type,tcno,latitude,longitude")
COLUMNS = ("province", "occurrence", "crossing", "road", "mile", "spur_mile",
           "report_lat", "report_lon", "inventory_lat", "inventory_lon")


def get(url):
    with urlopen(url, timeout=90) as response:
        return response.read()


def rebuild():
    atlas = json.loads(get(ATLAS))
    records = {r["id"]:r for r in atlas["records"] if r["type"]=="CROSSING"}
    assert len(records) == 411
    data = json.loads(get(RAIL + "index.json"))
    by_region = {g["name"].upper():g["code"] for g in data["groups"]}
    by_region["QUÉBEC"] = "QC"
    original = get(data["download"])
    assert sha256(original).hexdigest() == data["source_sha256"]
    inventory = {r["TC Number"]: r for r in csv.DictReader(io.StringIO(original.decode("utf-8-sig")))}
    assert len(inventory) == 24852
    params = dict(where="occ_year BETWEEN 2024 AND 2026 AND acc_inc_type='CROSSING'",
                  outFields=FIELDS, outSR=4326, f="json", returnGeometry="true",
                  orderByFields="OBJECTID")
    raw = json.loads(get(atlas["source"] + "/query?" + urlencode(params)))
    assert not raw.get("exceededTransferLimit"), "Service truncated response. Add pagination."
    output = []
    stage = [set() for _ in range(5)]
    for feature in raw["features"]:
        r = feature["attributes"]
        key = r["occ_no"]
        if key not in records:
            continue
        assert r["near_location"] == records[key]["place"] and r["province"] == records[key]["province"]
        stage[0].add(key)
        k = r["tcno"]
        if k not in inventory:
            continue
        stage[1].add(key)
        t = inventory[k]
        if t["Access"]!="Public" or r["crossing_type"] not in ("PUBLIC AUTOMATED", "PUBLIC PASSIVE"):
            continue
        stage[2].add(key)
        if float(t["Mile"]) != r["subd_mileage"]:
            continue
        stage[3].add(key)
        if t["Province"] != by_region[r["province"]]:
            continue
        stage[4].add(key)
        assert (r["latitude"],r["longitude"]) == (feature["geometry"]["y"],feature["geometry"]["x"])
        values = [t["Province"],key,k,t["Location"],t["Mile"],t["Spur Mile Point"],
                  r["latitude"],r["longitude"],t["Latitude"],t["Longitude"]]
        output.append(dict(zip(COLUMNS,map(str,values))))
    print("Occurrence counts by selection step", list(map(len,stage)))
    assert list(map(len,stage)) == [411,333,302,290,289]

    def check_region(province):
        slug = RAIL + province.lower()
        roads = json.loads(get(slug + ".json"))
        names = {dict(row["d"])["Crossing number"]:row for row in roads}
        points = json.loads(get(slug + "-points.json"))
        for row in output:
            if row["province"] == province:
                k = row["crossing"]
                assert names[k]["t"].casefold() == row["road"].casefold()
                assert dict(names[k]["d"])["Access"] == "Public"
                assert points[k] == [float(row["inventory_lat"]),float(row["inventory_lon"])]
    with ThreadPoolExecutor(4) as pool:
        list(pool.map(check_region,sorted({r["province"] for r in output})))
    return sorted(output,key=lambda r:tuple(r.values()))


def separation(a,b):
    lat1,lon1 = map(radians,a)
    lat2,lon2 = map(radians,b)
    h = sin((lat1-lat2)/2)**2 + cos(lat1)*cos(lat2)*sin((lon1-lon2)/2)**2
    return 2*6371.0088*asin(sqrt(h))


def report(rows):
    places, pins, ids = {}, defaultdict(set), defaultdict(set)
    for r in rows:
        k = r["crossing"]
        xy = float(r["report_lat"]),float(r["report_lon"])
        point = float(r["inventory_lat"]),float(r["inventory_lon"])
        assert places.setdefault(k,point) == point
        pins[xy].add(k)
        ids[k].add(xy)
    merges = [sorted(numbers) for numbers in pins.values() if len(numbers)>1]
    splits = [k for k in ids if len(ids[k])>1]
    assert all(len(pair)==2 for pair in merges)
    assert all(len(ids[k])==2 for k in splits)
    assert len(set(places.values())) == len(ids)
    n = (len(rows),len({r["occurrence"] for r in rows}),len(ids),len(pins),len(merges),len(splits))
    print("Rows, reports, IDs, pins, shared pins, split IDs",n)
    for a,b in merges:
        print(a,b,"inventory separation (km)",round(separation(places[a],places[b]),1))
    for k in splits:
        print(k,"report pin separation (km)",round(separation(*ids[k]),1))
    return n


if __name__ == "__main__":
    with (ROOT / "crossing-points.csv").open(encoding="utf-8",newline="") as f:
        rows = list(csv.DictReader(f))
    assert report(rows) == (293,289,278,278,4,4)
    assert report([r for r in rows if r["province"]=="ON"]) == (78,76,76,76,2,2)
    if "--live" in sys.argv:
        assert rebuild() == rows, "Source values changed"
        print("Both pinned tool releases and original sources verified.")
