"""Rebuild the corn example with Python 3 from the two original downloads.
Pass the path to CGC’s 2024–25 CSV followed by the Statistics Canada table ZIP.
Optionally pass a directory containing prairiegrain/ and harvestcompare/ checkouts
to verify every selected value against the two CoolCode data snapshots.
"""
import csv, json, sys
from decimal import Decimal
from io import TextIOWrapper
from pathlib import Path
from zipfile import ZipFile

cases = {('Alberta',2020), ('Alberta',2021), ('Alberta',2022), ('Saskatchewan',2021)}
geo = {'Alberta':'11','Saskatchewan':'10'}
stations, harvest = {}, {}
with open(sys.argv[1],encoding='utf-8-sig', newline='') as source:
    for r in csv.DictReader(source):
        p, y = r['Province'], int(r['crop_year'][:4])
        if r['grain'] != 'Corn' or (p,y) not in cases:
            continue
        key = (p,y,r['Station'].strip().title())
        assert r['crop_year']==f'{y}-{y+1}' and key not in stations
        stations[key] = Decimal(r['deliveries_kT'])*1000
with ZipFile(sys.argv[2]) as z, z.open('32100359.csv') as data:
    for r in csv.DictReader(TextIOWrapper(data,encoding='utf-8-sig')):
        p, y = r['GEO'], int(r['REF_DATE'])
        if (p,y) not in cases or r['COORDINATE']!=geo[p]+'.19.11':
            continue
        assert (r['Type of crop'],r['UOM'],r['SCALAR_FACTOR'])==('Corn for grain','Metric tonnes','units')
        assert r['Harvest disposition']=='Production (metric tonnes)' and (p,y) not in harvest
        harvest[p,y] = int(r['VALUE'])
if len(sys.argv)>3:
    root = Path(sys.argv[3])
    g = json.loads((root/'prairiegrain/web/data/grain.json').read_text())
    h = json.loads((root/'harvestcompare/web/data/ca-11.json').read_text())
    points = {}
    for s in g['stations']:
        for year, pairs in zip(g['years'],s['years']):
            p, y = s['province'], int(year[:4])
            if (p,y) not in cases or not pairs:
                continue
            for i, kg in zip(pairs[::2],pairs[1::2]):
                if g['crops'][i]=='Corn':
                    points[p,y,s['name']] = Decimal(kg)/1000
    assert points == stations
    assert {(p,row[0]):row[1] for p,co in geo.items() for row in h[co] if (p,row[0]) in cases} == harvest

with open('corn.csv','w',newline='') as f:
    w=csv.writer(f, lineterminator='\n')
    w.writerow(('province','measure','period','shipping_point','tonnes'))
    for p,y in sorted(cases):
        rows=sorted([(t,s) for (place,year,s),t in stations.items() if (place,year)==(p,y)],reverse=True)
        total=sum(t for t,s in rows)
        print(p,y,len(rows),f'{total:,.3f}',harvest[p,y],f'{total/harvest[p,y]:.2f}')
        w.writerow((p,'Corn for grain production',y,'',harvest[p,y]))
        for t,s in rows:
            w.writerow((p,'Corn deliveries',f'{y}-{y+1}',s,f'{t:.3f}'))
