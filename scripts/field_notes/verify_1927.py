"""Reproduce the 24 August 1927 shipwreck selection and NOAA track comparison.

By Jeffrey Dyer. Python 3.9+ with standard library only. Run in an empty working
directory. The four inputs below will be downloaded if absent. Files already
present are read in place. Delete local input copies to check later editions.
For the historical interpretation, consult printed pp. 29, 33 and 35 of
https://waves-vagues.dfo-mpo.gc.ca/library-bibliotheque/40766330_1927-28.pdf
The federal list and September 25 log date are manual scan transcriptions.

Contains information licensed under the Open Government Licence – Nova Scotia.
https://support.novascotia.ca/services/open-data-portal-licence
Track source: NOAA NCEI IBTrACS v04r01, doi:10.25921/82ty-9e16.
"""
import csv
import hashlib
import json
import math
import urllib.request
from datetime import date, datetime, timezone
from pathlib import Path

INPUTS = {
    "wrecks.csv": "https://data.novascotia.ca/api/v3/views/rq3a-h5hk/export.csv",
    "wrecks.raw": "https://coolcode.ca/shipwrecks/data/wrecks.json",
    "tracks.csv": "https://www.ncei.noaa.gov/data/international-best-track-archive-for-climate-stewardship-ibtracs/v04r01/access/csv/ibtracs.NA.list.v04r01.csv",
    "tracks.raw": "https://coolcode.ca/stormtracks/data/tracks.json",
}
DAY = "1927-08-24"
SID = "1927231N14320"
SABLE = (43.933, -59.915)  # Storm Tracks, https://coolcode.ca/stormtracks/model.mjs
FLEET = {"Uda R. Corkum", "Malaha", "Joyce M. Smith", "Clayton W. Walters"}


def distance(lat, lon):
    a, b, dl = map(math.radians, (lat, SABLE[0], lon - SABLE[1]))
    h = math.sin((b-a)/2)**2 + math.cos(a)*math.cos(b)*math.sin(dl/2)**2
    return 2*6371.0088*math.asin(math.sqrt(h))


def verify():
    for filename, url in INPUTS.items():
        if not Path(filename).exists():
            with urllib.request.urlopen(url, timeout=120) as reply:
                Path(filename).write_bytes(reply.read())
    ship = json.loads(Path("wrecks.raw").read_text(encoding="utf-8"))
    assert ship["meta"]["csvSha256"] == hashlib.sha256(Path("wrecks.csv").read_bytes()).hexdigest()
    with open("wrecks.csv", encoding="utf-8-sig", newline="") as src:
        rows = [r for r in csv.DictReader(src) if r["Date of Wreck"] == DAY]
    records = [x for x in ship["rows"] if x["region"] == "NS" and x["date"] == DAY]
    assert len(rows) == len(records) == 13
    for row in rows:
        assert sum((x["sourceName"], x["place"], x["event"]) ==
                   (row["Vessel Name"], row["Location of wreck"], row["Event"])
                   for x in records) == 1
    island = [x for x in records if x["place"] == "Sable Island"]
    assert len(island) == 5 and sum(x["event"] == "Wrecked" for x in island) == 4
    assert {x["name"] for x in island} & FLEET == {"Uda R. Corkum"}
    assert [x["name"] for x in island if x["event"] == "Unknown"] == ["Uda R. Corkum"]
    assert (date(1927, 9, 25) - date.fromisoformat(DAY)).days == 32
    with open("register-1927-08-24.csv", "w", encoding="utf-8", newline="") as output:
        writer = csv.writer(output, lineterminator='\n')
        writer.writerow(["register_date", "vessel", "place", "event", "shipwreck_explorer"])
        for x in sorted(records, key=lambda r: (r["place"] != "Sable Island", r["name"])):
            writer.writerow([DAY, x["name"], x["place"], x["event"],
                             "https://coolcode.ca/shipwrecks/#wreck=" + x["id"]])

    archive = json.loads(Path("tracks.raw").read_text(encoding="utf-8"))
    storm, = [s for s in archive["storms"] if s["id"] == SID]
    fixes = [(datetime.fromtimestamp(p[0]*60, timezone.utc).strftime("%Y-%m-%d %H:%M:%S"),
              p[1], p[2]) for p in storm["p"]]
    with open("tracks.csv", encoding="utf-8-sig", newline="") as src:
        # The live basin file may acquire other records. Compare this storm only.
        r = csv.reader(src)
        header = next(r)
        assert [header[i] for i in (0, 6, 8, 9, 13)] == ["SID", "ISO_TIME", "LAT", "LON", "TRACK_TYPE"]
        official = [(row[6], float(row[8]), float(row[9])) for row in r
                    if row and row[0] == SID and row[13] == "main"]
    assert fixes == official
    closest = min(fixes, key=lambda row: distance(*row[1:]))
    assert closest == ("1927-08-25 03:00:00", 46.5, -62.8)
    assert round(distance(*closest[1:])) == 364
    print("Verified", len(fixes), "positions. Nearest recorded position to Sable Island:", closest)
    with open("storm-1927-08.csv", "w", encoding="utf-8", newline="") as output:
        writer = csv.writer(output, lineterminator='\n')
        writer.writerow(["ibtracs_sid", "time_utc", "latitude", "longitude", "km_from_sable_reference"])
        for when, lat, lon in fixes:
            writer.writerow([SID, when, lat, lon, round(distance(lat, lon))])


if __name__ == "__main__":
    verify()
