"""Reduce the pinned Nova Scotia camping archive to holiday medians and counts."""
from datetime import date
from hashlib import sha256
import json
from pathlib import Path
from urllib.request import urlopen
import subprocess

REV = '68d438475f4d76bc3349164af65c29ad948d7ba1'
FILE = 'web/data/weekends.json'
URL = f'https://raw.githubusercontent.com/jsdyer/campcalendar/{REV}/{FILE}'
SHA = 'f5e95d65db2c7c0c2ef629f7a94a58a20c44df07b2ebac55c77963c282a49b42'


def extract(raw):
    if sha256(raw).hexdigest() != SHA:
        raise ValueError('Review the Camp Calendar edition and update the pinned digest')
    data = json.loads(raw)
    groups = {}
    for r in data['rows']:
        if r['park'] == 'All parks':
            continue
        monday = date.fromisoformat(r['monday'])
        assert monday.weekday() == 0 and monday.day <= 7
        assert r['name'] == {8: 'Natal Day', 9: 'Labour Day'}[monday.month]
        assert r['equipment'] in ('Tent', 'RV', 'all')
        group = groups.setdefault(monday.isoformat() + '/' + r['equipment'], {})
        h = r['holiday']
        if (r['park'] in group or h['n'] < 5 or not 0 <= h['low'] <= h['days'] <= h['high']
                or not all(type(h[k]) is int for k in ('days','n'))):
            raise ValueError('Duplicate park or invalid median or count')
        group[r['park']] = [h['n'], h['days']]
    return dict(edition=REV, input=URL, retrieved=data['retrieved'], source=data['source'],
                groups={k:v for k,v in sorted(groups.items()) if len(v) > 1})


if __name__ == '__main__':
    import argparse
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--checkout', type=Path)
    p.add_argument('--check', action='store_true')
    args = p.parse_args()
    if args.checkout:
        raw = subprocess.check_output(['git','-C',args.checkout,'show',f'{REV}:{FILE}'])
    else:
        with urlopen(URL, timeout=50) as response:
            raw = response.read()
    target = Path(__file__).resolve().parents[1]/'experiences/camping.json'
    text = json.dumps(extract(raw), ensure_ascii=False, separators=(',', ':')) + '\n'
    if args.check:
        if target.read_text() != text:
            raise SystemExit('Camping exhibit needs a refresh')
    else:
        target.write_text(text)
