"""Extract dated local broadband evidence from CoolCode's Canadian Broadband Atlas.

Run with an output JSON path and --cache DIRECTORY. Retain the cache for
rebuilds once the Atlas advances. Sources are licensed under the Open
Government Licence – Canada. See the accompanying methodology.
"""
import argparse
from collections import Counter, defaultdict
from hashlib import sha256
import json
from math import asin, cos, floor, radians, sin, sqrt
from pathlib import Path
import re
import unicodedata
from urllib.request import urlopen

ORIGIN = "https://coolcode.ca/broadbandatlas/data/"
SOURCE = "https://open.canada.ca/data/en/dataset/00a331db-121b-445d-b119-35dbbe3eedd9"
DATE = "2026-12-03"
BANDS = ["0%", ">0–25%", ">25–50%", ">50–75%", ">75–100%"]
HASHES = {'AB': '43837cf107db578da93e179b70a6ea388b58ac09cb0f4cf8a8fd28ba3ff3b53d',
 'BC': 'c20e859ae9d321d11aa632901d252a7d3852645df119a8d8a43327547ffd8b06',
 'MB': '4f6f450df97c8c9844086c46c1d76e43663dc86cee9d4a5c64d50f40257aea01',
 'NB': '2999e22a3b2587e917482a3130c56487d6deaa261a1544123a3d73e077e7348c',
 'NL': 'a1b1477c94316ec329ecd7caaf29db2a863251a63abaa7d335f72606cecb9df0',
 'NS': '9b4f385d0b26032bcd02f4358134a5e2f9595449229268b91bada64ebf069300',
 'NT': 'e28519ac325480da2f1fe979d7b5d96eea16f2c4f0c7b8dfd84f6ab4b3fce31a',
 'NU': '5c6736fcea3fdcfc745db93852ca39861952ef871941906f52db75ce39952432',
 'ON': 'e918c4be5adb5de8d96ccbbc3d8658784c2b88a97cd381765e28df7a266e82a7',
 'PE': '805894cd6acd87025edcc8c5999d394e641aaf44db81b2087375f0838804a88a',
 'QC': 'ee4533b75b79370ea66bed451357b8e7ad228a77f1355efd47b11e80a0593dda',
 'SK': '34dcbe3227cdc1640364accfc73fbdcc31f8d95eff769a967f8736ff3454651d',
 'YT': 'd570196018e33abd1f114de7111b9446ad8d108c86e9f7c9da58ee735f1716e8',
 'index': 'f19e9aca513457889e78acba57094e66e3a7375f1af9bb106002f0eacd6e23f6',
 'places': '7f3c3736540abac0d948481d935d3f30b0a5432eb569a993337eb9d36ec54dac'}


def load(cache, key):
    path = cache / (key + ".json")
    if not path.exists():
        with urlopen(ORIGIN + path.name, timeout=60) as response:
            raw = response.read(4_000_001)
        if len(raw) > 4_000_000 or sha256(raw).hexdigest() != HASHES[key]:
            raise ValueError("Atlas edition changed. Review the new " + key + " extract.")
        path.write_bytes(raw)
    raw = path.read_bytes()
    if sha256(raw).hexdigest() != HASHES[key]:
        raise ValueError("Unexpected cached file " + path.name)
    return json.loads(raw)


def distance(lat, lon, row):
    a = (sin(radians(row[1] - lat) / 2) ** 2
         + cos(radians(lat)) * cos(radians(row[1])) * sin(radians(row[2] - lon) / 2) ** 2)
    return 12742 * asin(min(1, sqrt(a)))


def folded(name):
    plain = unicodedata.normalize("NFKD", name).encode("ascii", "ignore").decode().lower()
    return re.sub("[^a-z0-9]", "", plain)


def build(cache):
    cache.mkdir(exist_ok=True, parents=True)
    index = load(cache, "index")
    if index["coverageDate"] != DATE or index["gridDate"] != "2023-11-08":
        raise ValueError("Unexpected dates")
    points = load(cache, "places")
    keys = Counter((folded(name), region) for name, region, *_ in points)
    output = []
    excluded = Counter()
    for region, _, expected in index["regions"]:
        cells = load(cache, region)
        if len(cells) != expected:
            raise ValueError("Regional row count mismatch")
        # A latitude strip accelerates the lookup. A degree of latitude is
        # over 110 km, so the adjacent strips cover every centre within 5 km.
        strips = defaultdict(list)
        for i, cell in enumerate(cells):
            strips[floor(cell[1] * 10)].append((i, cell))
        for name, code, lat, lon in points:
            if code != region:
                continue
            if keys[folded(name), region] != 1 or not folded(name):
                excluded["ambiguous"] += 1
                continue
            if "?" in name or "\ufffd" in name:
                excluded["unclear spelling"] += 1
                continue
            k = floor(lat * 10)
            # Source order breaks exact ties, as in Broadband Atlas.
            nearby = ((distance(lat, lon, c), i, c) for j in (k-1, k, k+1) for i, c in strips[j])
            km, _, cell = min(nearby, default=(float("inf"), None, None))
            if km > 5:
                excluded["over 5 km"] += 1
                continue
            if cell[3] is None:
                excluded["unmeasured nearest cell"] += 1
                continue
            if not isinstance(cell[3], int) or not 0 <= cell[3] < len(BANDS):
                raise ValueError("Unexpected coverage band")
            output.append([f"{name.strip()}, {region}", lat, lon, round(km, 1), cell[3]])
    if len(output) + sum(excluded.values()) != len(points):
        raise ValueError("An input region is absent")
    output.sort(key=lambda v: folded(v[0]))
    print(len(points), "points,", len(output), "included,", dict(excluded))
    return dict(date=DATE, source=SOURCE, bands=BANDS,
                scope="Reported share of households with 50/10 Mbps coverage in the nearest regional "
                      "grid cell, by centre within 5 km of the community point. An address can differ.",
                places=output)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("output", type=Path)
    ap.add_argument("--cache", type=Path, required=True)
    args = ap.parse_args()
    result = build(args.cache)
    args.output.write_text(json.dumps(result, ensure_ascii=False, separators=(",", ":")) + "\n", encoding="utf-8")
