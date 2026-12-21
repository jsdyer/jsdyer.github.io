"""Check CBC children's program starts in Halifax and Vancouver, Sep–Oct 2026.
Run python3 two-clocks.py in an empty directory (Python 3.10+, standard library).
Uses pinned Aircheck Diary station logs and Clock Changes data. To compare
with the CRTC ZIPs too, run python3 two-clocks.py --crtc (about 175 MB extra).
Contains information licensed under the Open Government Licence – Canada.
"""
from collections import Counter
from datetime import date, datetime, timezone
from urllib.request import urlopen
from zipfile import ZipFile
import csv
import io
import json
import lzma
import sys

RAW = "https://raw.githubusercontent.com/jsdyer/"
AIR = RAW + "aircheckdiary/7e213181b65d5f529f726712ac48eef9a764a24b/snapshots/"
CLOCK = RAW + "clockchanges/3f417fd32d35bf49177c859930b86ac44993ad1f/web/zones.json"
CITIES = {"CBHT": "America/Halifax", "CBUT": "America/Vancouver"}
MINI, UNICORN = "Mini-Jon and Mini-Maple", "Unicorn Academy"

def fetch(url):
    with urlopen(url, timeout=120) as response:
        return response.read()

zones = json.loads(fetch(CLOCK))
assert zones["version"] == "2026f"
# Both stations' selected starts fall in September and October civil mornings.
# Verify the offset is constant for this whole UTC interval in each city.
offsets = {}
for station, name in CITIES.items():
    rules = zones["zones"][zones["aliases"].get(name, name)]
    start = datetime(2026, 9, 1, tzinfo=timezone.utc).timestamp()
    end = datetime(2026, 11, 1, tzinfo=timezone.utc).timestamp()
    assert not any(start < row[0] < end for row in rules)
    offsets[station] = max(row for row in rules if row[0] <= start)[1]
assert offsets == {"CBHT": -10800, "CBUT": -25200}

def seconds(field):
    return int(field[:2]) * 3600 + int(field[2:4]) * 60 + int(field[4:])

def clock(s):
    assert 0 <= s < 86400
    return f"{s // 3600:02d}:{s // 60 % 60:02d}:{s % 60:02d}"

starts = {s: {} for s in CITIES}
special = {s: [] for s in CITIES}
extras = Counter()
special_day = date(2026, 9, 30)
for month in ["2026-09", "2026-10"]:
    base = AIR + month + "/"
    manifest = json.loads(fetch(base + "archive.json"))
    original = ZipFile(io.BytesIO(fetch(manifest["url"]))) if "--crtc" in sys.argv else None
    for station in CITIES:
        filename = manifest["files"][station]
        data = lzma.decompress(fetch(base + station + ".xz"))
        if original:
            assert original.read(filename) == data, filename
            print("Verified original file", filename)
        dates = set()
        occurrences = Counter()
        for i, raw in enumerate(data.decode("utf-8-sig").split("\n"), start=1):
            row = raw.rstrip("\r")
            if not row.strip():
                continue
            assert len(row) == 192 and row[6:12].strip() == station
            if row[1:4] not in {"PGR", "PFS", "PGI"}:
                continue
            day = datetime.strptime(row[12:18], "%y%m%d").date()
            assert day.isoformat().startswith(month)
            dates.add(day)
            t = seconds(row[18:24])
            title, episode = row[36:86].strip(), row[86:136].strip()
            if day == special_day and (
                25200 <= t < 25920 or episode.startswith("0414, Song - Anishaabemowin Greeting")
            ):
                special[station].append((i, t, seconds(row[30:36]), title, episode))
            if title not in (MINI, UNICORN):
                continue
            assert 21600 <= t < 43200 and episode  # No midnight rollover.
            if title == MINI and day.weekday() >= 5:
                extras[station, day.weekday()] += 1
                continue
            # For repeats, pair first with first and second with second.
            occurrences[day, title, episode] += 1
            key = (day, title, episode, occurrences[day, title, episode])
            starts[station][key] = (t, i)
        assert len(dates) == (30 if month.endswith("09") else 31)
    if original:
        original.close()

east, west = starts.values()
assert east.keys() == west.keys() and extras == {("CBHT", 5): 18}
weekday = Counter(d for d, show, ep, nth in east if show == MINI)
assert len(weekday) == 44 and set(weekday.values()) == {3}
saturdays = {d for d, show, ep, nth in east if show == UNICORN}
assert len(saturdays) == 8 and all(d.weekday() == 5 for d in saturdays)
rows, gaps = [], Counter()
for key in sorted(east, key=lambda k: (k[0], east[k][0])):
    d, show, ep, nth = key
    h, hi = east[key]
    v, vi = west[key]
    hu, vu = h - offsets["CBHT"], v - offsets["CBUT"]
    gaps[show, v-h, vu-hu] += 1
    if show == MINI and v != h:
        assert d == special_day
    rows.append([d, show, ep, nth, hi, vi, clock(h), clock(v), clock(hu), clock(vu), v-h, vu-hu])
assert gaps == {(MINI, 0, 14400): 130, (MINI, 81, 14481): 2, (UNICORN, -14400, 0): 21}
assert sum(1 for d, show, ep, nth in east if show == MINI and east[d, show, ep, nth][0] == 25200) == 44
print("Matched starts", gaps, "Other Mini-Jon starts", extras)
with open("cbc-starts.csv", "w", newline="", encoding="utf-8") as f:
    writer = csv.writer(f)
    writer.writerow(["date","show","filed_episode","occurrence","CBHT_line","CBUT_line","Halifax_local",
                     "Vancouver_local","Halifax_UTC","Vancouver_UTC","west_minus_east_clock_seconds",
                     "west_minus_east_UTC_seconds"])
    writer.writerows(rows)

h, v = special.values()
assert h[1][1:3] == (25410, 23) and v[1][1:3] == (25410, 104)
assert h[1][4].endswith("Word of the Day - hello")
assert v[1][4] == h[-1][4] and h[-1][1] == 29144
assert [r[1] for r in h[:5]] == [25200,25410,25433,25643,25745]
assert [r[1] for r in v[:5]] == [25200,25410,25514,25724,25826]
with open("september-30.csv", "w", newline="", encoding="utf-8") as f:
    writer = csv.writer(f)
    writer.writerow(["date","station","line","local_start","duration_seconds","title","filed_episode"])
    for station, block in special.items():
        for i, t, duration, title, ep in block:
            writer.writerow([special_day, station, i, clock(t), duration, title, ep])
