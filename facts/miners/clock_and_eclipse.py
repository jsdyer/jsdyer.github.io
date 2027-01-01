"""Regenerate two illustrated puzzles and quiz sets from reviewed public records."""
import argparse
import csv
from datetime import datetime, timedelta, date
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import xml.etree.ElementTree as ET

FACTS = Path(__file__).resolve().parents[1]
REV = "a9a3ebd88d5104586546364a600472ca28aff267"
BASE = "web/data/month-end/"
ARCHIVE = "https://coolcode.ca/buoybench/data/month-end/"
SOLAR = "https://reports-public.ieso.ca/public/GenOutputbyFuelHourly/PUB_GenOutputbyFuelHourly_2024.xml"
DEMAND = "https://reports-public.ieso.ca/public/Demand/PUB_Demand_2024.csv"
ECLIPSE = "https://www.ieso.ca/en/Sector-Participants/IESO-News/2024/04/Managing-the-Electricity-Grid-During-the-Solar-Eclipse"
DRAWER = "https://coolcode.ca/datadrawer/new-charts/eclipse/"


def extract_issues(checkout):
    def read(path):
        return subprocess.check_output(["git", "-C", checkout, "show", REV + ":" + BASE + path])
    index = read("index.json")
    month = next(m for m in json.loads(index)["months"] if m["month"] == "2026-12")
    rows = []
    for f in month["files"]:
        raw = read(f["path"])
        assert sha256(raw).hexdigest() == f["sha256"]
        issued = ET.fromstring(raw).findall("./regularForecast/dateTime")
        stamps = {d.attrib['zone']: d for d in issued}
        issue, = f["issues"]
        local = stamps[issue["zone"]]
        assert stamps["UTC"].findtext("timeStamp") == issue["rawUtc"]
        assert local.findtext("timeStamp") == issue["local"]
        assert local.attrib["UTCOffset"] == issue["utcOffset"]
        rows.append({**{key:f[key] for key in ("areaId","area","language","path","source","sha256")}, **issue})
    return dict(revision=REV, capture=month["checkedAt"], indexHash=sha256(index).hexdigest(),
                dataSource="Environment and Climate Change Canada",
                licence="https://eccc-msc.github.io/open-data/licence/readme_en/",
                archive=ARCHIVE, files=rows)


def extract_solar(ieso):
    xml = ieso / 'hourly.xml'
    demand = ieso / 'demand.csv'
    with demand.open(encoding="utf-8-sig") as f:
        loads = {(r[0],int(r[1])):int(r[3]) for r in csv.reader(f) if r and r[0].startswith("2024-04-")}
    days = []
    for day in ET.parse(xml).findall('.//{*}DailyData'):
        stamp = day.findtext('{*}Day')
        when = date.fromisoformat(stamp)
        if when.year != 2024 or when.month != 4 or when.weekday() != 0:
            continue
        rows = {}
        for hour in day.findall('{*}HourlyData'):
            h = int(hour.findtext('{*}Hour'))
            if not 10 <= h <= 19:
                continue
            solar, = [t for t in hour.findall('{*}FuelTotal') if t.findtext('{*}Fuel') == 'SOLAR']
            assert solar.findtext('{*}EnergyValue/{*}OutputQuality') == "0"
            rows[h] = [int(solar.findtext('{*}EnergyValue/{*}Output')), loads[stamp,h]]
        assert set(rows) == set(range(10,20))
        days.append(dict(day=when.day, solar=[rows[h][0] for h in sorted(rows)],
                         demand=[rows[h][1] for h in sorted(rows)]))
    return dict(publisher="Independent Electricity System Operator", sources=[SOLAR,DEMAND,ECLIPSE],
                hashes=[sha256(f.read_bytes()).hexdigest() for f in [xml,demand]],
                units="MW", month="2024-04", hoursEndingEST=list(range(10,20)), mondays=days)


def card(topic, slug, name, question, fact, method, options, evidence, record, source, publisher, snapshot):
    return dict(id=slug+'-'+name, topic=topic, title=question, browseQuestion=True, fact=fact, method=method,
                question=question, answer=options[0], options=options,
                evidence=[dict(label=k,value=str(v),**({'url':link[0]} if link else {})) for k,v,*link in evidence],
                record=record,source=source,publisher=publisher,snapshot=snapshot,
                input='/facts/inputs/'+slug+'.json')


def time_utc(row):
    local = datetime.strptime(row['local'],'%Y%m%d%H%M')
    return local - timedelta(hours=int(row['utcOffset']))


def clocks(data):
    rows=data["files"]
    assert len({r["source"] for r in rows}) == len(rows)
    for r in rows:
        assert r['rawUtc'].startswith('20261232') and r["section"] == 'regularForecast'
        assert time_utc(r).strftime('%Y-%m-%dT%H:%M:%SZ') == r['resolvedUtc']
        assert r['rawUtc'][8:] == time_utc(r).strftime('%H%M')
    a, b = [next(r for r in rows if r["language"] == "en" and r['areaId']==key)
            for key in ("m0000053", "m0000028")]
    urls, distinct, areas = len(rows),len({r['sha256'] for r in rows}),len({r['areaId'] for r in rows})
    assert (urls,distinct,areas)==(88,44,21)
    assert (time_utc(b)-time_utc(a)) == timedelta(hours=4, minutes=30)
    assert (a['local'],a['utcOffset'],b['local'],b['utcOffset'])==('202612312000','-4','202612312130','-7')
    def row(name,q,f,m,o,e,ref=a):
        return card("December 32 at sea","marine-midnight",name,q,f,m,o,e,
                    "https://coolcode.ca/buoybench/#month-end",ARCHIVE+ref["path"],
                    data['dataSource'],"Buoy Bench archive at "+data["capture"]+". This sample covers the monitored marine areas only. The original files are unchanged.")
    stamps=[('UTC field',a['rawUtc'],ARCHIVE+a['path']),('Local field','Dec 31, 2026 · 20:00 at UTC−4'),('Converted','Jan 1, 2027 · 00:00 UTC')]
    counts=[('Download URLs',urls),('Distinct XML contents',distinct),('Marine area IDs',areas)]
    return [
        row("date","Which date appeared in a Halifax Harbour forecast’s UTC field?",
            "A Halifax Harbour marine forecast said December 32, 2026. Its local issue time converts to midnight UTC on January 1, 2027.",
            "Read the regular forecast’s issue fields together. The file gives a valid local date and an explicit offset. Adding four hours to 8 p.m. crosses both a month and a year.",
            ["December 32","January 0","November 31","February 30"],stamps),
        row("georgia","What time did the Strait of Georgia’s 9:30 p.m. issue become in UTC?",
            "The Strait of Georgia’s 9:30 p.m. issue on December 31, 2026 converts to 04:30 UTC on January 1 using the file’s own seven-hour offset.",
            "Subtract the signed offset printed in this file. The time after midnight is correct even though its UTC date says December 32.",
            ["04:30 the next day","02:30 the next day","05:30 the next day","14:30 the same day"],
            [('Local issue','2026-12-31 · 21:30'),('Offset','UTC−7'),('UTC field',b['rawUtc'],ARCHIVE+b['path'])],b),
        row("gap","How far apart were the Halifax and Strait of Georgia issues in real time?",
            "Two December 31 marine forecasts were 90 minutes apart on their local clocks. Their issue times were actually 4½ hours apart.",
            "Halifax’s local time uses UTC−4 and the Strait of Georgia file uses UTC−7. Subtract the converted times on January 1, 2027.",
            ["4 hours 30 minutes","90 minutes","3 hours","7 hours 30 minutes"],
            [('Halifax · 20:00','00:00 UTC',ARCHIVE+a['path']),('Strait of Georgia · 21:30','04:30 UTC',ARCHIVE+b['path'])]),
        row("copies","How many different XML files were behind 88 affected download links?",
            "In one December 2026 marine forecast sample, 88 URLs with an impossible date led to 44 distinct XML files.",
            "Group the saved bytes by SHA-256 digest. Different filenames can carry identical contents. Language versions remain separate when their bytes differ.",
            [str(distinct),"21","42","88"],counts),
        row("areas","How many marine areas did the 88 affected links represent?",
            "The December 32 sample covered 21 forecast areas. Counting each URL as a place would have more than quadrupled that total.",
            "Count each area identifier once across publication times and languages. The archive covered 20 Atlantic areas and the Strait of Georgia. This sample alone gives no national error rate.",
            [str(areas),"44","22","88"],counts)]


def eclipse(data):
    days=data["mondays"]
    assert [d['day'] for d in days]==[1,8,15,22,29]
    h=data['hoursEndingEST'].index(15)
    changes=[d['solar'][h+1]-d['solar'][h] for d in days]
    s, d = [days[1][key][h-1:h+2] for key in ('solar','demand')]
    assert s==[243,80,231] and d==[14986,15930,15219]
    assert changes==[-80,151,-39,-61,-72]
    def row(name,q,f,m,o,e,view='solar',src=SOLAR):
        return card("Ontario’s eclipse hour","eclipse-hour",name,q,f,m,o,e,DRAWER+'?view='+view,
                    src,data['publisher'],"April 2024 · IESO hourly reports checked January 1, 2027. Hours use fixed EST. Grid solar excludes distribution-connected panels.")
    solar=[(f'Hour {n+14}',f'{v:,} MW') for n,v in enumerate(s)]
    return [
        row("monday","Which April 2024 Monday saw Ontario’s grid solar output rise from Hour 15 to Hour 16?",
            "On eclipse Monday, Ontario’s grid solar output rose 151 MW from Hour 15 to 16. It fell over the same interval on all four other Mondays that April.",
            "For each Monday subtract the Hour 15 reading from Hour 16. The five days can differ in cloud cover as well as sunlight.",
            ["April 8","April 1","April 22","April 29"],[(f"April {r['day']}",f'{delta:+d} MW') for r,delta in zip(days,changes)],'mondays'),
        row("clock","Which IESO hour includes 3:20 p.m. in Niagara Falls on April 8, 2024?",
            "The April 2024 eclipse reached Niagara Falls around 3:20 p.m. EDT. Ontario’s grid operator puts that moment in Hour 15.",
            "The reports use hour-ending standard time. Subtract one hour from the daylight clock. At 2:20 p.m. EST, the reporting hour ends at 3 p.m. EST.",
            ["Hour 15","Hour 14","Hour 16","Hour 17"],[("Local daylight time","15:20 EDT"),("Report clock","14:20 EST"),("End of Hour 15","16:00 EDT")],src=ECLIPSE),
        row("dip","How far did Ontario’s grid solar output fall from Hour 14 to Hour 15 on eclipse day?",
            "Ontario’s hourly grid solar output dropped from 243 MW to 80 MW on April 8, 2024, then recovered to 231 MW.",
            "Subtract the two hourly means. This comparison smooths out the deepest part of the eclipse.",
            [f'{s[0]-s[1]} MW',"80 MW","151 MW","944 MW"],solar),
        row("demand","How much did Ontario demand rise from Hour 14 to 15 on April 8, 2024?",
            "Ontario demand rose 944 MW in the hour containing the eclipse. The following hour it fell 711 MW.",
            "Read Ontario Demand in the IESO file. These are changes between hourly readings. Local solar production and changes in consumption can both affect demand on the grid.",
            [f'{d[1]-d[0]} MW',"711 MW","151 MW","163 MW"],[(f'Hour {n+14}',f'{v:,} MW') for n,v in enumerate(d)],'demand',DEMAND),
        row("return","How close was grid solar output in Hour 16 to its Hour 14 level on eclipse day?",
            "By Hour 16 on April 8, Ontario’s grid solar output was within 12 MW of the reading two hours earlier.",
            "Compare 231 MW with 243 MW. The result measures the gap between two hourly readings, with no estimate of how much power a day without an eclipse would have produced.",
            ["12 MW lower","12 MW higher","151 MW lower","163 MW lower"],solar)]


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--buoybench',type=Path)
    p.add_argument('--ieso',type=Path, help='Directory with hourly.xml and demand.csv from the IESO')
    p.add_argument('--check',action='store_true')
    args=p.parse_args()
    def save(path,value):
        if args.check:
            if json.loads(path.read_text())!=value:
                raise SystemExit('Review differences in '+str(path))
        else:
            path.write_text(json.dumps(value,ensure_ascii=False,indent=2)+'\n')
    for slug,extract,source,build in [('marine-midnight',extract_issues,args.buoybench,clocks),
                                      ('eclipse-hour',extract_solar,args.ieso,eclipse)]:
        path=FACTS/'inputs'/f'{slug}.json'
        inputs=extract(source) if source else json.loads(path.read_text())
        result=build(inputs)
        if source:
            save(path,inputs)
        save(FACTS/'data'/path.name,result)


if __name__=='__main__':
    main()
