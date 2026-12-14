"""Trace reviewed pairs of streams in the December 2026 Watershed Journey edition."""
import argparse
from hashlib import sha256
import json
from math import cos, radians, hypot
from pathlib import Path
import subprocess
from urllib.request import urlopen


REV = 'e3cf3219fd24b8a1ac9551351a284c86cde22c60'
SHA = {
    'bc': '4cb930aacf5ebb0ce23304e6edeae8e1282a215caaedd6db97ae1e81943ce8e3',
    'ns': '08af3873299d1933c8e38681743d7a54740263427ee50dac1ddba03d849751a0',
    'nb': '59cb9062c5afb360559403b5119e027cc978b362532eb3d5417e5e6e5ce50bbf',
}
# Each pair uses two named starting IDs in web/network/<region>.json.
PAIRS = [
    ('bc', '701648499', '701653412'),
    ('ns', '61b4abe0-2bed-4ada-8255-cfc9d70e503b', '1de96d61-3ba8-445b-885b-4aadfdd15ef0'),
    ('nb', 'd5cd96ed-0415-457c-a897-7a81c35e9a02', '284b0e96-4312-4f5e-96c4-10d597f8cccf'),
    ('ns', '054b0c12-4bc7-4077-bcc0-bc19bbd4ea24', '9d1eb5f6-0275-403a-8bab-19dc622f3d12'),
    ('bc', '701595280', '701627302'),
    ('ns', 'ff8fe1ca-caae-431f-b515-ee796e1df1da', '54675f80-fcf9-433f-8866-ebf6b4064e7c'),
    ('nb', 'ea6ef79c-1ad8-4746-b48c-d6550a96e2d8', 'd10950a2-7ae1-4d91-ab4f-6a0ac2f7bd3b'),
    ('ns', '70a2e55d-8111-41f8-9912-f8f6d432ec65', '1c03dd0f-dc38-45bb-930e-74f38330ba81'),
]


def trace(legs, key):
    steps = {}
    while key in legs:
        if key in steps:
            raise ValueError('Cycle in downstream network')
        steps[key] = legs[key]
        _, _, length, key, xy, _ = legs[key]
        if not length > 0 or len(xy) < 4 or len(xy) % 2:
            raise ValueError('Invalid geometry or distance')
    if not steps or key not in ('end', 'outlet'):
        raise ValueError('Resolve ambiguous route before including it')
    return list(steps), key


def pair(network, region, a, b):
    legs = network['legs']
    if not {a, b} <= set(network['starts']):
        raise ValueError('Select named starts')
    left, end_a = trace(legs, a)
    right, end_b = trace(legs, b)
    first = next((k for k in left if k in right), None)
    common = []
    if first:
        common = left[left.index(first):]
        left, right = left[:left.index(first)], right[:right.index(first)]
        if not left or not right:
            raise ValueError('Select two distinct branch starts')
    elif end_a != 'outlet' or end_b != 'outlet' or legs[left[-1]][4][-2:] == legs[right[-1]][4][-2:]:
        raise ValueError('Separate routes need two confirmed, distinct watershed outlets')
    route = set(left + right + common)
    points = [v for k in route for v in legs[k][4]]
    x, y = points[::2], points[1::2]
    cx, cy = (max(x) + min(x))/2, (max(y) + min(y))/2
    aspect = cos(radians(cy/100000))
    scale = min(464/(max(1, max(x)-min(x))*aspect), 288/max(1, max(y)-min(y)))
    pixels = scale * 100000/111.2
    km = max(n for n in (.1, .2, .5, 1, 2, 5, 10, 20, 50, 100) if n * pixels <= 106)

    def project(xy):
        pts = []
        for xx, yy in zip(xy[::2], xy[1::2]):
            pt = (round(270+(xx-cx)*scale*aspect), round(180-(yy-cy)*scale))
            if not pts or pts[-1] != pt:
                pts.append(pt)
        return pts

    def path(pts):
        return 'M' + ' '.join(f'{x},{y}' for x, y in pts)

    def segment(keys):
        pts = project([v for k in keys for v in legs[k][4]])
        if len(pts) < 2:
            raise ValueError('Choose a larger reach')
        return dict(start=pts[0], finish=pts[-1], line=path(pts), id=keys[0],
                    unit=legs[keys[0]][1], name=legs[keys[0]][0],
                    km=round(sum(legs[k][2] for k in keys)/1000, 2))

    # Draw real neighbouring reaches as context, keeping the same line weight as the puzzle.
    # Restrict context to the longest nearby lines so the map stays legible on a phone.
    nearby = []
    for k, (_, _, _, _, xy, _) in legs.items():
        if k in route:
            continue
        pts = project(xy)
        if len(pts) > 1 and any(0 <= i <= 540 and 0 <= j <= 380 for i, j in pts):
            nearby.append((sum(hypot(i-u, j-v) for (i,j),(u,v) in zip(pts,pts[1:])), path(pts)))
    context = ''.join(d for _, d in sorted(nearby, reverse=True)[:55])
    ax, ay = legs[a][4][:2]
    bx, by = legs[b][4][:2]
    gap = hypot((bx-ax) * cos(radians((ay+by)/200000)), by-ay) * 111.2 / 100000
    return dict(region=region, gap=round(gap, 1), a=segment(left), b=segment(right), context=context,
                common=segment(common) if common else None, scale=[km, round(km * pixels)])


def extract(checkout):
    data, urls = {}, {}
    for region, expected in SHA.items():
        path = f'web/network/{region}.json'
        urls[region] = f'https://raw.githubusercontent.com/jsdyer/watershedjourney/{REV}/{path}'
        if checkout:
            raw = subprocess.check_output(['git', '-C', checkout, 'show', f'{REV}:{path}'])
        else:
            with urlopen(urls[region], timeout=60) as response:
                raw = response.read()
        if sha256(raw).hexdigest() != expected:
            raise ValueError('Review new Watershed Journey edition')
        data[region] = json.loads(raw)
    return dict(inputs=urls, pairs=[pair(data[r], r, a, b) for r, a, b in PAIRS])


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--checkout', type=Path)
    parser.add_argument('--check', action='store_true')
    args = parser.parse_args()
    target = Path(__file__).resolve().parents[1] / 'experiences/confluence.json'
    text = json.dumps(extract(args.checkout), ensure_ascii=False, indent=2) + '\n'
    if args.check:
        if text != target.read_text(encoding='utf-8'):
            raise SystemExit('Regenerate confluence.json')
    else:
        target.write_text(text, encoding='utf-8')
    print(f'Verified {len(PAIRS)} downstream puzzles')
