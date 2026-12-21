"""Rebuild april.csv with Python 3.10+ in an empty folder. Optionally pass a Hydro-Québec CSV export path as the first argument to compare both sources.
Derived from © Hydro-Québec, History of electricity demand in Québec, CC BY-NC 4.0.
https://donnees.hydroquebec.com/explore/dataset/historique-demande-electricite-quebec/
https://creativecommons.org/licenses/by-nc/4.0/
"""
from datetime import datetime
from zoneinfo import ZoneInfo
from decimal import Decimal
from statistics import median
import csv, json, gzip, sys, urllib.request
from pathlib import Path
URL = 'https://raw.githubusercontent.com/jsdyer/gridpulse/5378a78509b16dee5fa8c27c612b8397720b95d5/web/data/regional/qc.json.gz'
path = Path('qc.json.gz')
if not path.exists():
    urllib.request.urlretrieve(URL,path)
def select(rows):
    result = {}
    for stamp, value in rows:
        dt = datetime.fromisoformat(stamp).astimezone(ZoneInfo('America/Toronto'))
        if dt.month==4 and 2019<=dt.year<=2025 and dt.hour in (15,16):
            key = (dt.date(), dt.hour)
            assert key not in result and dt.minute==0
            result[key] = Decimal(str(value))
    assert len(result)==420
    return result
with gzip.open(path) as src:
    grid = select((s,v[0]) for s,v in json.load(src, parse_float=Decimal)['rows'])
if len(sys.argv)>1:
    with open(sys.argv[1],encoding='utf-8-sig') as raw:
        assert grid==select((r['date'],r['moyenne_mw']) for r in csv.DictReader(raw,delimiter=';'))
days=sorted({d for d,h in grid})
assert len(days)==210
with open('april.csv','w',newline='') as out:
    w=csv.writer(out,lineterminator='\n')
    w.writerow(['date_EDT','weekday','hour_ending_15_MW','hour_ending_16_MW','change_MW','absolute_change_MW'])
    for d in days:
        change=grid[d,16]-grid[d,15]
        w.writerow([d,d.strftime('%A'),grid[d,15],grid[d,16],change,abs(change)])
for subset in (days, [d for d in days if d.weekday()==0]):
    a=sorted((abs(grid[d,16]-grid[d,15]),d.isoformat()) for d in subset)
    print(len(a),a[:3],median(x for x,_ in a))
