"""Extract frozen explorer examples from published CoolCode files, outside the build."""
import csv
import json
import sys
from pathlib import Path

BUOYS = ('0358188', '0012246')
GAMES = ('TOR199310230', 'MON198110190', 'ATL199210240', 'TOR197704070', 'NYN196904080')
ROOT = Path(__file__).resolve().parents[1]


def examples(source):
    def read(path):
        return json.loads((source / path).read_text())
    tracks = {}
    for file in read('drifttracks/data/status.json')['files']:
        points = read('drifttracks/data/' + file)
        for key in BUOYS:
            if key in points:
                rows = points[key]
                if any(b[0] - a[0] != 3 for a, b in zip(rows, rows[1:])):
                    raise ValueError('Track gap in ' + key)
                tracks[key] = rows
    if set(tracks) != set(BUOYS) or read('drifttracks/data/status.json')['edition'] != 1990:
        raise ValueError('Check DFO edition and buoy IDs')
    games = read('ballparkdiary/games.json')
    scores = {}
    for game in games['games']:
        if game[0] in GAMES:
            away, home = game[12:14]
            if [sum(map(int, s.strip('x'))) for s in (away, home)] != game[4:6]:
                raise ValueError('Check Retrosheet line score')
            scores[game[0]] = [game[1], away, home]
    if set(scores) != set(GAMES):
        raise ValueError('Missing game')
    glaciers = read('glacierledger/editions/2026-02-10.json')
    ice = {}
    for site in glaciers['sites']:
        if site['id'] in ('57', '41'):
            ice[site['id']] = {y: [r['annual_balance'], r.get('remarks', '')]
                               for y, r in site['records'].items() if 1990 <= int(y) <= 2025}
    if set(ice) != {'57', '41'}:
        raise ValueError('Check WGMS sites')
    with (source/'sciencearcade/plaskettplates/plates.csv').open() as table:
        plates = [[p['plate'], p['date'], float(p['hjd_minus_2400000']), float(p['published_phase']),
                   float(p['helium_kms']), float(p['hydrogen_kms'])] for p in csv.DictReader(table)]
    if len(plates) != 19 or plates[0][0] != '6953':
        raise ValueError('Verify plate selection and first epoch')
    return {'buoytrail':tracks, 'lastinning':scores, 'icebalance':ice, 'starlines':plates}


if __name__ == '__main__':
    for slug, value in examples(Path(sys.argv[1])).items():
        (ROOT/'data'/f'v2-{slug}.json').write_text(json.dumps(value, separators=(',', ':'), allow_nan=False)+'\n')
