"""By Jeffrey Dyer. Rebuild polaris.csv with Python 3.10+, Node.js 18+ and internet.
Use an empty directory. Run python3 wilmot-polaris.py. Add --erfa for an
independent check (python3 -m pip install pyerfa). Use --scans to check the
editions of the two UNB scans. Inspect the manuscript by eye for the bearing.

Sky Geometry uses Astronomy Engine by Don Cross, MIT. The Polaris row is
adapted from the IAU Working Group on Star Names, April 4, 2022 (CC BY).
https://www.iau.org/public/themes/naming_stars/
Geometric directions at a rounded atlas pin. The scan figure and the model
are different quantities. Keep unrounded values when calculating the gap.
"""
import argparse
import csv
import hashlib
import json
import math
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import subprocess
import tempfile
from urllib.request import urlopen

SKY = 'https://raw.githubusercontent.com/jsdyer/skygeometry/35288e0948f1f08219c1a97604d626ac15a36524/web/'
ATLAS = 'https://raw.githubusercontent.com/jsdyer/observatoryatlas/0a335e51206f93791dc2c760b4e0d4f50ea3d73d/web/'
REPORT = 'https://media.lib.unb.ca/225/img/Brydone_Jack_to_Stevenson_14Oct_1874_'
EDITION = {
    'stars.mjs': 'ca3124cf64386c8ea257279c9786ea0af07e2dc7479909be8c63fc083309e47a',
    'model.mjs': '6f5730fb920e82e18b4174f959c7b47689d301500d8b7618692ced57c6e641b5',
    'local-time.mjs': 'bf3c6f81146d479850a51bf020c9d5cb2e6df000813cc9f165086d6ff1125e23',
    'config.mjs': '410d473e6f2f9be5e98dccd006fcd33a7a8125cdd165d9b7e0f47f6a76897ac2',
    'vendor/astronomy.mjs': '068f1445ed0c636c94818fe6d20d7d125120e605e0bab9fc4675c3d531be5ad7',
    'sites.json': '80801497628e6d1590f5a5bcc038487469a9f1f75840683402ad15c757e27fdf',
}
SCANS = {
    '01.jpg': '2a0d3c7768a3206306342c8138d01681852618e02b3118d24a90009b99c6dcf4',
    '02.jpg': '2bc89f1cacc34813faab08ab2df7a1f9863d25873034ec07d8a596c90a5545f6',
}
D = 2 + 57/60 + 8/3600  # Jack, page 2, D. N 2° 57′ 8″ W.
SCRIPT = """
import { equatorialToHorizontal } from './model.mjs';
import { stars } from './stars.mjs';
import { readFileSync } from 'node:fs';
const {lat:latitude,lon:longitude} = JSON.parse(readFileSync('sites.json','utf8')).sites.find(s=>s.id==='unb');
const [,degrees,dec] = stars.find(s=>s[0]==='Polaris');
const ra = degrees/15;
const rows = [];
for (const y of [...Array.from({length:123},(_,i)=>1852+i),2026]) {
    let best = {west:-Infinity};
    for (let m=0; m<1440; ++m) {
        const date = new Date(Date.UTC(y,9,15,0,m));
        const r = equatorialToHorizontal({latitude,longitude,date,ra,dec});
        const west = r.azimuth>180 ? 360-r.azimuth : -r.azimuth;
        if (west>best.west) best = {west,dec:r.decOfDate,utc:date.toISOString().slice(0,16)+'Z'};
    }
    rows.push(best);
}
console.log(JSON.stringify({latitude,longitude,degrees,dec,rows}));
"""


def fetch(url, digest):
    with urlopen(url, timeout=65) as f:
        data = f.read()
    if hashlib.sha256(data).hexdigest() != digest:
        raise ValueError('Check source edition: ' + url)
    return data


def limit(declination, latitude):
    # At greatest elongation, sin(azimuth from north) = cos(dec) / cos(lat).
    return math.degrees(math.asin(math.cos(math.radians(declination))/math.cos(math.radians(latitude))))


def independent(sky, year, lat):
    import erfa
    a, b = erfa.cal2jd(year,10,15)
    matrix = erfa.pnm06a(a,b+0.5)
    v = erfa.s2c(math.radians(sky['degrees']),math.radians(sky['dec']))
    return limit(math.degrees(erfa.c2s(matrix @ v)[1]), lat)


def all_days(sky):
    # A daily second check suppresses the choice of October 15. This tests
    # unconstrained elongation at noon declinations, irrespective of light.
    import erfa
    import numpy as np
    start = erfa.cal2jd(1852,1,1)
    stop = erfa.cal2jd(1975,1,1)
    days = np.arange(start[1],stop[1])+0.5
    rotations = erfa.pnm06a(start[0],days)
    v = erfa.s2c(math.radians(sky['degrees']),math.radians(sky['dec']))
    _,dec = erfa.c2s(rotations @ v)
    farthest = limit(np.degrees(dec.min()), sky['latitude'])
    print(len(days),'daily limits, furthest west in degrees',farthest,'minimum gap',D-farthest)
    assert 0.81<D-farthest<0.83
    for latitude in (45.85,46.05):
        assert D-limit(np.degrees(dec.min()),latitude)>0.8


def main():
    args = argparse.ArgumentParser(description=__doc__)
    args.add_argument('--erfa', action='store_true')
    args.add_argument('--scans', action='store_true')
    flags = args.parse_args()
    with tempfile.TemporaryDirectory() as folder:
        def load(name):
            base = ATLAS if name=='sites.json' else SKY
            p = Path(folder,name)
            p.parent.mkdir(parents=True,exist_ok=True)
            p.write_bytes(fetch(base+name,EDITION[name]))
        with ThreadPoolExecutor(4) as pool:
            list(pool.map(load, EDITION))
        sky = json.loads(subprocess.check_output(['node','--input-type=module','-e',SCRIPT], cwd=folder))
    if flags.scans:
        for name, digest in SCANS.items():
            fetch(REPORT+name, digest)
    assert [sky[k] for k in ('latitude','longitude','degrees','dec')]==[45.95,-66.64,37.954561,89.264109]
    rows = sky['rows']
    assert [int(r['utc'][:4]) for r in rows] == [*range(1852,1975),2026]
    diff = []
    with open('polaris.csv','w',encoding='utf-8',newline='') as f:
        writer = csv.writer(f,lineterminator='\n')
        writer.writerow(['sample_utc','declination_deg','west_of_north_deg','object_d_west_deg','gap_deg'])
        for r in rows:
            year = int(r['utc'][:4])
            west = r['west']
            assert abs(limit(r['dec'],sky['latitude'])-west)<0.0001
            if flags.erfa:
                diff.append(abs(independent(sky,year,sky['latitude'])-west))
            writer.writerow([r['utc'],*(f'{x:.6f}' for x in (r['dec'],west,D,D-west))])
            if year in (1852,1874,1974,2026):
                print(r['utc'], f'{west:.4f}° W, gap {D-west:.4f}°')
    assert max(rows,key=lambda r:r['west'])['utc'].startswith('1852')
    assert all(r['west']<D for r in rows)
    if diff:
        print('Maximum ERFA noon vs model difference in degrees',max(diff))
        assert max(diff)<0.001
        all_days(sky)


if __name__=='__main__':
    main()
