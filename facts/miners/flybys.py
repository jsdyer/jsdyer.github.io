"""Rebuild the flyby quiz offline. Optionally check both pinned Flyby Files inputs."""
import argparse
from datetime import date
from hashlib import sha256
import json
from pathlib import Path
from urllib.parse import urlencode

ROOT = Path(__file__).resolve().parents[1]
INPUT = ROOT / 'inputs/flybys-2026-12-06.json'
OUTPUT = ROOT / 'data/flybys.json'
REV = '92c00539b6ae7980590281d7473a6611ac6b3f5f'
PINS = {'data/edition.json': '05b08eafaf38d1e45ad0460ae0ca2ca2daafd717726eba54df41374f1793c266',
        'accounts.mjs': '8f456b0455af550818e26df59c0d1d9e1c2ee1c809b37c3c46ee689b23fed93c'}
BASE = 'https://coolcode.ca/flybyfiles/'
JPL = 'NASA Jet Propulsion Laboratory'
AU = 149597870.7
RADIUS = 6371


def extract(checkout):
    files = {}
    for name, digest in PINS.items():
        raw = (checkout / 'web' / name).read_bytes()
        if sha256(raw).hexdigest() != digest:
            raise ValueError(f'Review the changed edition of {name}')
        files[name] = raw.decode()
    edition = json.loads(files['data/edition.json'])
    accounts = json.loads(files['accounts.mjs'].strip().removeprefix('export const accounts = ').removesuffix(';'))
    rows = {}
    for row in edition['rows']:
        key = row['name'] + '@' + row['passTime'][:10]
        if key in rows:
            raise ValueError('Duplicate encounter')
        rows[key] = dict(distanceAU=row['distance'])
        if row['name'] in {'2020 QG', '2024 MK', '2020 CD3', '2020 VT4', '2025 TF', '2025 UC11'}:
            rows[key].update(first=row['first'], speedKmS=row['speed'], cad=row['cad'], orbit=row['orbit'])
            if key in accounts:
                rows[key]['account'] = accounts[key]
    if len(rows) != edition['count']:
        raise ValueError('Incomplete encounter list')
    return dict(source='https://github.com/jsdyer/flybyfiles/tree/' + REV + '/web', sha256=PINS,
                publisher=JPL, coverage=edition['coverage'], retrieved=edition['retrieved'], survey=edition['survey'],
                note='All nominal Earth-centre distances for ranking, with extra fields for the examples. '
                     'Pass dates use JPL’s TDB calendar. The first observation in an orbit can predate discovery.',
                reviewed=dict(mkDiscovery='2024-06-16', qgHoursAfter=6, cd3DiscoveryMonth='2020-02',
                              vt4Detection='2020-11-14', note='Transcribed from the linked discovery accounts.'),
                passes=rows)


def link(key):
    return BASE + '?' + urlencode({'pass': key}) + '#pass'


def cell(label, value, url):
    return dict(label=label, value=str(value), url=url)


def mine(data):
    if data['sha256'] != PINS:
        raise ValueError('Wrong snapshot')
    rows, notes = data['passes'], data['reviewed']
    cards = []

    def add(slug, key, title, fact, method, question, answer, others, evidence, publisher=JPL, orbit=False):
        row = rows[key]
        source = row['cad'] if orbit else row['account']['source']
        choices = sorted([answer, *others], key=lambda x: sha256((slug+x).encode()).digest())
        cards.append(dict(id='flybys-'+slug, topic='Asteroid flybys', title=title, fact=fact,
                          method=method, question=question, answer=answer, options=choices,
                          evidence=evidence, record=link(key), publisher=publisher, source=source,
                          snapshot='Flyby Files · JPL records through 5 December 2026, retrieved 6 December 2026. Orbit estimates can change.',
                          input='https://coolcode.ca/facts/inputs/'+INPUT.name))

    mk = '2024 MK@2024-06-29'
    discovery = notes['mkDiscovery']
    days = (date.fromisoformat(mk.split('@')[1])-date.fromisoformat(discovery)).days
    add('old-image', mk, 'Did astronomers have a decade of warning?',
        f'The orbit of asteroid 2024 MK includes a measurement from {rows[mk]["first"][:4]}. Astronomers discovered it just {days} days before its June 2024 flyby.',
        'Subtract the discovery date in the JPL account from the pass date. Astronomers can use older images to refine an orbit after discovery.',
        'How long before its June 2024 flyby did astronomers discover 2024 MK?', f'{days} days',
        ['10 years', '13 months', 'The same day'],
        [cell('Earliest measurement', rows[mk]['first'], rows[mk]['orbit']),
         cell('Discovery', discovery, rows[mk]['account']['source']), cell('Closest approach', mk.split('@')[1], link(mk))])

    qg = '2020 QG@2020-08-16'
    hours = notes['qgHoursAfter']
    add('same-day', qg, 'Which came first on the same day?',
        f'Astronomers first caught asteroid 2020 QG on camera about {hours} hours after its closest pass. Both events fell on 16 August 2020.',
        'The two dates match in the orbit record. JPL describes when the camera took the discovery image and says the asteroid was already moving away.',
        'When did the camera capture the discovery image of asteroid 2020 QG relative to closest approach?',
        f'About {hours} hours after', ['About 6 hours before', 'At closest approach', 'Two days after'],
        [cell('Pass date', qg.split('@')[1], link(qg)), cell('First measurement', rows[qg]['first'], rows[qg]['orbit']),
         cell('Discovery image', f'About {hours} hours later', rows[qg]['account']['source'])])

    closest = min(rows, key=lambda key: rows[key]['distanceAU'])
    if closest != '2025 UC11@2025-10-30':
        raise ValueError('Review the closest pass')
    centre = rows[closest]['distanceAU']*AU
    height = f'{centre-RADIUS:,.0f} km'
    add('height', closest, f'How close is {centre:,.0f} km from Earth’s centre?',
        f'Asteroid 2025 UC11 passed roughly {height} above Earth in October 2025. It came closest among the {len(rows)} passes in the December 2026 Flyby Files edition.',
        'Rank the saved passes by nominal distance. Multiply astronomical units by 149,597,870.7 km and subtract Earth’s mean radius. Earth’s shape and orbit uncertainty make this height approximate.',
        'Using a spherical Earth, about how high above the surface did 2025 UC11 pass in October 2025?',
        height, ['6,599 km', '6,371 km', '12,970 km'],
        [cell('Distance from centre', f'{centre:,.0f} km', rows[closest]['cad']),
         cell('Mean Earth radius used', f'{RADIUS:,} km', link(closest)), cell('Approximate height', height, link(closest))], orbit=True)

    pair = sorted(k for k in rows if k.startswith('2020 CD3@'))
    if len(pair) != 2 or any(rows[k]['account']['timing'] != 'After' for k in pair):
        raise ValueError('Review the temporary moon encounters')
    add('moon', pair[1], 'Can a temporary moon slip past twice before discovery?',
        'The temporary moon 2020 CD3 passed Earth in May 2018 and April 2019. Catalina Sky Survey astronomers discovered it in February 2020.',
        'Match the two passes by asteroid designation. The Catalina account dates the discovery. The two rows describe the same object on different dates.',
        'How many passes by the temporary moon 2020 CD3 does the December 2026 Flyby Files edition list before its discovery?',
        str(len(pair)), ['0', '1', '4'],
        [cell('Earlier pass', pair[0].split('@')[1], link(pair[0])), cell('Later pass', pair[1].split('@')[1], link(pair[1])),
         cell('Discovery month', notes['cd3DiscoveryMonth'], rows[pair[1]]['account']['source'])], 'Catalina Sky Survey, University of Arizona')

    vt = '2020 VT4@2020-11-13'
    add('pacific', vt, 'Where was the asteroid the day before anyone spotted it?',
        'Asteroid 2020 VT4 swept over the South Pacific on 13 November 2020. The next day a telescope in Hawaii spotted it moving away.',
        'ESA identifies the Pacific location and dates the first detection. Comparing calendar dates alone cannot give an elapsed time in hours.',
        'Which ocean did asteroid 2020 VT4 pass over at closest approach, the day before its discovery?',
        'South Pacific', ['North Atlantic', 'Indian', 'Arctic'],
        [cell('Closest pass', vt.split('@')[1], link(vt)), cell('Detection in Hawaii', notes['vt4Detection'], rows[vt]['account']['source'])],
        'European Space Agency')

    tf = '2025 TF@2025-10-01'
    speed = rows[tf]['speedKmS']
    minute = f'{speed*60:,.0f} km'
    add('minute', tf, 'How far could an asteroid travel in a minute?',
        f'At its speed relative to Earth during closest approach on 1 October 2025, asteroid 2025 TF would cover about {minute} in one minute.',
        'Multiply JPL’s unrounded relative speed in kilometres per second by 60. This comparison holds speed constant for a minute. It describes distance along the path, separate from height above Earth.',
        'At its October 2025 closest approach speed relative to Earth, roughly how far would 2025 TF travel in 60 seconds?',
        minute, ['21 km', '125 km', '12,526 km'],
        [cell('Relative speed', f'{speed:.3f} km/s', rows[tf]['cad']), cell('One minute at that speed', minute, link(tf))], orbit=True)
    return cards


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--checkout', type=Path, help='Pinned Flyby Files repository')
    parser.add_argument('--check', action='store_true')
    args = parser.parse_args()
    data = extract(args.checkout) if args.checkout else json.loads(INPUT.read_text())
    for path, value in [(INPUT, data), (OUTPUT, mine(data))]:
        text = json.dumps(value, ensure_ascii=False, indent=2)+'\n'
        if args.check:
            if path.read_text() != text:
                raise SystemExit(f'Review {path}')
        else:
            path.write_text(text)
