"""Recheck the Lake St. Lawrence comparison with Python 3.9+.

Run python3 lost_villages.py [directory-containing-the-snapshots].
Reads only public CoolCode data files. On new editions review changes before
reusing the counts. No personnel names are emitted.
"""
from collections import Counter
from datetime import date
from gzip import decompress
from hashlib import sha256
import json
from pathlib import Path
import sys
from urllib.request import urlopen

CGN = 'https://coolcode.ca/namesforget/data/'
LAC = 'https://coolcode.ca/postmarkplaces/archive/data/'
FLOOD = date(1958, 7, 1)
DECISION = date(1956, 12, 6)
# Six villages as defined by https://lostvillages.ca/history/.
# See BNA Topics, vol. 66(4), 2009, Corrections 2 for the LAC title variants.
OFFICES = {
    18323: ("Dickinson’s Landing", "Dickenson's Landing"),
    5535: ("Moulinette", "Moulinette"),
    11694: ("Farran’s Point", "Farran's Point"),
    12125: ("Aultsville", "Aultsville"),
    13300: ("Wales", "Wales"),
    3347: ("Mille Roches", "Mills Roches"),
    21000: ("Ingleside", "Ingleside"),
    5038: ("Long Sault", "Long Sault")
}
OPENINGS = {21000, 5038}

def load(url, name, checksum=None):
    if len(sys.argv) > 1:
        filename = 'names-manifest.json' if url == CGN and name == 'manifest.json' else name
        raw = (Path(sys.argv[1]) / filename).read_bytes()
    else:
        with urlopen(url + name, timeout=60) as f:
            raw = f.read()
    if checksum and sha256(raw).hexdigest() != checksum:
        raise ValueError(f'Check revised file {name}')
    return json.loads(decompress(raw) if raw.startswith(b'\x1f\x8b') else raw)

def main():
    places = load(CGN, 'manifest.json')
    ontario = next(g for g in places['groups'] if g['id'] == 'on')
    names = [r for p in ontario['shards'] for r in load(CGN, p)]
    if len(names) != ontario['count'] or len(set(n[2] for n in names)) != len(names):
        raise ValueError('Check Ontario coverage or duplicate CGNDB keys')
    same_day = [n for n in names if n[4] == DECISION.isoformat()]
    local = [n for n in same_day if 'Stormont' in n[1].split(', ')]
    islands = {n[0].removesuffix(' Island'):n[2] for n in local if n[3] == 'Island'}
    counts = [len(names),len(same_day),sum(n[3]=='Island' for n in same_day),len(local),len(islands)]
    if counts != [58311,211,25,17,16] or Counter(n[3] for n in local) != {'Island':16,'Suburban Community':1}:
        raise ValueError(f'Review revised geographical data {counts}')
    matches = {n[0]:n[2] for n in local if n[3]=='Suburban Community'}
    matches.update({k:v for k,v in islands.items() if k in {o[0] for i,o in OFFICES.items() if i not in OPENINGS}})
    if matches != {'Ingleside':'FBQEU','Moulinette':'FCEWI','Wales':'FDARP','Mille Roches':'FDUEJ'}:
        raise ValueError('Review revised name matches')
    manifest = load(LAC,'manifest.json')
    def read(part, i):
        key = f'{part}-{i}.json'
        return load(LAC,key,manifest['assets'][key])
    offices = {o[0]:o for i in range(manifest['officeFiles']) for o in read('offices',i)}
    if len(offices) != manifest['tables']['PostOffice(Main)']:
        raise ValueError('Postal record count mismatch')
    staff = {s[0]:s for i in [3,4] for s in read('people',i) if s[0] in {5577,22921}}
    events = []
    dates = {}
    for key, (village, title) in OFFICES.items():
        record = offices[key]
        if record[1:4] != [title,'ON',['Stormont']]:
            raise ValueError(f'Check record {key}')
        when = date.fromisoformat(record[5][-1][0 if key in OPENINGS else 1])
        dates[key] = when
        events.append(dict(community=village,archive_title=title,office_id=key,
            event='opening' if key in OPENINGS else 'closing',date=str(when),
            days_before_flood=(FLOOD-when).days,matching_decision=matches.get(village),
            days_after_decision=(when-DECISION).days if village in matches else None))
    if any((dates[b]-dates[a]).days!=1 for a,b in [(13300,21000),(3347,5038)]):
        raise ValueError('Recheck next-day pairs')
    for person,office,days in [(5577,18323,13),(22921,13300,4)]:
        if staff[person][1]!=office or (dates[office]-date.fromisoformat(staff[person][4])).days!=days:
            raise ValueError('Recheck staff and office dates')
    print(json.dumps(dict(cgn_edition=places['sources'][0]['updated'],lac_delivery=manifest['delivered'],
        decision=str(DECISION),flood=str(FLOOD),interval=(FLOOD-DECISION).days,ontario=counts[0],
        ontario_on_date=counts[1],ontario_islands_on_date=counts[2],stormont_on_date=counts[3],
        stormont_islands_on_date=counts[4],local_names=sorted((n[0],n[2]) for n in local),
        events=sorted(events,key=lambda x:x['date'])),ensure_ascii=False,indent=2))

if __name__=='__main__':
    main()
