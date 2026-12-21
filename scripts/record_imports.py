"""Reconcile archive keys, source dimensions and links that can move at equal counts."""
from collections import Counter
from datetime import date, datetime
import hashlib
import math
import re
from urllib.parse import parse_qs, unquote, urlsplit
from zoneinfo import ZoneInfo


def captures(doc, kind):
    from import_checks import count, instant
    rows = doc['captures']
    if not rows or (kind == 'status' and len(rows) > count(doc['retention_captures'])):
        return False
    previous = None
    for row in rows:
        if kind == 'filing':
            stamp = datetime.strptime(row['label'], '%Y-%m-%dT%H%M%SZ')
            if (row['label'] != stamp.strftime('%Y-%m-%dT%H%M%SZ') or
                    row['path'] != 'history/' + row['label'] + '.json'):
                return False
        else:
            stamp = instant(row['captured_at'])
            prefix = 'captures/' if kind == 'lineage' else ''
            if row['file'] != prefix + stamp.strftime('%Y%m%dT%H%M%SZ.json'):
                return False
            if kind == 'lineage' and not count(row['records']):
                return False
        if previous is not None and stamp >= previous:
            return False
        previous = stamp
    return kind != 'filing' or rows[0]['path'] == doc['latest']


def city_hall(d):
    from import_checks import count
    if (d['pid'], d['folio'], d['heritage']['id']) != ('014-570-505', '670170070000', '1697'):
        return False
    previous = None
    for row in d['years']:
        y = row['year']
        if (not re.fullmatch('[0-9]{4}', y) or (previous is not None and previous >= y)
                or not count(row['land'])):
            return False
        if row['improvements'] is not None:
            count(row['improvements'])
        src = urlsplit(row['source'])
        table = 'property-tax-report'
        for first, last in [(2006, 2010), (2011, 2015), (2016, 2019)]:
            if first <= int(y) <= last:
                table += f'-{first}-{last}'
        where = f"pid='{d['pid']}' and tax_assessment_year='{y}'"
        if (src.scheme != 'https' or src.netloc != 'opendata.vancouver.ca'
                or src.path != '/api/explore/v2.1/catalog/datasets/' + table + '/records'
                or parse_qs(src.query).get('where') != [where]):
            return False
        previous = y
    return len(d['years']) >= 2


def heritage(d):
    from import_checks import count, unique
    groups = d['collections']
    ids = unique(g['id'] for g in groups)
    if not ids or len(ids) != count(d['requests']) or not unique(r['id'] for r in d['records']):
        return False
    # A record can belong to several searches. Count memberships, not unique objects.
    totals = Counter()
    for row in d['records']:
        selected = unique(row['collections'])
        if not selected or not selected <= ids or not unquote(row['europeana']).endswith(unquote(row['id'])):
            return False
        totals.update(selected)
    limit = count(d['rowsPerCollection'])
    return all(totals[g['id']] == count(g['included']) <= count(g['returned'])
               <= min(limit, count(g['totalMatches'])) for g in groups)


def vehicles(d):
    from import_checks import count, unique
    if not unique(r['make'] for r in d['makes']):
        return False
    total = 0
    for row in d['makes']:
        # Transport Canada can assign a campaign to more than one make.
        if row['file'] != hashlib.sha256(row['make'].encode()).hexdigest()[:16] + '.json':
            return False
        total += count(row['count'])
    return total == count(d['campaigns_by_make']) and total > 0


WEATHER = {'place directory': 'citypageweather-realtime/items',
           'city': 'citypageweather-realtime/items/ns-19',
           'aqhi_observations': 'aqhi-observations-realtime/items',
           'aqhi_forecasts': 'aqhi-forecasts-realtime/items',
           'alerts': 'weather-alerts/items'}


def weather(d):
    from import_checks import count, digest, unique
    if unique(r['name'] for r in d['checks']) != WEATHER.keys():
        return False
    for row in d['checks']:
        name = row['name']
        if (not digest(row['sha256']) or row['url'].split('?')[0] !=
                'https://api.weather.gc.ca/collections/' + WEATHER[name]):
            return False
        if not (count(row['records']) if name == 'place directory' else row['status'] == 'ok'):
            return False
    return True


def numeric(n):
    return type(n) in (float, int) and math.isfinite(n)


# The chart IDs are stable even if a source changes the order of its vectors.
SERIES = {
    'inflation': (41690973, 'yoy'), 'unemployment': (2062815, 'level'),
    'housing': (52300157, 'level'), 'policy': ('V39079', 'level'),
    'cadusd': ('FXUSDCAD', 'reciprocal'), 'bond10': ('BD.CDN.10YR.DQ.YLD', 'level')
}


def canada(d):
    from import_checks import unique
    ids = unique(s['id'] for s in d['series'])
    if not SERIES.keys() <= ids:
        return False
    for series in d['series']:
        meta, points = series['metadata'], series['points']
        if not points or not any(numeric(p['value']) for p in points):
            return False
        monthly = series['provider'] == 'statcan'
        if monthly:
            for key, field in [('table','productId'), ('vector','vectorId'),
                               ('scalar','scalarFactorCode'), ('source_unit','memberUomCode')]:
                if series[key] != meta[field]:
                    return False
            source = f"https://www150.statcan.gc.ca/t1/tbl1/en/tv.action?pid={series['table']}01"
            if meta['frequencyCode'] != 6 or series['frequency'] != 'Monthly':
                return False
        else:
            source = 'https://www.bankofcanada.ca/valet/series/' + series['series']
            if series['provider'] != 'valet' or series['source_unit'] != meta['metadata']['unit']:
                return False
        expected_series = SERIES.get(series['id'])
        observed = (series['vector' if monthly else 'series'], series['transform'])
        if series['source_url'] != source or (expected_series and observed != expected_series):
            return False
        seen = {}
        prior = None
        for point in points:
            key, value = point['date'], point['value']
            day = date.fromisoformat(key + '-01' if monthly else key)
            if (prior and prior >= day) or (value is not None and not numeric(value)):
                return False
            prior = day
            if series['transform'] == 'yoy':
                # The comparison month may have no reading. Never substitute the twelfth previous row.
                index = point['index_value']
                if index is not None and (not numeric(index) or index <= 0):
                    return False
                base = seen.get(f'{day.year-1:04d}-{day.month:02d}')
                expected = round((index / base - 1) * 100, 1) if index is not None and base else None
                if value != expected:
                    return False
                seen[key] = index
    return True


BREACHES = 'breachledger/data/status.json'
LABOUR = 'strikewatch/data/status.json'
CONTACTS = {'porter': 'Porter pilots', 'westjet': 'WestJet pilots', 'postmasters': 'Postmasters'}
MEMBER_INDEX = 'recallradar/vehicle-history/data/index.json'


def breaches(d):
    """The publisher's missing counts refer to notices, not affected people."""
    from import_checks import count, digest, instant
    total, known, unknown = (count(d[k]) for k in ('count', 'knownCount', 'unknownCount'))
    if (not total or known + unknown != total or count(d['sourceCount']) != total
            or count(d['sourceUnknownCount']) != unknown):
        return False
    checked = instant(d['checkedAt'])
    first, last, updated = (date.fromisoformat(d[k]) for k in ('firstDisclosure', 'lastDisclosure', 'sourceDate'))
    if not (first <= last <= updated <= checked.date() and digest(d['csvSha256']) and digest(d['recordsSha256'])):
        return False
    delta = d['delta']
    added, revised, removed = (count(delta[k]) for k in ('added', 'revised', 'removed'))
    if (type(delta['initial']) is not bool or added + revised > total
            or (delta['initial'] and (added or revised or removed))):
        return False
    items = count(d['opcCount'])
    if d['opcStatus'] == 'unavailable':
        return not items and d['opcCheckedAt'] is None
    verified = instant(d['opcCheckedAt'])
    return items > 0 and ((d['opcStatus'] == 'current' and verified == checked)
                          or (d['opcStatus'] == 'retained' and verified <= checked))


def labour(d):
    from import_checks import instant, unique
    checked = instant(d['checkedAt'])
    feeds = d['feeds']
    if not unique(r['source'] for r in feeds) or any(r['state'] not in ('ok','unavailable') for r in feeds):
        return False
    sources = {r['source']: urlsplit(r['url']).netloc for r in feeds}
    for row in d['headlines']:
        if (urlsplit(row['url']).netloc != sources[row['source']]
                or instant(row['publishedAt']) > checked):
            return False
    signals = {'porter': ('notice', 'tentative'), 'westjet': ('direct',), 'postmasters': ('deadline', 'ratified')}
    for name, states in signals.items():
        if d[name]['state'] not in (*states, 'unavailable', 'changed') or instant(d[name]['checkedAt']) != checked:
            return False
        if 'httpStatus' in d[name]:
            code = d[name]['httpStatus']
            if d[name]['state'] != 'unavailable' or type(code) is not int or not 400 <= code <= 599:
                return False
    for r in feeds + [d[k] for k in CONTACTS]:
        last = r['lastVerifiedAt']
        if last is not None and instant(last) > checked:
            return False
        if r['state'] not in ('changed', 'unavailable') and (not last or instant(last) != checked):
            return False
    region = d['quebec']
    if region['state'] not in ('ok','unavailable'):
        return False
    unique(n['case'] for n in region['notices'])
    zone = ZoneInfo('America/Toronto')
    for r in region['notices']:
        start, end = [instant(r[k]).astimezone(zone) for k in ('startAt', 'endAt')]
        if (start >= end or start.date().isoformat() != r['start'] or
                end.date().isoformat() != r['end'] or r['url'] != region['url']):
            return False
    return True


def labour_issues(d):
    problems = []
    for name, label in CONTACTS.items():
        if d[name]['state'] == 'changed':
            problems.append(label + ' · Source wording changed. Review the published update.')
        elif d[name]['state'] == 'unavailable':
            code = d[name].get('httpStatus')
            reason = f'Direct source returned HTTP {code}.' if code else 'Direct source could not be verified.'
            problems.append(label + ' · ' + reason)
    if d['quebec']['state'] != 'ok':
        problems.append('Quebec · Direct tribunal source could not be verified.')
    return problems


CHECKS = {
    'statusledger/data/index.json': ('incident snapshot dates, files and retention', lambda d: captures(d, 'status')),
    'filingdelta/data/index.json': ('filing history dates, file links and latest edition', lambda d: captures(d, 'filing')),
    'malwarelineage/data/index.json': ('historical sample dates, filenames and report counts', lambda d: captures(d, 'lineage')),
    'addresschronicle/data/city-hall.json': ('Vancouver parcel IDs, assessment years and report links', city_hall),
    'townheritage/data/europeana.json': ('Europeana collection memberships and unique records', heritage),
    MEMBER_INDEX: ('vehicle make file identities and campaign associations', vehicles),
    'weatherwindow/data/source-health.json': ('ECCC source names, endpoints and file fingerprints', weather),
    'canadaboard/data/snapshot.json': ('series identifiers, units and calendar-year inflation calculations', canada),
    BREACHES: ('tracker totals, missing impact counts, disclosure dates, changes and regulator checks', breaches),
    LABOUR: ('direct source verification times, news links and Quebec notice dates', labour),
}
