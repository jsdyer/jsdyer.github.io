"""Make a dated sample from Shipwreck Explorer and its Natural Earth shoreline."""
import argparse
from datetime import date
import json
from pathlib import Path
import re

ROOT = Path(__file__).resolve().parents[1]
DAYS = ('1873-08-24', '1873-08-21', '1870-09-04', '1877-09-22', '1879-10-29',
        '1883-08-29', '1891-10-13', '1898-11-27', '1916-12-16', '1917-12-06',
        '1927-08-24', '1976-02-02')
FIELDS = ('Vessel Type', 'Type of event', 'Cause of Event', 'Cargo', 'Voyage from', 'Voyage To')


def project(point):
    # Same equirectangular chart for the shoreline and approximate vessel positions.
    lon, lat = point
    if not (-180 <= lon <= 180 and -90 <= lat <= 90):
        raise ValueError('Invalid position')
    return [round((lon + 67.6) * 59), round((47.45 - lat) * 83)]


def simplify(points):
    # Keep bends more than one chart pixel away from the current segment.
    if len(points) < 3:
        return points
    a, b = points[0]
    dx, dy = points[-1][0] - a, points[-1][1] - b
    def error(p):
        x, y = p[0] - a, p[1] - b
        t = max(0, min(1, (x*dx + y*dy) / (dx*dx + dy*dy or 1)))
        return (x - t*dx)**2 + (y - t*dy)**2
    middle = max(range(1, len(points)-1), key=lambda i: error(points[i]))
    if error(points[middle]) <= 1:
        return [points[0], points[-1]]
    return simplify(points[:middle+1])[:-1] + simplify(points[middle:])


def shoreline(polygons):
    paths = []
    for polygon in polygons:
        rings = []
        for ring in polygon:
            points = []
            for xy in ring:
                p = project(xy)
                if not points or p != points[-1]:
                    points.append(p)
            if len(points) < 3:
                continue
            x, y = zip(*points)
            if max(x) < 0 or min(x) > 560 or max(y) < 0 or min(y) > 410:
                continue
            points = simplify(points)
            if len(points) < 3:
                continue
            rings.append('M' + ' '.join(f'{x},{y}' for x, y in points) + 'Z')
        if rings:
            paths.append(''.join(rings))
    if not paths:
        raise ValueError('No land on chart')
    return paths


def extract(snapshot, land, days=DAYS):
    chosen = {date.fromisoformat(day).isoformat(): [] for day in days}
    seen = set()
    for row in snapshot['rows']:
        if row['region'] != 'NS' or row['date'] not in chosen:
            continue
        key = row['id']
        if not re.fullmatch('[0-9a-f]{16}', key) or key in seen:
            raise ValueError('Check record IDs')
        seen.add(key)
        xy = project(row['point']) if row['point'] else None
        if xy and not (0 <= xy[0] <= 560 and 0 <= xy[1] <= 410):
            xy = 'outside'
        chosen[row['date']].append(dict(id=key, name=row['name'], event=row['event'],
            place=row['place'], xy=xy, details={k: row['details'][k] for k in FIELDS if row['details'].get(k)}))
    if not chosen or not all(chosen.values()):
        raise ValueError('Every selected date needs a Nova Scotia record')
    meta = snapshot['meta']
    return dict(checked=date.fromisoformat(meta['checked'][:10]).isoformat(),
                updated=date.fromisoformat(meta['sourceUpdated'][:10]).isoformat(),
                sha256=meta['csvSha256'], land=shoreline(land), days=chosen)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('snapshot', type=Path)
    parser.add_argument('shoreline', type=Path)
    parser.add_argument('--day', action='append', help='Repeat to replace the saved dates. First opens by default.')
    args = parser.parse_args()
    data = extract(json.loads(args.snapshot.read_text()), json.loads(args.shoreline.read_text()), args.day or DAYS)
    (ROOT / 'data/v2-wrecks.json').write_text(json.dumps(data, ensure_ascii=False, indent=2) + '\n')
