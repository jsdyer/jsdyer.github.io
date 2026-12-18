"""Independently verify one Nova Scotia Camp Calendar edition, offline.

Run from the CoolCode hub checkout with the matching local provincial CSV.

    python3 docs/audits/check_camp_calendar.py /path/to/export.csv ../campcalendar/web/data

Tested on CPython 3.12.16 using only the standard library. No importer code,
network access or saved trip records. Only detailed Equipment labels determine
the type. The broad TentOrRV flag plays no part in these checks. The audit
retains lead-day numbers in memory and reports aggregate counts only.
"""
import argparse
import csv
import json
from collections import Counter, defaultdict
from datetime import date, datetime, timedelta
from itertools import product
from math import ceil
from pathlib import Path

TENTS = {"Single Tent", "2 or more Tents"}
RVS = {"RV less than 20ft", "RV between 20 and 30ft", "RV between 30 and 40ft", "RV greater than 40ft"}


class AuditError(Exception):
    """A diagnostic safe to print without exposing raw input."""


def local_date(text):
    if "/" in text:
        m, d, y = map(int, text.split("/"))
        return date(y, m, d)
    return datetime.fromisoformat(text).date()


def read_csv(path):
    groups, holidays = defaultdict(list), defaultdict(list)
    rejected = dict.fromkeys(("notCampsite", "unclassifiedEquipment", "badDateOrNights",
                              "missingPark", "createdAfterArrival", "noOvernightStay"), 0)
    gear = {"Tent": 0, "RV": 0}
    count = 0
    with path.open(encoding="utf-8-sig", newline="") as source:
        rows = csv.reader(source, strict=True)
        header = next(rows, [])
        fields = ["BookingCategory", "Park", "Equipment", "ArrivalDate", "CreateDate", "LengthOfStay(Nights)"]
        if any(header.count(f) != 1 for f in fields):
            raise AuditError("Missing or duplicate source column.")
        indexes = [header.index(f) for f in fields]
        for count, row in enumerate(rows, 1):
            if len(row) != len(header):
                raise AuditError("Malformed reservation row.")
            category, park, equipment, arrival, created, stay = (row[i].strip() for i in indexes)
            if category != "Campsite":
                rejected["notCampsite"] += 1
                continue
            if equipment == "N/A":
                rejected["unclassifiedEquipment"] += 1
                continue
            if equipment not in TENTS and equipment not in RVS:
                raise AuditError("Review new Equipment category.")
            try:
                start = local_date(arrival)
                days = (start - local_date(created)).days
                nights = int(stay)
            except ValueError:
                rejected["badDateOrNights"] += 1
                continue
            if not park or days < 0 or nights < 1:
                reason = "missingPark" if not park else "createdAfterArrival" if days < 0 else "noOvernightStay"
                rejected[reason] += 1
                continue
            kind = "RV" if equipment in RVS else "Tent"
            gear[kind] += 1
            weekend = start.isoweekday() in (5, 6)
            for month, kit, day in product((0, start.month), ("all", kind), ("all", "weekend" if weekend else "weekday")):
                groups[month, park, kit + "/" + day, start.year].append(days)
            if weekend and 7 <= start.month <= 9:
                # Find the Monday following this Friday or Saturday and look
                # one week in either direction for an August/September holiday.
                monday = start + timedelta(days=8 - start.isoweekday())
                for offset in (-1, 0, 1):
                    target = monday - timedelta(weeks=offset)
                    if target.month in (8, 9) and target.day <= 7:
                        for place, kit in product(("All parks", park), ("all", kind)):
                            holidays[place, kit, target, offset].append(days)
    return count, gear, rejected, groups, holidays


def summary(values):
    ordered = sorted(values)
    n = len(ordered)
    ranks = [ordered[ceil(q * n / 4) - 1] for q in (1, 2, 3)]
    bins = Counter(sum(d >= edge for edge in (1, 8, 31, 91)) for d in ordered)
    return [n, *ranks, *(bins[i] for i in range(5))]


def holiday_rows(samples):
    def stats(values):
        if len(values) >= 5:
            n, low, days, high = summary(values)[:4]
            return dict(n=n, low=low, days=days, high=high)

    for (park, kit, monday, offset), values in samples.items():
        if offset or len(values) < 5:
            continue
        a, b = (samples.get((park, kit, monday, i), []) for i in (-1, 1))
        yield dict(park=park, equipment=kit, monday=monday.isoformat(),
                   name="Natal Day" if monday.month == 8 else "Labour Day",
                   holiday=stats(values), previous=stats(a), following=stats(b),
                   adjacent=stats(a + b) if min(len(a), len(b)) >= 5 else None)


def unique(pairs):
    if len(dict(pairs)) != len(pairs):
        raise AuditError("Duplicate field in saved JSON.")
    return dict(pairs)


def verify(source, folder):
    def read(name):
        return json.loads((folder / name).read_text(encoding="utf-8"), object_pairs_hook=unique)

    def match(label, actual, expected):
        if json.dumps(actual, sort_keys=True) != json.dumps(expected, sort_keys=True):
            raise AuditError(f"Mismatch in {label}.")

    total, gear, rejected, groups, holidays = read_csv(source)
    status = read("status.json")
    match("Source count", status["sourceRows"], total)
    match("Included count", status["count"], sum(gear.values()))
    match("Equipment totals", status["quality"]["includedByEquipment"], gear)
    match("Exclusions", status["quality"]["excludedByReason"], rejected)
    months, parks, _, years = map(set, zip(*groups))
    match("Months", status["months"], sorted(months - {0}))
    match("Parks", status["parks"], sorted(parks))
    match("Years", status["years"], sorted(years))
    pooled, series = defaultdict(list), defaultdict(dict)
    hidden = 0
    for (m, park, key, year), leads in groups.items():
        pooled[m, park, key].extend(leads)
        n = len(leads)
        hidden += n < 5
        series[m, park, key][str(year)] = [n, sorted(leads)[(n - 1) // 2]] if n >= 5 else None
    for prefix in ("month", "years"):
        match(prefix + " files", sorted(p.name for p in folder.glob(prefix + "-*.json")),
              sorted(f"{prefix}-{m}.json" for m in months))
        for month in sorted(months):
            expected = defaultdict(dict)
            for (m, park, key), leads in pooled.items():
                if m == month:
                    expected[park][key] = summary(leads) if prefix == "month" else series[m, park, key]
            name = f"{prefix}-{month}.json"
            match(name, read(name), expected)
    saved = read("weekends.json")
    match("Weekend retrieval date", saved["retrieved"], status["retrieved"])
    order = lambda r: (r["park"], r["equipment"], r["monday"])
    expected = sorted(holiday_rows(holidays), key=order)
    match("Holiday comparisons", sorted(saved["rows"], key=order), expected)
    place = "park" if len(parks) == 1 else "parks"
    print(f"Verified {sum(gear.values()):,} of {total:,} records across {len(parks)} {place}.")
    print(f"{len(pooled):,} pooled groups, {len(groups):,} annual groups ({hidden} suppressed), "
          f"{len(expected):,} holiday comparisons.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Check Camp Calendar against a local Nova Scotia reservation CSV.")
    parser.add_argument("csv", type=Path)
    parser.add_argument("data", type=Path, help="Camp Calendar web/data directory")
    args = parser.parse_args()
    try:
        verify(args.csv, args.data)
    except AuditError as error:
        raise SystemExit(f"Verification failed. {error}") from None
    except (OSError, csv.Error, KeyError, TypeError, IndexError, ValueError, OverflowError):
        # Malformed values must never send individual booking details to a log.
        raise SystemExit("Verification failed. Check the supplied CSV and edition files.") from None
