"""Run python3 check-sackville.py in the folder with the three CSVs.
Add --live to check against the source services (they may revise records).
No extra packages. Source check dated 20 December 2026 in Atlantic Canada.

Data source: Environment and Climate Change Canada, Water Survey of Canada
(HYDAT), Nova Scotia Department of Environment. Daily means and annual extremes.
https://eccc-msc.github.io/open-data/en/licence/
Counts: Fisheries and Oceans Canada, Atlantic Salmon Index Rivers, site 15,
cumulative to Oct 31, 2011-2026. https://inter-j02.dfo-mpo.gc.ca/asir/
Unofficial extracts. Empty measurement cells indicate unavailable values.
Neither series measures monitoring effort. See the operator's notes at
https://www.sackvillerivers.ns.ca/fish-population-monitoring
"""
import csv
from datetime import date, timedelta
from decimal import Decimal
import json
from pathlib import Path
import re
import sys
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parent
GAUGE = "01EJ001"
GEO = "https://api.weather.gc.ca/collections/hydrometric-"
DFO = "https://inter-j02.dfo-mpo.gc.ca/asir/report/graph?site=15&countPeriod=1031&speciesType="


def require(test, message):
    if not test:
        raise ValueError(message)


def get(url):
    request = Request(url, headers={"User-Agent": "CoolCode Sackville data check"})
    with urlopen(request, timeout=60) as response:
        return response.read().decode("utf-8")


def rows(name):
    with (ROOT / name).open(encoding="utf-8", newline="") as stream:
        return list(csv.reader(stream))[1:]


def number(value):
    return "" if value is None else f"{value:.3f}"


def source_rows(fetch=get):
    daily, levels, counts = [], [], {}
    for year in (2023, 2024):
        suffix = f"/items?f=json&limit=3000&STATION_NUMBER={GAUGE}&datetime={year}-01-01%2F{year}-12-31"
        for feature in json.loads(fetch(GEO + "daily-mean" + suffix + "&sortby=DATE"))["features"]:
            p = feature["properties"]
            daily.append([p["STATION_NUMBER"], p["DATE"], number(p["LEVEL"]),
                          p["LEVEL_SYMBOL_EN"] or "", number(p["DISCHARGE"]),
                          p["DISCHARGE_SYMBOL_EN"] or ""])
        for feature in json.loads(fetch(GEO + "annual-peaks" + suffix))["features"]:
            p = feature["properties"]
            if p["DATA_TYPE_EN"] == "Water Level":
                levels.append([p["STATION_NUMBER"], p["DATE"], p["TIMEZONE_OFFSET"],
                               p["PEAK_CODE_EN"], number(p["PEAK"]), p["SYMBOL_EN"] or ""])
    for group in (1, 2):
        html = fetch(DFO + str(group))
        require("Sackville River Counting Fence" in html, "Check site 15")
        pairs = re.findall(r'<th scope="row">(\d{4})</th>\s*<td>([^<]+)</td>', html)
        counts[group] = {year: "" if n == "N/A" else n for year, n in pairs}
    fish = [["15", str(y), counts[1][str(y)], counts[2][str(y)]] for y in range(2011, 2027)]
    return sorted(daily), sorted(levels), fish


def check(daily, levels, fish):
    calendar = [(date(2023, 1, 1) + timedelta(i)).isoformat() for i in range(731)]
    require([(r[0], r[1]) for r in daily] == [(GAUGE, d) for d in calendar], "Calendar")
    missing = [d for _, d, level, _, flow, _ in daily if not level or not flow]
    require(missing == ["2023-07-22"], "Check missing values")
    by_day = {r[1]: r[2:] for r in daily}
    require(by_day[missing[0]] == [""] * 4, "Both values should be blank")
    partial = [(r[1], r[4]) for r in daily if r[5] == "Partial Day"]
    require(partial == [("2023-07-21", "14.600"), ("2023-07-23", "79.900")], "Flags")
    require(max(Decimal(r[4]) for r in daily if r[4]) == Decimal("79.9"), "Largest entry")
    print(len(calendar), "days. Missing", missing, "partial flow (m3/s)", partial)
    require(len(levels) == 4 and all(r[0] == GAUGE and r[2] == "-4" for r in levels), "Gauge")
    for y, expected in [("2023", "4.047"), ("2024", "2.277")]:
        peak = {row[3]: row for row in levels if row[1].startswith(y)}
        lo, hi = peak["Minimum"], peak["Maximum"]
        span = Decimal(hi[4]) - Decimal(lo[4])
        days = abs((date.fromisoformat(hi[1][:10]) - date.fromisoformat(lo[1][:10])).days)
        require(span == Decimal(expected), "Gauge range")
        if y == "2023":
            require(days == 49 and hi[5] == "Estimated", "2023 dates and estimate flag")
        print(y, lo[1][:10], lo[4], "m to", hi[1][:10], hi[4], hi[5], "m.",
              span, "m apart,", days, "calendar days apart.")
    require([(r[0], r[1]) for r in fish] == [("15", str(y)) for y in range(2011, 2027)], "Years")
    require([r for r in fish if "" in r] == [["15", "2023", "", ""]], "DFO gap")
    require([r[2:] for r in fish[-3:]] == [["2", "21"], ["2", "0"], ["4", "16"]], "Counts")
    print("DFO", len(fish), "years. Only 2023 unavailable. 2025 has two large and zero small.")


if __name__ == "__main__":
    data = tuple(rows(name) for name in ("bedford-days.csv", "bedford-levels.csv", "sackville-fish.csv"))
    check(*data)
    if "--live" in sys.argv:
        require(source_rows() == data, "Online records differ. Check for updates or format changes.")
        print("All extracts match ECCC and DFO.")
