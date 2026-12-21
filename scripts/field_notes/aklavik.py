"""Python 3.9+ with time zone data. Run python aklavik.py [history.json].
Uses only the standard library. On systems without an IANA database install tzdata.
Fetches Winter Road Calendar unless given a local copy. Writes aklavik.csv.
Road records © Government of the Northwest Territories, NWT Bureau of Statistics,
31 Aug 2025, https://www.statsnwt.ca/en/node/1073, https://www.gov.nt.ca/en/terms
Endpoint coordinates: Natural Resources Canada place names LAATD and LALNA.
Solar calculation follows https://coolcode.ca/sunledger/horizon/model.mjs
Sun Ledger revision ab96664618bece3c1ecf8769f4b9a3ea5d3159fe, NOAA / Meeus.
All results estimate potential daylight, never access, weather or ice conditions.
"""
import csv
import datetime as dt
import hashlib
import json
import math
from pathlib import Path
import sys
from urllib.request import urlopen
from zoneinfo import ZoneInfo

URL = "https://coolcode.ca/winterroadcalendar/data/history.json"
SHA = "00bae37350638f6722b79fff62dd52abee02dc31b06497a6233eb3adbd28ccef"
ZONE = ZoneInfo("America/Inuvik")
AKLAVIK = (68 + 13/60 + 10/3600, -(135 + 29/3600))
INUVIK = (68 + 21/60 + 39/3600, -(133 + 43/60 + 47/3600))
DAY = dt.timedelta(days=1)
D = math.pi / 180


def sin(degrees):
    return math.sin(degrees * D)


def cos(degrees):
    return math.cos(degrees * D)


def edge(minute, lat, lon):
    """Upper limb relative to a flat horizon. Only values around zero matter."""
    t = (minute/1440 - 10957.5)/36525
    L = (280.46646 + t * (36000.76983 + t * 0.0003032)) % 360
    M = 357.52911 + t * (35999.05029 - t * 0.0001537)
    e = 0.016708634 - t * (0.000042037 + 0.0000001267 * t)
    c = (sin(M)*(1.914602 - t*(0.004817 + 0.000014*t)) +
         sin(2*M)*(0.019993 - 0.000101*t) + sin(3*M)*0.000289)
    omega = 125.04 - 1934.136*t
    longitude = L + c - 0.00569 - 0.00478*sin(omega)
    ob = (23 + (26 + (21.448 - t*(46.815 + t*(0.00059 - t*0.001813)))/60)/60
          + 0.00256*cos(omega))
    decl = math.asin(sin(ob)*sin(longitude))/D
    y = math.tan(ob*D/2)**2
    eq = (4/D)*(y*sin(2*L) - 2*e*sin(M) + 4*e*y*sin(M)*cos(2*L)
                - 0.5*y*y*sin(4*L) - 1.25*e*e*sin(2*M))
    ha = (minute % 1440)/4 + eq/4 + lon - 180
    alt = math.asin(sin(lat)*sin(decl) + cos(lat)*cos(decl)*cos(ha))/D
    refraction = 1735 + 305*min(1, -alt*60/50) if alt < 0 else 1735
    return alt + (refraction+960)/3600


def daylight(date, place):
    """Same one-minute crossing interpolation as Sun Ledger.
    Only for these endpoints and winter windows, with a single afternoon peak,
    with a dark early morning. A late spring sunset may follow local midnight.
    """
    def midnight(day):
        return int(dt.datetime.combine(day, dt.time(), ZONE).timestamp()/60)

    start, end = midnight(date), midnight(date+DAY)

    def f(i):
        return edge(i, *place)

    dark = start + 5*60
    assert f(dark) < 0
    a, b = start+11*60, start+18*60
    while a < b:
        mid = (a+b)//2
        if f(mid) < f(mid+1):
            a = mid+1
        else:
            b = mid
    peak = a
    if f(peak) <= 0:
        return 0.0

    def crossing(lo, hi, rising):
        while hi-lo > 1:
            i = (lo+hi)//2
            if (f(i) > 0) == rising:
                hi = i
            else:
                lo = i
        return lo-start + f(lo)/(f(lo)-f(hi))

    # Include any light carried across the start of the local date.
    tail = crossing(start, dark, False) if f(start) > 0 else 0
    sunset = end-start if f(end) > 0 else crossing(peak, end, False)
    return (tail + sunset - crossing(dark, peak, True))/60


def main():
    if sys.argv[1:]:
        data = Path(sys.argv[1]).read_bytes()
    else:
        data = urlopen(URL, timeout=45).read()
    if hashlib.sha256(data).hexdigest() != SHA:
        raise ValueError("Expected Winter Road Calendar snapshot 4ff661573ae67a4f843682d4aa864ab9e7aeb32a")
    records = json.loads(data)["routes"]["aklavik-ice-road"]["seasons"]
    assert sorted(map(int, records)) == list(range(1993, 2025))
    rows, h, total, other = [], {}, {}, {}
    for year, (first, last, days, status) in sorted(records.items()):
        a, b = map(dt.date.fromisoformat, (first, last))
        assert (b-a).days == days and status == "recorded"
        dates = [a+i*DAY for i in range(days)]
        h[year] = hours = [daylight(d, AKLAVIK) for d in dates]
        total[year] = sum(hours)
        other[year] = sum(daylight(d, INUVIK) for d in dates)
        shifted = total[year] - hours[0] + daylight(b, AKLAVIK)
        rows.append([year, first, last, days, f"{total[year]:.2f}", hours.count(0),
                     f"{other[year]:.2f}", f"{shifted:.2f}",
                     "© Government of the Northwest Territories • NWT Bureau of Statistics 2025"])
    same = [row[0] for row in rows if row[3] == 140]
    assert same == ["2004", "2010", "2011", "2019"]
    assert [round(total[y]) for y in same] == [1053, 1339, 1058, 1130]
    assert round(total["2010"] - total["2004"]) == 286
    assert round(other["2010"] - other["2004"]) == 287
    assert round(sum(h["2004"][:16])*60) == 12
    assert round(sum(h["2010"][-16:])) == 293
    print("Endpoint convention check (opening excluded, closing included), hour gap:",
          round(float(rows[17][7]) - float(rows[11][7]), 2))
    with open("aklavik.csv", "w", newline="", encoding="utf-8") as out:
        writer = csv.writer(out)
        writer.writerow(["season_start_year", "opened", "closed", "reported_days",
                         "aklavik_daylight_hours", "aklavik_days_without_sunrise",
                         "inuvik_daylight_hours", "aklavik_hours_if_counting_close_instead_of_open",
                         "dates_credit"])
        writer.writerows(rows)


if __name__ == "__main__":
    main()
