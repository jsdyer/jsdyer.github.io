"""Rebuild the three CSVs in an empty working folder with Python 3.10+.

Run python3 anne-murray.py. Add --sources for the CRTC edition, two Deezer
catalogue lookups, and LAC checksums of the six Adult/Country and one Top
Singles scans used plus the neighbouring country issue. Those chart ranks
and catalogue numbers are manual transcriptions. Inspect the scans when
reviewing. A matching hash verifies a file, not the transcriber's reading.

Credits: chart index adapted from Wikipedia contributors (Canadian annual lists,
https://en.wikipedia.org/wiki/List_of_number-one_singles_in_Canada) and RPMD
by cdrini (https://github.com/cdrini/rpmd) via Chart Time Machine. The index
adaptation in matched-credits.csv is shared under CC BY-SA 4.0
(https://creativecommons.org/licenses/by-sa/4.0/). RPM chart facts read at
Library and Archives Canada. Contains information licensed under the Open
Government Licence – Canada (https://open.canada.ca/en/open-government-licence-canada).
CRTC, Canadian Music Database, 22 October 2026, English CSV.
"""
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from datetime import date
from hashlib import sha256
from pathlib import Path
from unicodedata import normalize
from urllib.request import Request, urlopen
import csv
import gzip
import io
import json
import sys

RAW = 'https://raw.githubusercontent.com/jsdyer/'
CHARTS = RAW + 'charttimemachine/6d24f1625f5ffb561e862d699016ee2f0cb520b5/web/data/charts.json'
CANCON = RAW + 'cancon-atlas/7de110f6eef326440cc72a1949bad2702dc534c3/web/data/recordings.json.gz'
SOURCE = 'https://open.canada.ca/data/dataset/086cf10b-d8d3-4c11-8bc2-60b4769d50db/resource/d90698db-7d32-42ef-a11b-d049cada8fe4/download/crtc-canadian-music-selections-database_2026-10-22.csv'
LAC = 'https://recherche-collection-search.bac-lac.gc.ca/eng/home/record?IdNumber={}&app=rpm'
# Issue, chart, rank this week, printed rank last week, LAC ID, ecopy suffix, SHA-256.
ADULT = 'Adult Oriented Playlist'
COUNTRY = 'Country 75 Singles'
CHART_ROWS = [
    ('1979-02-24', ADULT, 1, 8, 30, '0112',
     '6756b57c9dd374ba338b89b0b8a31cad1a2c5e213e97521e916940da5c54f4a6'),
    ('1979-03-03', ADULT, 1, 1, 20, '0104',
     '2c1c84e45c958d6a20d9d50e293bca330e656e58abc7702a307f1d87c1f765fe'),
    ('1979-03-10', ADULT, 1, 1, 42, '0122',
     '4b62158f0c14e6e7854d4898f11a09e2d71421e251b8bf0eeaabcf49a5172bda'),
    ('1979-03-17', ADULT, 1, 1, 3370, '4525',
     '8d81e64efcdfa7e5ecf67382c324c88b238934c6937d719610e69d56f43b9519'),
    ('1979-03-24', COUNTRY, 2, 10, 282, '0133a',
     'e4398058b0686c8150b824f08ca738cbc0befe3d6cc8bc77bdac0d0e9dc67b4f'),
    ('1979-03-31', COUNTRY, 1, 10, 3371, '4526a',
     '3d0765a92fba8142b251aad24aec504924db27d04c7fc81ff4d988ad1cb49c0f'),
    ('1979-04-07', COUNTRY, 1, 1, 3298, '4517a',
     '9eb6b8d30fad9156b59f88d58fa4d31ec460a1c71d7462ad898769516365169b'),
    ('1979-04-21', '100 Singles', 1, 2, 2708, '4753a',
     '22b87d52741e5b1f8283c5aa9bd09d9fc99be544ec62a28e9544ccaf8d87de1d'),
]


def fetch(url, digest=None):
    with urlopen(Request(url, headers={'User-Agent':'CoolCode music source check'}), timeout=60) as r:
        result = r.read()
    if digest and sha256(result).hexdigest() != digest:
        raise ValueError('File has changed: ' + url)
    return result


def scan(item):
    day, _, _, _, identifier, suffix, digest = item
    manifest = json.loads(fetch('https://digitalmanifest.bac-lac.gc.ca/DigitalManifest/39/' + str(identifier)))
    assert day in manifest['label']['en'][0]
    url = manifest['items'][0]['items'][0]['items'][0]['body']['id']
    assert url.startswith('https://central.bac-lac.gc.ca/') and ('nlc008388.'+suffix+'&') in url
    fetch(url, digest)


def write(name, headers, data):
    with Path(name).open('w', encoding='utf-8', newline='') as f:
        writer = csv.writer(f, lineterminator='\n')
        writer.writerow(headers.split())
        writer.writerows(data)


def key(title, artist):
    return tuple(normalize('NFC', s).strip().lower() for s in (title, artist))


def main():
    charts = json.loads(fetch(CHARTS, 'aaf6701f57c4721a0d6f2166e421cabd77fcac45e8772359762025a09042eb78'))
    table = json.loads(gzip.decompress(fetch(CANCON, '20229bb99ad65cfed4e432048091bf9b3cfe6c5dc57a46ac2f37c9f607296f32')))
    dates, credits, recordings = defaultdict(list), {}, defaultdict(list)
    for day, title, artist, ids in charts:
        label = key(title, artist)
        credits.setdefault(label, (title, artist))
        dates[label].append(day)
    for n, r in enumerate(table, 2):
        recordings[key(*r[:2])].append((n, r))
    matched = []
    for label, days in dates.items():
        if label not in recordings:
            continue
        statuses = [r[2] for _, r in recordings[label]]
        assert set(statuses) <= {'Yes','No'}
        matched.append([*credits[label], days[0], len(days), statuses.count('Yes'), statuses.count('No')])
    assert (len(charts), len(dates), len(table), len(matched)) == (1889, 946, 19687, 34)
    both = [r for r in matched if r[-2] and r[-1]]
    assert len(both) == 5 and {r[1] for r in both} == {'Anne Murray','Alanis Morissette'}
    label = key('I Just Fall in Love Again','Anne Murray')
    assert dates[label] == ['1979-04-21']
    assert any(d == '1979-04-21' and 2708 in ids for d, _, _, ids in charts)
    versions = [[n,*r[:7]] for n,r in recordings[label]]
    assert len(versions) == len({r[5] for r in versions}) == 19
    assert {r[6] for r in versions} == {'1982-09-10'}
    assert [r[0] for r in versions if r[3]=='No'] == [7424]
    assert [(n,r[4],r[6]) for n,r in recordings[label] if n in (7424,7428)] == [
        (7424,'CAE150700120','03:14'), (7428,'CAE157900003','02:51')]
    ranks = [[d,c,t,l,'Capitol 4675-F',i,LAC.format(i)] for d,c,t,l,i,_,_ in CHART_ROWS]
    assert (date.fromisoformat(ranks[-1][0])-date.fromisoformat(ranks[0][0])).days == 56
    assert sum(r[2]==1 for r in ranks)==7
    if '--sources' in sys.argv:
        assert list(csv.reader(io.StringIO(fetch(SOURCE).decode('utf-8-sig'))))[1:] == table
        for code, length, names in [('CAE150700120',192,['Anne Murray','Dusty Springfield']),
                                    ('CAE157900003',167,['Anne Murray'])]:
            track = json.loads(fetch('https://api.deezer.com/track/isrc:' + code))
            assert track['isrc']==code and track['duration']==length
            assert [a['name'] for a in track['contributors']] == names
            assert key(track['title'],track['artist']['name']) == label
        with ThreadPoolExecutor(3) as pool:
            list(pool.map(scan, CHART_ROWS))
        print('Checked CRTC source rows, two identifier lookups and eight archival scans.')
    write('matched-credits.csv', 'title artist first_index_date index_dates crtc_yes crtc_no', matched)
    write('anne-murray.csv', 'crtc_csv_row title artist cancon language isrc release_date duration', versions)
    write('rpm-1979.csv', 'issue chart rank printed_previous_rank catalogue lac_id lac_record', ranks)
    print(len(matched), 'matched credits,', len(both), 'with both statuses,', len(versions), 'Anne Murray rows.')


if __name__ == '__main__':
    main()
