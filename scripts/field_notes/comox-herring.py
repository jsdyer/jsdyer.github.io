"""Rebuild the Comox herring CSVs in an empty folder. By Jeffrey Dyer.

Python 3.10+, standard library and internet. Add --sources to check DFO's
English CSV, dictionary, and the 42 MB Canadian Sailing Directions (PAC 201,
PDF p. 257, paragraph 248). Confirm the text by eye before republishing.
Live BC names and Project Watershed map lines can change. Review differences.

Contains information licensed under the Open Government Licence – Canada.
BC Geographical Names Office, Province of British Columbia. Original survey
map and first observations by Comox Valley Project Watershed Society.
The calculations compare reference points and lines, not individual events.
"""
import csv
import gzip
import io
import json
import math
import re
import sys
import xml.etree.ElementTree as ET
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from datetime import date
from hashlib import sha256
from html import unescape
from urllib.request import Request, urlopen

RAW = ('https://raw.githubusercontent.com/jsdyer/herringshore/'
       '2d2de0426a9b426403075d4b88d82018b1e15f93/data/source.csv.gz')
DFO = ('https://api-proxy.edh-cde.dfo-mpo.gc.ca/catalogue/records/'
       'd892511c-d851-4f85-a0ec-708bc05d2810/attachments/')
PAC = 'https://waves-vagues.dfo-mpo.gc.ca/library-bibliotheque/chs-shc-PAC201-eng-202507-41296709.pdf'
GUIDE = 'https://projectwatershed.ca/2026/02/11/herring-spawn-monitoring-guide/'
REPORT = 'https://projectwatershed.ca/2026/04/13/first-herring-spawn-monitoring-season/'
MAP_ID = '1kdO8TPcMhMkPiL2sloAzOarX81H4al0'
BC = 'https://apps.gov.bc.ca/pub/bcgnws/names/'
# Date and observation type transcribed from the April 13 report.
SITES = {'Point Holmes': ('814', '2026-03-03', 'wrack-line eggs', 510),
         'Kye Bay': ('815', '2026-03-03', 'milt', 528),
         'Little River Road': ('1854', '2026-03-07', 'eggs', 16)}


def fetch(url):
    req = Request(url, headers={'User-Agent': 'CoolCode-Field-Notes/1.0 (+https://coolcode.ca/)'})
    with urlopen(req, timeout=65) as response:
        return response.read()


def save(filename, header, rows):
    with open(filename, 'w', encoding='utf-8', newline='') as out:
        writer = csv.writer(out, lineterminator='\n')
        writer.writerow(header.split())
        writer.writerows(rows)


def to_line(point, line):
    # Local equirectangular projection at each DFO point. Clamp the
    # perpendicular projection to each segment, then retain the minimum.
    lon, lat = point
    scale = math.pi * 6371000 / 180
    points = [((x-lon)*scale*math.cos(math.radians(lat)), (y-lat)*scale) for x,y in line]
    gaps = []
    for (x,y),(u,v) in zip(points, points[1:]):
        dx, dy = u-x, v-y
        if dx or dy:
            t = max(0, min(1, -(x*dx+y*dy)/(dx**2+dy**2)))
            gaps.append(math.hypot(x+t*dx, y+t*dy))
    return min(gaps)


def to_name(a, b):
    x, y, u, v = map(math.radians, (*a,*b))
    h = math.sin((y-v)/2)**2 + math.cos(y)*math.cos(v)*math.sin((x-u)/2)**2
    return 2 * 6371000 * math.asin(math.sqrt(h))


def bc_record(key):
    record = json.loads(fetch(BC+str(key)+'.json?outputSRS=4326'))['feature']
    p = record['properties']
    assert p['isOfficial'] == 1 and p['uri'].endswith('/'+str(key))
    return p['name'], p['featureType'], record['geometry']['coordinates'][:2]


def project():
    assert MAP_ID in fetch(GUIDE).decode()
    text = ' '.join(unescape(re.sub('<[^>]+>', ' ', fetch(REPORT).decode())).split())
    assert re.search(r'March 3rd.{0,80}wrack line at Point Holmes.{0,110}milt.{0,30}Kye Bay', text)
    assert re.search(r'March 7th.{0,20}Eggs at Little River Road', text)
    assert '40 of 50 surveys' in text
    raw = fetch('https://www.google.com/maps/d/kml?mid='+MAP_ID+'&forcekml=1')
    ns = '{http://www.opengis.net/kml/2.2}'
    lines = {}
    for item in ET.fromstring(raw).iter(ns+'Placemark'):
        name = item.findtext(ns+'name').removesuffix(' Herring Transect')
        coords = item.findtext('.//'+ns+'coordinates').split()
        lines[name] = [tuple(map(float,p.split(',')[:2])) for p in coords]
    assert lines.keys() == SITES.keys()
    return lines


def main():
    raw = gzip.decompress(fetch(RAW))
    assert sha256(raw).hexdigest() == 'ae75208fc0ec923a98ac5227b394b3a256cdeb7293e8ebe48002ea686f99d263'
    if '--sources' in sys.argv:
        assert raw == fetch(DFO+'Pacific_herring_spawn_index_data_2026_EN.csv')
        dictionary = fetch(DFO+'Data_dictionary_EN_FR_Pacific_herring_SID.docx')
        assert sha256(dictionary).hexdigest() == 'a8ae1acd2ef92a381047c9721d31f290f46d205bf70d59149ee015e83ec3ac04'
        assert sha256(fetch(PAC)).hexdigest() == 'f424f461022752d42fd32e4ee793c347a512eb21e424eb95903172079efc3995'
    data = list(csv.DictReader(io.StringIO(raw.decode())))
    assert len(data) == 31460
    pins, names, starts = {}, {}, defaultdict(lambda: defaultdict(list))
    for row in data:
        if row['Region'] != 'SoG':
            continue
        code = row['LocationCode']
        assert names.setdefault(code, row['LocationName']) == row['LocationName']
        if row['Longitude'] != 'NA' and row['Latitude'] != 'NA':
            xy = (float(row['Longitude']), float(row['Latitude']))
            assert pins.setdefault(code, xy) == xy
        if row['StartDate'] != 'NA':
            starts[code][int(row['Year'])].append(date.fromisoformat(row['StartDate']))
    assert (len(names),len(pins)) == (323,318)
    lines, comparisons = project(), []
    for site, (code,day,evidence,expected) in SITES.items():
        gap, nearest = min((to_line(pin, lines[site]),k) for k,pin in pins.items())
        assert (nearest,round(gap)) == (code,expected)
        first, = starts[code][2026]
        offset = (date.fromisoformat(day)-first).days
        comparisons.append([site,day,evidence,code,names[code],first,offset,round(gap)])
    assert [r[-2] for r in comparisons] == [-2,0,2]
    codes = ['814','815','1854']
    shared = set.intersection(*(set(starts[k]) for k in codes))
    seasons = []
    for year in sorted(shared):
        firsts = [min(starts[k][year]) for k in codes]
        seasons.append([year,*firsts,(max(firsts)-min(firsts)).days])
    assert len(seasons) == 18
    assert [r[0] for r in seasons if r[-1] == 0] == [2002,2015,2020,2021]
    assert max((r[-1],r[0]) for r in seasons) == (14,2012)
    # BC Place Names Explorer's exact record endpoint and spherical distance.
    pairs = [(1854,40688),(1854,2511),(1854,40689),(1854,2510),(814,13132),(815,7286),(814,27469)]
    points = []
    with ThreadPoolExecutor(4) as pool:
        records = pool.map(bc_record,[key for _,key in pairs])
        for (code,key),(name,kind,pt) in zip(pairs,records):
            metres = to_name(pins[str(code)],pt)
            points.append([code,key,name,kind,round(metres,1),BC+str(key)+'.html'])
    assert [round(r[4]) for r in points] == [48,339,655,1205,0,0,241147]
    save('comox-march.csv', 'walk first_sign_date sign dfo_code dfo_label dfo_start sign_minus_start_days point_to_line_m', comparisons)
    save('comox-seasons.csv','season cape_lazo_814 kye_bay_815 little_rvr_1854 spread_days',seasons)
    save('comox-names.csv','dfo_code bc_id bc_name feature_type point_to_point_m bc_record',points)
    print(len(pins), 'DFO points,',len(comparisons),'walks,',len(seasons),'shared seasons,',len(points),'BC comparisons')


if __name__ == '__main__':
    main()
