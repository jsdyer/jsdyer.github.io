#!/usr/bin/env python3
"""Rebuild plate-dates.csv with Python 3.10+ and internet access, no packages.

  python3 check-plate-dates.py
  python3 check-plate-dates.py --paper   # also compare with the NRC PDF via pdftotext

Table 1 and Table A2 inputs adapted from © 2024 T. J. Davidge, Old Dogs,
New Tricks: Re-examining Photographic Spectra of Plaskett’s Star, AJ 169, 46
(2025), https://doi.org/10.3847/1538-3881/ad9389 (CC BY 4.0,
https://creativecommons.org/licenses/by/4.0/). Adaptations: select three
columns, normalize dates, sort, compare day boundaries, add timing windows.
Public-domain IANA tzdata 2026f, America/Vancouver, via CoolCode Clock Changes.
Times are calendar projections of HJD with a sensitivity test, not exposure
times. The window allows for light travel and rounding, not logbook errors.
"""
import argparse
from collections import Counter
import csv
from datetime import datetime, timedelta, timezone
from hashlib import sha256
import io
import json
from pathlib import Path
import re
import subprocess
from urllib.request import urlopen

PAPER = "https://nrc-publications.canada.ca/eng/view/ft/?id=a38f0dcb-b0fd-45cd-a3f8-34470ec1a8f2"
BASE = "https://raw.githubusercontent.com/jsdyer/"
PLATES = BASE + "plaskettplates/27836f5afa0756cdbf5b809be4816cccaed7cbf7/web/plates.csv"
CLOCKS = BASE + "clockchanges/3f417fd32d35bf49177c859930b86ac44993ad1f/web/zones.json"
# Plate, printed date and HJD minus 2,400,000 from Table 1.
TABLE = """
6858 1921-12-01 23025.967
6906 1921-12-16 23040.949
6953 1921-12-29 23053.838
6960 1922-01-01 23056.874
7006 1922-01-12 23067.849
7095 1922-01-29 23084.802
7138 1922-02-18 23104.753
7142 1922-02-19 23105.660
7161 1922-02-20 23106.693
7168 1922-02-20 23106.802
7193 1922-02-23 23109.733
7209 1922-02-24 23110.632
7213 1922-02-24 23110.736
7217 1922-02-25 23111.675
7232 1922-02-26 23112.619
7234 1922-02-26 23112.785
7243 1922-02-27 23113.647
7264 1922-02-28 23114.769
7280 1922-03-07 23121.680
7282 1922-03-10 23124.689
7284 1922-03-12 23126.667
7289 1922-03-16 23130.640
7294 1922-03-16 23130.780
7301 1922-03-18 23132.635
7302 1922-03-18 23132.808
7304 1922-03-19 23133.633
7330 1922-03-22 23136.697
7335 1922-03-23 23137.667
7385 1922-03-31 23145.661
7392 1922-04-03 23148.670
7403 1922-04-04 23149.664
7412 1922-04-05 23150.658
8334 1922-11-11 23370.027
21768 1933-11-05 27382.047
21794 1933-12-03 27409.917
23677 1935-02-03 27836.799
26180 1936-10-08 28449.999
26211 1936-10-15 28457.019
26236 1936-10-17 28459.062
26282 1936-10-25 28467.033
26304 1936-11-01 28474.032
26329 1936-11-07 28480.082
26367 1936-11-21 28494.051
26376 1936-11-24 28497.026
26399 1936-11-26 28499.004
26400 1936-11-26 28499.067
26506 1937-01-02 28535.838
26517 1937-01-06 28539.837
26525 1937-01-07 28540.759
26529 1937-01-08 28541.765
26541 1937-01-11 28544.881
26568 1937-01-19 28552.854
26594 1937-01-31 28564.802
26626 1937-02-14 28578.796
26640 1937-02-25 28589.790
26646 1937-02-28 28592.650
26649 1937-03-03 28595.736
26654 1937-03-06 28598.674
26665 1937-03-15 28607.657
26666 1937-03-15 28607.690
26681 1937-03-16 28608.656
26694 1937-03-18 28610.730
26712 1937-03-29 28621.657
26718 1937-04-06 28629.687
26726 1937-04-07 28630.661
27391 1937-10-22 28829.056
27678 1938-03-07 28964.737
28624 1938-10-06 29178.027
28992 1938-12-25 29257.906
29083 1939-02-23 29317.714
29090 1939-02-24 29318.835
A22101 1939-02-28 29322.704
A22112 1939-03-04 29326.639
A22113 1939-03-04 29326.681
A22114 1939-03-04 29326.737
A22124 1939-03-09 29331.684
A22125 1939-03-09 29331.738
29122 1940-03-23 29711.992
29174 1940-04-10 29729.673
29772 1940-11-18 29952.000
31966 1942-11-25 30688.948
44460 1953-01-06 34383.740
47265+6 1954-11-07 35054.004
"""


def fetch(url, digest=None):
    with urlopen(url, timeout=60) as response:
        data = response.read()
    if digest and sha256(data).hexdigest() != digest:
        raise ValueError("Unexpected source bytes: " + url)
    return data


def check_paper(reference):
    # pdftotext -layout preserves both columns and the composite ID 47265+6.
    result = subprocess.run(["pdftotext", "-layout", "-", "-"], input=fetch(PAPER),
                            check=True, stdout=subprocess.PIPE)
    table = result.stdout.decode().split("Plate Information: 1.8 m")[1].split("Plate Information: 1.2 m")[0]
    matches = re.findall(r"\b([A-Z]?[\d+]+)\s+(19\d\d)\s+(\d\d)\s+(\d\d)\s+(\d+\.\d+)\s+0\.\d+", table)
    records = [(plate, f"{y}-{m}-{d}", hjd) for plate, y, m, d, hjd in matches]
    if sorted(records) != sorted(reference):
        raise ValueError("Check Table 1 and PDF extraction manually.")
    print("Verified all 83 rows against the NRC copy of Table 1.")


def project(hjd):
    # JD 2,400,000.0 is noon on 16 November 1858. Unlike MJD, no extra half-day.
    # Use integer milliseconds. Decimal precision is 0.001 d = 86.4 s.
    days, fraction = hjd.split(".")
    return datetime(1858, 11, 16, 12, tzinfo=timezone.utc) + timedelta(
        days=int(days), milliseconds=int(fraction) * 86400)


def compare(label, lower, upper):
    return "boundary" if lower != upper else ("match" if label == lower else "different")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--paper", action="store_true", help="re-extract and compare Table 1")
    args = parser.parse_args()
    records = [tuple(line.split()) for line in TABLE.strip().splitlines()]
    if args.paper:
        check_paper(records)
    tool = fetch(PLATES, "e72e2fab3404ecb6a21aea450be96538ffb91decae8f8707fdf9c83d8e186468")
    plates = list(csv.DictReader(io.StringIO(tool.decode())))
    selected = {r["plate"]: (r["date"], r["hjd_minus_2400000"]) for r in plates}
    pair = [r for r in plates if r["plate"] in ("7213", "26649")]
    if [(r["hjd_minus_2400000"], r["published_phase"]) for r in pair] != [
            ("23110.736", "0.249"), ("28595.736", "0.251")]:
        raise ValueError("Check the two published phases and matching fractions.")
    print("Pair interval in days:", (project("28595.736") - project("23110.736")).days)
    db = json.loads(fetch(CLOCKS, "2d59c97458e1caeaf70b50532b279e88438a9da5c074fa6dcf0d6efed7ee5883"))
    tz = "America/Vancouver"
    rules = db["zones"][db["aliases"].get(tz, tz)]
    if len(records) != 83 or len({r[0] for r in records}) != 83 or len(selected) != 19:
        raise ValueError("Unexpected number of rows or duplicate IDs")
    if not selected.items() <= {p: (d, h) for p, d, h in records}.items():
        raise ValueError("The 19 tool rows must all be in Table 1")

    result, counts = [], Counter()
    for plate, label, hjd in records:
        mid = project(hjd)
        margin = timedelta(minutes=15)
        trial = (mid - margin, mid + margin)
        # No offset transition lies inside any tested window.
        intervals = [max(i for i, row in enumerate(rules) if row[0] <= t.timestamp()) for t in trial]
        if intervals[0] != intervals[1]:
            raise ValueError("A clock change fell inside the time window.")
        _, offset, zone = rules[intervals[0]]
        period = "1921-22" if int(label[:4]) < 1925 else "1933-54"
        row = dict(plate=plate, in_plaskett_plates="yes" if plate in selected else "no",
                   printed_date=label, hjd_minus_2400000=hjd,
                   greenwich_proxy=mid.isoformat(sep=" ", timespec="milliseconds")[:-6],
                   vancouver_offset_hours=offset // 3600, zone=zone, margin_minutes=15)
        for key, hours in (("greenwich_midnight", 0), ("greenwich_noon", -12),
                           ("vancouver_midnight", offset / 3600)):
            dates = [(t + timedelta(hours=hours)).date().isoformat() for t in trial]
            match = compare(label, *dates)
            row[key + "_earliest_date"], row[key + "_latest_date"] = dates
            row[key + "_test"] = match
            counts[period, key, match] += 1
        result.append(row)
    for period in ("1921-22", "1933-54"):
        for key in ("greenwich_midnight", "greenwich_noon", "vancouver_midnight"):
            print(period, key, {m: counts[period, key, m] for m in ("match", "different", "boundary")})
    if counts["1921-22", "greenwich_noon", "match"] != 33 or counts["1933-54", "greenwich_midnight", "match"] != 50:
        raise ValueError("The two-period date pattern has changed.")
    target = Path("plate-dates.csv")
    stream = io.StringIO()
    writer = csv.DictWriter(stream, fieldnames=list(result[0]), lineterminator="\n")
    writer.writeheader()
    writer.writerows(result)
    data = stream.getvalue().encode("utf-8")
    if target.exists() and target.read_bytes() != data:
        raise ValueError("Existing CSV differs. Run in an empty directory to compare.")
    target.write_bytes(data)
    print("Verified all 19 tool rows and reproduced", target, sha256(data).hexdigest())


if __name__ == "__main__":
    main()
