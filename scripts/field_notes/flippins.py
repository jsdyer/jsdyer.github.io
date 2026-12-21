"""Recreate the Fredericton floor quiz. By Jeffrey Dyer.

Use Python 3.10+ in an empty directory. No packages. Run flippins.py for the
dated transcription or flippins.py --live to check it against both CoolCode
editions, MAME 0.278, two Atari scans (~8 MB) and the Flippins games list.
A changed list is a cue for review. Scan hashes verify the printing only.
Check each part number visually at the indicated PDF page before revising.
Dates are catalogue labels. No serial numbers or fitted hardware are inferred.
"""
import argparse
import csv
import hashlib
from html.parser import HTMLParser
from itertools import combinations
import json
import re
from urllib.request import Request, urlopen

FLIPPINS = 'https://www.flippins.ca/games'
RAW = 'https://raw.githubusercontent.com/'
PIN = RAW + 'jsdyer/pinballyears/cdb6b8eda17ae633cc684ff40c69fdccd7be9522/web/collection.mjs'
ARCADE = RAW + 'jsdyer/arcadechronicle/d0aed610e2e3175d70468d088bc779175b3b2811/web/config.mjs'
MAME = RAW + 'mamedev/mame/mame0278/src/mame/atari/centiped.cpp'
# Flippins, Pinball Machines, 2026-12-21. CoolCode selects three of these six.
PINS = [
    ('Black Knight', 'Williams', 1980), ('Hotdoggin’', 'Bally', 1980),
    ('Black Hole', 'Gottlieb', 1981), ('Eight Ball Deluxe', 'Bally', 1981),
    ('Flash Gordon', 'Bally', 1981), ('Centaur II', 'Bally', 1983),
]
SELECTED = ['Black Knight', 'Eight Ball Deluxe', 'Centaur II']
TRACKBALLS = [('Centipede', 'Atari', 1980), ('Millipede', 'Atari', 1982)]
# Atari TM-182 (6th), PDF 41 and TM-217 (1st), PDF 32. Labels shortened.
PARTS = [
    ('Ball', '035936-01', '038043-01'),
    ('Bearing', '035937-01', '035937-01'),
    ('Roller shaft', '035931-01', '038041-01'),
    ('Idler shaft', '036193-01', '038042-01'),
    ('Encoder wheel', '035938-01', '035938-01'),
    ('Coupler board assembly', 'A035220-02', 'A035220-02'),
    ('Optical coupler', '030369-01', '139002-001'),
    ('Harness', 'A036096-01', 'A036096-01'),
    ('Upper frame', '036191-01', '038039-01'),
    ('Lower frame', '036192-01', '038040-01'),
    ('Socket screw', '72-8406', '72-8406'),
    ('Flat washer', '75-014S', '75-014S'),
    ('Lock washer', '75-044S', '75-044S'),
    ('Lubrication label', '034168-01', '034168-01'),
    ('Pan screw', '176010-106', '176010-106'),
]


def fetch(url, digest=None):
    with urlopen(Request(url, headers={'User-Agent': 'CoolCode.ca Field Notes/1.0'}), timeout=60) as r:
        data = r.read()
    if digest:
        assert hashlib.sha256(data).hexdigest() == digest, 'Check edition of ' + url
    return data


class Paragraphs(HTMLParser):
    def __init__(self):
        super().__init__()
        self.rows, self.p = [], None

    def handle_starttag(self, tag, attrs):
        if tag == 'p':
            self.p = ''

    def handle_data(self, data):
        if self.p is not None:
            self.p += data

    def handle_endtag(self, tag):
        if tag == 'p' and self.p is not None:
            self.rows.append(' '.join(self.p.split()))
            self.p = None


def verify():
    pin = fetch(PIN, '675a3467beb0899642a0bf251726fe84949a78fb3cdbe451e7825e4b6dbcbf71').decode()
    local = pin.split(FLIPPINS, 1)[1].split('}', 1)[0]
    pins = [(t, m, int(y)) for y, m, t in re.findall(r"\[(198[0-3]),'([^']+)','([^']+)'\]", local)]
    assert pins == [r for r in PINS if r[0] in SELECTED]
    arcade = fetch(ARCADE, '548316e78e3ac8afc5d4c2e01aa03f84944802f0388d4c66006ad3da3fbf2c16').decode()
    cabinets = [json.loads(line.strip().rstrip(',')) for line in arcade.splitlines()
                if line.startswith('  ["')]
    balls = [r for r in cabinets if 'trackball' in r[3].split() and r[8] == 'vertical']
    assert [(r[1], r[2], r[7]) for r in balls] == TRACKBALLS
    driver = fetch(MAME, '7c9aeac78c55b103b51233b31b344d7e065458dafd2e27c3ffddd9f1c0c9e09b').decode().splitlines()
    for row, digest in zip(balls, ['0b2057f0bc2cdf6106ac779cacf696b3d468da9e00b14c6fae6b12fe8cc45a4f',
                                   'ed791e8358569bd21e4d38542a83ffa6d06b98bae3dba5651e5821d35270a325']):
        line = driver[row[10] - 1]
        assert line.startswith(f'GAME( {row[7]}, {row[0]},') and row[1] in line
        fetch('https://arcarc.xmission.com/PDF_Arcade_' + row[11], digest)
    page = Paragraphs()
    page.feed(fetch(FLIPPINS).decode())
    rows = [re.fullmatch(r'(.+), (.+) (198[0-3])', text) for text in page.rows]
    assert sorted((r[1], r[2], int(r[3])) for r in rows if r) == sorted(PINS), 'Review Flippins pinball list'
    assert all(t in page.rows for t, _, _ in TRACKBALLS)
    print('Two pinned editions, dated driver and scans verified. Venue selections match.')


def write(name, columns, rows):
    with open(name, 'w', newline='', encoding='utf-8') as out:
        writer = csv.writer(out, lineterminator='\n')
        writer.writerow(columns)
        writer.writerows(rows)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--live', action='store_true')
    if parser.parse_args().live:
        verify()
    games = sorted(PINS + TRACKBALLS, key=lambda r: (r[2], r[0]))
    for data, expected in [([r for r in PINS if r[0] in SELECTED], [1, 1, 0, 1]),
                           (PINS, [2, 3, 0, 1]), (games, [3, 3, 1, 1])]:
        counts = [sum(r[2] == y for r in data) for y in range(1980, 1984)]
        assert counts == expected
        print('1980 to 1983', counts)
    pairs = [(a, b) for a, b in combinations(games, 2) if a[2] != b[2]]
    assert len(pairs) == 22
    assert sum((a in PINS) != (b in PINS) for a, b in pairs) == 10
    mini, midi = {x[1] for x in PARTS}, {x[2] for x in PARTS}
    assert len(mini) == len(midi) == len(PARTS) == 15
    assert len(mini & midi) == 9 and len(mini | midi) == 21
    print('22 playable pairs, 10 across formats. 21 part numbers, 9 shared.')
    write('flippins-quiz.csv', ['title', 'manufacturer', 'year', 'location'],
          [(*g, 'Flippins, Fredericton') for g in games])
    write('atari-trackballs.csv', ['part', 'centipede_mini', 'millipede_midi', 'same_number'],
          [(*r, 'yes' if r[1] == r[2] else 'no') for r in PARTS])


if __name__ == '__main__':
    main()
