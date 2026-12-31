"""Reproduce the December 30, 2026 Field Notes from the published CSV extracts."""
import csv
import math
import unittest
from calendar import isleap
from datetime import date, datetime, timedelta
from decimal import Decimal
from itertools import pairwise
from pathlib import Path
from statistics import median

NOTES = Path(__file__).resolve().parents[1] / "field-notes"


def rows(slug, name="data.csv"):
    with (NOTES / slug / name).open(encoding="utf-8", newline="") as source:
        return list(csv.DictReader(source))


def total(records, key):
    return sum(int(row[key]) for row in records)


class DecemberDataTests(unittest.TestCase):
    def test_richards_status_and_rank(self):
        slug = "vancouver-richards-parking-tickets"
        years, leaders = rows(slug), rows(slug, "leaders.csv")
        self.assertEqual([int(r["year"]) for r in years], list(range(2020, 2026)))
        self.assertEqual([int(r["rank_IS"]) for r in years], [29, 12, 6, 4, 3, 6])
        self.assertEqual(len(leaders), 72)
        self.assertEqual([total(years, key) for key in ("records", "VA", "IS")], [80330, 68264, 11994])
        for row in years:
            self.assertEqual(sum(int(row[k]) for k in ("IS", "VA", "WR", "VS")), int(row["records"]))
            self.assertEqual(row["rank_all"], "1")
            for basis, column, rank in (("all", "records", "rank_all"), ("issued", "IS", "rank_IS")):
                group = [r for r in leaders if r["year"] == row["year"] and r["basis"] == basis]
                self.assertEqual(len({r["block"] for r in group}), 6)
                counts = [int(r["records"]) for r in group]
                self.assertEqual(counts, sorted(counts, reverse=True))
                self.assertEqual([int(r["rank"]) for r in group], [1 + counts.index(n) for n in counts])
                richards = [(r["rank"], r["records"]) for r in group if r["block"] == "800 Richards St"]
                self.assertEqual(richards, [(row[rank], row[column])] if int(row[rank]) <= 6 else [])
        before, after = years[-2:]
        self.assertEqual([int(after[k]) - int(before[k]) for k in ("records", "IS")], [1178, -387])
        self.assertEqual(round(100 * int(after["VA"]) / int(after["records"]), 1), 87.7)
        self.assertEqual(round(100 * int(after["VA"]) / int(after["city_VA"]), 1), 21.6)
        issued = [r for r in leaders if r["year"] == "2025" and r["basis"] == "issued"]
        self.assertEqual((issued[0]["block"], issued[0]["records"]), ("900 Canada Place", "5776"))
        self.assertEqual(int(issued[4]["records"]) - int(issued[5]["records"]), 6)

    def test_last_trains(self):
        slug = "translink-new-years-eve-tap-out"
        trains = rows(slug)
        expected = {"Production Way–University": "01:52", "YVR–Airport": "02:08",
                    "Lougheed": "02:12", "Richmond–Brighouse": "02:15", "King George": "02:16"}
        self.assertEqual({r["destination"]:r["confirmed_departure_pt"] for r in trains}, expected)
        page = (NOTES / slug / "index.html").read_text(encoding="utf-8")
        table = page.split('<h2 id="last-trains">')[1].split("</table>")[0]
        self.assertEqual(table.count('scope="row"'), 5)
        self.assertEqual(len({r["verified_at"] for r in trains}), 1)
        for row in trains:
            self.assertEqual(row["departure_date"], "2027-01-01")
            verified = datetime.fromisoformat(row["verified_at"])
            self.assertEqual(verified.date(), date(2026, 12, 31))
            self.assertIn(f'"dateModified": "{row["verified_at"]}"', page)
            time = expected[row["destination"]]
            self.assertIn(f'<th scope="row">{row["destination"]}</th><td><strong>'
                          f'<time datetime="2027-01-01T{time}">{time.lstrip("0")}&nbsp;a.m.</time>', table)
        for obsolete in ("1:40", "2:05", "2:11"):
            self.assertNotIn(obsolete, table)
        # Preserve the original snapshot for the correction record.
        self.assertEqual(len({r["destination"] for r in trains}), 5)
        gaps = []
        for row in trains:
            a, b = [datetime.strptime(row[key], "%H:%M") for key in ("announcement_as_seen_2026_12_30", "holiday_schedule_as_seen_2026_12_30")]
            gap = (b - a) // timedelta(minutes=1)
            self.assertEqual(gap, int(row["original_gap_minutes"]))
            gaps.append(gap)
        self.assertEqual(sorted(gaps), [0, 0, 1, 3, 12])
        self.assertEqual(sorted((r["announcement_as_seen_2026_12_30"], r["holiday_schedule_as_seen_2026_12_30"]) for r in trains),
                         [("01:40", "01:52"), ("02:05", "02:08"), ("02:11", "02:12"),
                          ("02:15", "02:15"), ("02:16", "02:16")])

    def test_payphone_daily_revenue(self):
        annual = rows("canadian-payphone-revenue")
        self.assertEqual([int(r["year"]) for r in annual], list(range(2013, 2026)))
        for row in annual:
            days = 366 if isleap(int(row["year"])) else 365
            self.assertEqual(int(row["calendar_days"]), days)
            cents = Decimal(row["CAD_per_phone"]) * 100 / days
            self.assertEqual(round(cents, 3), Decimal(row["cents_per_day"]))
        a, b = annual[-2:]
        self.assertEqual(int(a["payphones"]) - int(b["payphones"]), 1355)
        self.assertEqual(Decimal(b["CAD_per_phone"]) - Decimal(a["CAD_per_phone"]), Decimal("1.19"))
        self.assertEqual((a["total_million_CAD"], b["total_million_CAD"]), ("1.4", "1.3"))
        self.assertEqual(Decimal(b["cents_per_day"]), Decimal("26.551"))

    def test_fireball_intervals_and_positions(self):
        slug = "fireballs-eight-minutes-apart"
        events = rows(slug)
        self.assertEqual(len(events), 1074)
        keys = [r["peak_utc"] for r in events]
        self.assertEqual(keys, sorted(set(keys)))
        dates = list(map(datetime.fromisoformat, keys))
        gaps = sorted(((b - a) // timedelta(seconds=1), i) for i, (a, b) in enumerate(pairwise(dates)))
        self.assertEqual([n for n, i in gaps if n < 3600], [494, 1368, 2554, 3021])
        closest = rows(slug, "closest.csv")
        self.assertEqual(len(closest), 10)
        for (seconds, i), pair in zip(gaps, closest):
            self.assertEqual((seconds, keys[i], keys[i+1]),
                             (int(pair["seconds"]), pair["first_utc"], pair["second_utc"]))
            fields = [r[k] for r in events[i:i+2] for k in ("latitude_deg", "longitude_deg")]
            if not all(fields):
                self.assertEqual(pair["surface_km"], "")
                continue
            lat1, lon1, lat2, lon2 = map(math.radians, map(float, fields))
            h = (math.sin((lat2 - lat1) / 2) ** 2
                 + math.cos(lat1) * math.cos(lat2) * math.sin((lon2 - lon1) / 2) ** 2)
            km = 2 * 6371.0088 * math.asin(math.sqrt(h))
            self.assertEqual(round(km), int(pair["surface_km"]))
        self.assertEqual([r["surface_km"] for r in closest[:4]], ["", "8202", "13919", "11207"])

    def test_warming_centre_denominators(self):
        slug = "toronto-warming-centres-83"
        week, programs = rows(slug), rows(slug, "programs.csv")
        self.assertEqual([date.fromisoformat(r["date"]) for r in week], [date(2026, 12, d) for d in range(22, 29)])
        self.assertEqual(len({r["program_id"] for r in programs}), 3)
        self.assertEqual((total(programs, "occupied_beds"), total(programs, "capacity_actual_bed")), (83, 143))
        first = week[0]
        self.assertEqual((int(first["website_occupied"]), int(first["website_capacity"])), (83, 83))
        self.assertEqual(int(first["program_occupied"]), total(programs, "occupied_beds"))
        self.assertEqual(int(first["program_capacity"]), total(programs, "capacity_actual_bed"))
        self.assertEqual(sum(r["website_occupied"] == r["website_capacity"] for r in week), 4)
        self.assertEqual(sum(r["website_occupied"] == r["program_occupied"] for r in week), 4)
        self.assertEqual(sum(r["website_capacity"] == r["program_capacity"] for r in week), 0)

    def test_federal_advertising(self):
        ads = rows("ottawa-reddit-x-advertising")
        platforms = "LinkedIn Snapchat Meta Reddit Pinterest TikTok X Quora".split()
        # Keep the source's displayed total even when the individual dollar amounts differ.
        self.assertEqual([int(r["reported_total"]) - sum(int(r[p]) for p in platforms) for r in ads],
                         [2, 0, 0, 1, 0])
        self.assertEqual([r["fiscal_year"] for r in ads if int(r["Reddit"]) > int(r["X"])], ["2024–25"])
        previous, latest = ads[-2:]
        self.assertEqual(int(previous["X"]) - int(previous["Reddit"]), 38368)
        self.assertEqual(int(latest["Reddit"]) - int(latest["X"]), 915982)
        self.assertEqual(round(int(latest["Reddit"]) / int(latest["X"]), 2), 24.55)

    def test_direction_switch(self):
        routes = rows("route-555-crowded-direction")
        self.assertEqual(len({r["route"] for r in routes}), 173)
        for row in routes:
            am, pm = [float(row[t + "_A_pct"]) - float(row[t + "_B_pct"]) for t in ("am", "pm")]
            self.assertEqual(int(row["switched"]), int(am * pm < 0))
            self.assertAlmostEqual(float(row["smaller_gap_pp"]), min(abs(am), abs(pm)), delta=0.00000051)
        switched = [r for r in routes if r["switched"] == "1"]
        self.assertEqual(len(switched), 137)
        first = max(switched, key=lambda r: float(r["smaller_gap_pp"]))
        self.assertEqual((first["route"], first["direction_A"], first["direction_B"]), ("555", "East", "West"))
        self.assertLess(float(first["am_A_pct"]), float(first["am_B_pct"]))
        self.assertGreater(float(first["pm_A_pct"]), float(first["pm_B_pct"]))
        self.assertEqual(round(float(first["smaller_gap_pp"]), 1), 50.6)

    def test_counterfeit_toonies(self):
        slug = "counterfeit-toonies-29-coins"
        coins = rows(slug)
        self.assertEqual([int(r["year"]) for r in coins], list(range(2019, 2026)))
        self.assertEqual(max(coins, key=lambda r: int(r["toonie_passed"]))["year"], "2022")
        peak = max(coins, key=lambda r: int(r["toonie_seized"]))
        self.assertEqual(peak["year"], "2023")
        self.assertEqual([int(r["coins"]) for r in rows(slug, "lots.csv")], [12049, 14581])
        seized = int(peak["toonie_seized"])
        lots = total(rows(slug, "lots.csv"), "coins")
        self.assertEqual((seized, lots, seized - lots), (26659, 26630, 29))
        self.assertEqual(round(100 * lots / seized, 2), 99.89)
        self.assertEqual((total(coins[-2:], "toonie_seized"), total(coins[-2:], "toonie_passed")), (0, 18354))

    def test_dettah_seasons(self):
        seasons = rows("dettah-ice-road-three-winters")
        self.assertEqual([date.fromisoformat(r["closing"]).year for r in seasons], list(range(1994, 2027)))
        days = [int(r["elapsed_days"]) for r in seasons]
        for row, length in zip(seasons, days):
            self.assertEqual((date.fromisoformat(row["closing"]) - date.fromisoformat(row["opening"])).days, length)
        self.assertEqual(median(days), 113)
        self.assertEqual(days[-3:], [72, 108, 123])
        self.assertEqual((min(days), sum(days[-3:])), (72, 303))
        windows = [(sum(days[i:i+3]), seasons[i]["season"]) for i in range(len(days) - 2)]
        self.assertEqual(min(windows), (270, "2022–23"))

    def test_willoughby_snapshots(self):
        entries = rows("willoughby-active-map")
        times = sorted({r["checked_utc"] for r in entries})
        self.assertEqual([datetime.fromisoformat(t).day for t in times], [7, 8, 11, 16, 22, 29])
        self.assertEqual(len({r["snapshot_sha"] for r in entries}), 6)
        self.assertTrue(all(t.startswith("2026-12-") for t in times))
        self.assertEqual({r["last_status"] for r in entries}, {"ACTIVE"})
        for timestamp in times:
            snapshot = [r for r in entries if r["checked_utc"] == timestamp]
            self.assertEqual(len({r["snapshot_sha"] for r in snapshot}), 1)
            self.assertEqual(len({r["folder"] for r in snapshot}), 4)
        for project, pattern in [("08-14-0210", [2, 0, 0, 0, 0, 0]), ("08-14-0211", [2, 2, 2, 0, 0, 0])]:
            folders = [r for r in entries if r["project"] == project]
            self.assertEqual(len(folders), 12)
            self.assertEqual([total([r for r in folders if r["checked_utc"] == t], "map_listed") for t in times],
                             pattern)

    def test_freenet_openings(self):
        events = rows("ottawa-halifax-freenets")
        openings = {r["network"]: date.fromisoformat(r["when"]) for r in events
                    if r["milestone"] in ("Public opening", "Formal opening")}
        self.assertEqual(openings, {"Ottawa": date(1993, 2, 1), "Halifax": date(1994, 6, 16)})
        self.assertEqual((openings["Halifax"] - openings["Ottawa"]).days, 500)
