"""Reproduce the Healey Falls comparison. By Jeffrey Dyer.

Python 3.10+, standard library. Run in an empty working folder with network access.
python3 healey-falls.py            # pinned CoolCode inputs, check arithmetic
python3 healey-falls.py --live     # also verify Parks Canada, OCUL and both map files (~55 MB)
Map readings are hand transcriptions. Verify them by eye on the two original scans.
The optional hashes check the editions. Map coordinates below are pixels from the upper left.

Canada, Department of National Defence. Campbellford, Ontario, 1:63,360, 031C05.
Surveyed 1931, published 1933, reprinted 1941. Public domain. Digitized by the
Ontario Council of University Libraries. https://ocul.on.ca/topomaps/faq/
Station facts from Parks Canada, Trent–Severn Waterway data chart and station pages.
"""
import argparse
from concurrent.futures import ThreadPoolExecutor
import csv
from decimal import Decimal as D
from hashlib import sha256
from html import unescape
import json
import re
from urllib.request import Request, urlopen

RAW = 'https://raw.githubusercontent.com/jsdyer/'
ROUTE = RAW+'lockprofile/0d973a45e5fe2645040cf1c3213720158d3e6f79/web/data/route.json'
INDEX = RAW+'mapeditions/b1e490a293c0d3431242dedd203dd31cf3ce8c2b/web/catalogue.json'
SCANS = {
    '1933': ('19b853e9f387352818fc761283bf9fe8c5d22bf30687af46d2226f4202879239',
             4345,3643,3680,3311,527,603,'Published'),
    '1941': ('3cef7fb504a5c3adcd2a8d08dbeb9f347411bc65bf7a850134ded94f69828d24',
             4327,3504,3660,3172,527,603,'Reprinted')
}
# Route chart feet and station page (metres, feet), as read on 21 December 2026.
LIFTS = {'11-12':('48','14.6','48'), '13':('23','7','23'), '14':('25','7.6','25'),
         '15':('21.8','6.6','22'), '16-17':('54','8.2','54')}


def get(url, digest=None):
    req = Request(url, headers={'User-Agent':'CoolCode-Field-Notes/1.0 (+https://coolcode.ca/)'})
    with urlopen(req,timeout=90) as res:
        data = res.read()
    if digest and sha256(data).hexdigest()!=digest:
        raise ValueError('Source edition changed at '+url)
    return data


def plain(html):
    return ' '.join(unescape(re.sub(r'<[^>]+>', ' ', html)).split())


def write(name, fields, rows):
    with open(name, 'w', encoding='utf-8', newline='') as stream:
        out = csv.writer(stream, lineterminator='\n')
        out.writerow(fields.split())
        out.writerows(rows)


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--live', action='store_true')
    live = ap.parse_args().live
    route = json.loads(get(ROUTE,'05c79ef8313513f787fd0aea61064fa2b5faab8386e9141eaf87c44741559c66'))
    maps = json.loads(get(INDEX,'f74a7d97ebe660dae890810764375b6b39f85eb67fde17e4cdcf94ed442f2813'))
    stations = [s for s in route['stops'] if s['id'] in LIFTS]
    editions = [r for r in maps['records'] if r['sheet']=='031C05']
    assert [s['id'] for s in stations]==list(LIFTS)
    assert [r['year'] for r in editions]==list(SCANS)
    if live:
        with ThreadPoolExecutor(5) as pool:
            urls = [route['source'], maps['source']]+[s['source'] for s in stations]
            pages = dict(zip(urls, pool.map(get, urls)))
        chart = re.findall(r'<tr\b[^>]*>(.*?)</tr>',pages[route['source']].decode(),flags=re.I|re.S)
        catalogue = json.loads(pages[maps['source']])

    points = []
    for item in editions:
        year,code = item['year'],item['id']
        assert item['name']=='Campbellford' and item['scale']==63360
        url = maps['scans']+code+'.jpg'
        digest,x1,y1,x2,y2,low,high,note = SCANS[year]
        assert high-low==76
        if live:
            entry, = [e for e in catalogue if e['fullname']==code]
            assert (entry['title'], entry['sheet'],entry['year'])==('Campbellford','031C05',year)
            get(url,digest)
        points.append([code,year,note,1931,low,x1,y1,high,x2,y2,high-low,url])
    rows = []
    for s in stations:
        feet,detail_m,detail_ft = LIFTS[s['id']]
        label = 'Lock #'+s['number']+', '+s['name']
        if live:
            row, = [r for r in chart if label in plain(r)]
            cells = [plain(c) for c in re.findall(r'<td\b[^>]*>(.*?)</td>',row,flags=re.S|re.I)]
            assert cells[4]==f"{s['lift']:g} ({feet})", (label,cells)
            page = plain(pages[s['source']].decode())
            assert f'Average lift : {detail_m} m ({detail_ft} ft)' in page, label
        rows.append([label,s['kind'],s['lift'],feet,detail_m,detail_ft,s['source'],route['source']])
    ranney, town, crowe, lower, flight = [D(str(row[2])) for row in rows]
    assert town+crowe==ranney==D('14.6')
    assert D(rows[0][3])==D(rows[1][3])+D(rows[2][3])==48
    assert lower+flight==D('23.1')
    assert round((lower+flight)/D('0.3048'),1)==D('75.8')
    assert D(rows[3][3])+D(rows[4][3])==D('75.8')
    assert round(D(rows[4][4])/D('0.3048'),1)==D('26.9')
    print('Healey Falls: map 76 ft, chart 75.8 ft. Ranney Falls and the next two stations: 48 ft each way.')
    write('campbellford-locks.csv','station kind chart_lift_m chart_lift_ft station_page_m station_page_ft station_url chart_url',rows)
    write('healey-map.csv','scan_id print_year imprint survey_year dorrie_ft dorrie_x_px dorrie_y_px mccann_ft mccann_x_px mccann_y_px difference_ft scan_url',points)


if __name__=='__main__':
    main()
