"""Find large changes at the empty-bike or full-dock boundary in Dock Diary."""
from datetime import timedelta
from urllib.parse import quote, urlencode
from zoneinfo import ZoneInfo

from latest_data import short, story, utc

MAX_GAP = timedelta(hours=2)
MIN_CHANGE = 10


def readings(capture, freshness):
    """A missing, repeated or unusable station row breaks the comparison."""
    at = utc(capture['capturedAt'])
    result = {}
    seen = set()
    for station, bikes, docks, observed, renting, returning in capture['rows']:
        if station in seen:
            result.pop(station, None)
            continue
        seen.add(station)
        if renting is not True or returning is not True:
            continue
        if any(type(n) != int or n < 0 for n in (bikes, docks)):
            continue
        try:
            stamp = utc(observed)
        except (ValueError, TypeError):
            continue
        if timedelta(0) <= at - stamp <= freshness:
            result[station] = stamp, bikes, docks
    return result


def swings(before, after):
    """Require a substantial opposite move in the paired count as a cross-check."""
    if not timedelta(0) < after[0] - before[0] <= MAX_GAP:
        return
    for i, label in ((1, 'bikes'), (2, 'return spaces')):
        a, b = before[i], after[i]
        delta = b - a
        other = after[3-i] - before[3-i]
        if (min(a, b) == 0 and abs(delta) >= MIN_CHANGE
                and delta * other < 0 and 2 * abs(other) >= abs(delta)):
            yield abs(delta), label, a, b


def network_stories(data, freshness):
    network = data['network']
    code = network['id']
    zone = ZoneInfo(network['timezone'])
    captures = sorted(data['captures'], key=lambda c: utc(c['capturedAt']))
    if not captures:
        return
    # Only these IDs can be opened directly in the station explorer.
    available = {r[0] for r in captures[-1]['rows']}
    daily = {}
    previous = {}
    last = None
    for capture in captures:
        at = utc(capture['capturedAt'])
        current = readings(capture, freshness)
        if last is not None and timedelta(0) < at - last <= MAX_GAP:
            for station in sorted(previous.keys() & current.keys() & available):
                name = (data['stations'].get(station, {}).get('name') or '').strip()
                if not name:
                    continue
                before, after = previous[station], current[station]
                for size, label, a, b in swings(before, after):
                    start, end = (r[0].astimezone(zone) for r in (before, after))
                    day = end.date().isoformat()
                    if day in daily and size <= daily[day][0]:
                        continue
                    title = f"{network['city']} · {short(name, 95)} went from {a} to {b} available {label}"
                    detail = (
                        f"{start:%b %d at %H:%M %Z} · {before[1]} bikes, {before[2]} return spaces. "
                        f"{end:%b %d at %H:%M %Z} · {after[1]} bikes, {after[2]} return spaces. "
                        "These two station readings cannot count trips or show how long conditions lasted. "
                        "Operators can move bikes. Open the station’s rolling history for nearby readings."
                    )
                    daily[day] = size, story(
                        code + '-' + day, after[0].isoformat(), 'Bike-share availability',
                        title, detail,
                        '/dockdiary/?' + urlencode(dict(network=code, station=station)) + '#station-name',
                        'https://api.citybik.es/v2/networks/' + quote(code, safe=''),
                        'CityBikes · current network feed', 3 if size >= 20 else 2)
        previous, last = current, at
    for _, item in daily.values():
        yield item


def bikes(fetch):
    config = fetch('dockdiary/config.json')
    freshness = timedelta(minutes=config['staleMinutes'])
    for network in config['trackedNetworks']:
        code = network['id']
        data = fetch('dockdiary/data/' + quote(code, safe='') + '.json')
        if data['network']['id'] != code:
            raise ValueError('Dock Diary network mismatch')
        yield from network_stories(data, freshness)
