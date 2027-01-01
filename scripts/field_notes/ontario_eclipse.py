"""Reproduce the Ontario companion CSV from the two 2024 IESO reports.

Run python3 scripts/field_notes/ontario_eclipse.py demand.csv hourly.xml
to write the three rows to stdout. Source links are in the Field Note.
"""
import csv
from datetime import datetime, timedelta, timezone
from pathlib import Path
import sys
import xml.etree.ElementTree as ET
from zoneinfo import ZoneInfo

DAY = "2024-04-08"
HOURS = (14, 15, 16)


def extract(demand_file, generation_file):
    with Path(demand_file).open(encoding="utf-8-sig", newline="") as stream:
        rows = csv.DictReader(line for line in stream if not line.startswith("\\"))
        demand = [(int(r["Hour"]), int(r["Ontario Demand"])) for r in rows
                  if r["Date"] == DAY and int(r["Hour"]) in HOURS]
    daily, = ET.parse(generation_file).findall(f".//{{*}}DailyData[{{*}}Day='{DAY}']")
    solar = []
    for record in daily.findall("{*}HourlyData"):
        hour = int(record.findtext("{*}Hour"))
        if hour in HOURS:
            value, = record.findall("{*}FuelTotal[{*}Fuel='SOLAR']/{*}EnergyValue")
            if value.findtext("{*}OutputQuality") != "0":
                raise ValueError(f"Review solar quality for hour {hour}")
            solar.append((hour, int(value.findtext("{*}Output"))))
    for series in demand, solar:
        if sorted(h for h, _ in series) != list(HOURS):
            raise ValueError("Expected one value per selected hour in each source")
    # IESO uses fixed EST. The end labels are hourly, e.g. HE15 ends at 16:00 EDT.
    midnight = datetime.fromisoformat(DAY).replace(tzinfo=timezone(timedelta(hours=-5)))
    for hour in HOURS:
        end = (midnight + timedelta(hours=hour)).astimezone(ZoneInfo("America/Toronto"))
        yield (DAY, hour, end.isoformat(timespec="minutes"), dict(demand)[hour], dict(solar)[hour])


if __name__ == "__main__":
    records = list(extract(*sys.argv[1:]))
    writer = csv.writer(sys.stdout, lineterminator="\n")
    writer.writerow(["date", "hour_ending_est", "end_toronto", "ontario_demand_mw", "grid_solar_hourly_mean_mw"])
    writer.writerows(records)
