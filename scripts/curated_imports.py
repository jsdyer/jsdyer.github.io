"""Checks for reviewed examples and complete historical tables already monitored by Admin."""
from collections import Counter
from datetime import date, datetime, time
import math
import re
from urllib.parse import parse_qs, urlsplit


def election(d):
    from import_checks import count, digest, unique
    # The 2025 election edition covers 343 districts. Rejected ballots count
    # toward turnout, but never toward the candidate vote total.
    if (d['election'] != '2025-04-28' or len(d['districts']) != 343
            or not all(digest(s['sha256']) for s in d['sources'])
            or unique(s['url'].split('/')[-1] for s in d['sources']) != {'table_tableau11.csv', 'table_tableau12.csv'}):
        return False
    for code, r in d['districts'].items():
        votes = [count(n) for name, party, n in r['candidates']]
        ballots = count(r['valid']) + count(r['rejected'])
        if (not re.fullmatch('[0-9]{5}', code) or not votes or sum(votes) != r['valid']
                or not count(r['electors']) or not math.isclose(100 * ballots / r['electors'], r['turnout'], abs_tol=.050001)):
            return False
    return True


def web_metrics(d):
    cut = date.fromisoformat(d['cutoff'])
    metrics = d['metrics']
    percentiles = ['p10', 'p25', 'p50', 'p75', 'p90']
    for spec in metrics.values():
        fields = spec['fields']
        if not spec['rows'] or fields not in (percentiles, ['percent'], ['urls']):
            return False
        for key, pair in spec['rows'].items():
            if date.fromisoformat(key) > cut or len(pair) != 2 or pair == [None, None]:
                return False
            for values in pair:
                # Some early releases have no mobile sample.
                if values is None:
                    continue
                if (len(values) != len(fields) or any(type(n) not in (int, float) or not math.isfinite(n) or n < 0
                                                     for n in values) or values != sorted(values)
                        or (fields == ['percent'] and values[0] > 100)):
                    return False
    return d['cutoff'] in metrics['bytesTotal']['rows']


def seasons(d):
    from import_checks import REGIONS, count, digest, unique
    names = {'mid': 'PlantWatch', 'leaf': 'PlantWatch', 'bloom': 'PlantWatch',
             'frog': 'FrogWatch', 'ice': 'IceWatch'}
    sources = {s['name']: s for s in d['sources']}
    if (unique(s['name'] for s in d['sources']) != set(names.values()) or d['regions'].keys() != REGIONS
            or count(d['minimum']) < 5 or not unique((r['kind'], r['name']) for r in d['series'])):
        return False
    totals = Counter()
    for r in d['series']:
        source = sources[names[r['kind']]]
        if not r['regions'] or not r['regions'].keys() <= REGIONS:
            return False
        for rows in r['regions'].values():
            previous = 0
            for year, n, median, low, high in rows:
                if (not previous < count(year) or count(n) < d['minimum']
                        or not date.fromisoformat(source['from']).year <= year <= date.fromisoformat(source['to']).year
                        or not 1 <= low <= median <= high <= 366):
                    return False
                totals[source['name']] += n
                previous = year
            if not previous:
                return False
    return all(digest(s['sha256']) and totals[k] == count(s['count']) > 0 for k, s in sources.items())


def tariffs(d):
    from import_checks import unique
    unique((r['fields']['Order'], r['compare']) for r in d['records'])
    billed = {}
    for r in d['records']:
        fields = r['fields']
        if (any(r[k] != fields[f] for k, f in [('a', 'Provider'), ('b', 'Charge type'), ('c', 'Market'),
                                                ('highlight', 'Amount'), ('date', 'Order appendix date')])
                or not r['compare'].startswith(r['market'] + ':' + r['b'] + ':')):
            return False
        if fields['Order status'] == 'Final':
            billed[r['compare']] = r['highlight'], fields['Order']
    # Reconcile every calculator input to its published tariff line. Keys for
    # interim access speed bands can differ from those in the final order.
    expected = {}
    if not unique(m['market'] for m in d['final']):
        return False
    for market in d['final']:
        without, onsite = market['install']
        rows = [('Fibre access:' + band, cost) for band, cost in market['access']]
        rows += [('Capacity billing:Capacity-based billing', market['capacity']),
                 ('Service charge:Install or move without a site visit', without),
                 ('Service charge:Install or move with a site visit', onsite)]
        unique(r[0] for r in rows)
        for label, cost in rows:
            expected[market['market'] + ':' + label] = f'${cost} CAD', 'CRTC ' + market['order']
    return billed == expected


def art(d):
    from import_checks import unique
    return (bool(unique(r['key'] for r in d['records']))
            and all(r['key'] == f"{r['provider']}:{r['id']}" and r['title'].strip()
                    and (r['start'] is None or r['end'] is None or r['start'] <= r['end']) for r in d['records']))


def colours(d):
    from import_checks import digest, unique
    # Different catalogue objects can refer to the same image.
    return (digest(d['sha256']) and bool(unique(r['id'] for r in d['records']))
            and all(r['is_public_domain'] is True and r['image_id'] and 0 <= r['color']['h'] <= 360
                    and all(0 <= r['color'][k] <= 100 for k in ('s', 'l')) for r in d['records']))


def labels(d):
    from import_checks import digest, unique
    # The API can normalize UPC-A to EAN-13 by adding a leading zero.
    return (bool(unique(r['raw']['code'] for r in d['records']))
            and all(digest(r['sha256']) and r['raw']['code'].isdigit()
                    and r['raw']['code'] == r['raw']['product']['code']
                    and urlsplit(r['sourceUrl']).path.split('/')[-1].zfill(14) == r['raw']['code'].zfill(14)
                    for r in d['records']))


def disclosure(d):
    from import_checks import unique
    ids = unique(r['slug'] for r in d['cases'])
    for r in d['cases']:
        sources = unique(s['id'] for s in r['sources'])
        if (not unique(r['related']) <= ids - {r['slug']} or not r['timeline']
                or any(step['source'] not in sources for step in [*r['timeline'], r['finding'], r['outcome'], r['limits']])):
            return False
    return d['featured']['case'] in ids


def replays(d):
    from import_checks import unique
    if not unique(r['id'] for r in d['cases']):
        return False
    for r in d['cases']:
        check = r['checked']
        url = check['requested']
        for hop in check['hops']:
            if hop['from'] != url:
                return False
            url = hop['to']
        if url != check['final'] or not r['captures']:
            return False
        for c in r['captures']:
            stamp = datetime.strptime(c['date'], '%Y%m%d%H%M%S')
            if (stamp.date() > date.fromisoformat(d['date'])
                    or c['archive'] != 'https://web.archive.org/web/' + c['date'] + '/' + c['original']
                    or parse_qs(urlsplit(c['source']).query).get('url') != [r['url']]):
                return False
    return True


def streams(d):
    from import_checks import count, unique
    for r in d['queries']:
        params = parse_qs(urlsplit(r['url']).query)
        if (count(r['returned']) > count(r['query']['limit'])
                or any(params.get(k) != [str(v)] for k, v in r['query'].items())):
            return False
    return 0 < len(unique(s['stationuuid'] for s in d['stations'])) <= sum(q['returned'] for q in d['queries'])


def reels(d):
    from import_checks import instant, unique
    return (bool(unique(r['id'] for r in d['records']))
            and all(r['source'].endswith('/details/' + r['id']) and instant(r['checkedAt']) <= instant(d['checkedAt'])
                    and unique(r['groups']) for r in d['records']))


def albums(d):
    from import_checks import count, unique
    records = d['releases']
    return (bool(unique(r['id'] for r in records)) and len({r['release-group']['id'] for r in records}) == 1
            and all(r['media'] and all(count(m['position']) == i and count(m['track-count'])
                                       for i, m in enumerate(r['media'], 1)) for r in records))


def markets(d):
    from import_checks import count, unique
    if not unique((m['city'], m['name']) for m in d['markets']):
        return False
    for m in d['markets']:
        start, end = date.fromisoformat(m['start']), date.fromisoformat(m['end'])
        if (time.fromisoformat(m['opens']) >= time.fromisoformat(m['closes'])
                or any(not start <= day <= end or day.isoweekday() % 7 != count(m['weekday'])
                       for day in [start, end, *unique(map(date.fromisoformat, m['exceptions']))])):
            return False
    return True


def radar(d):
    from import_checks import count, instant, unique
    if not unique(r['id'] for r in d['studies']):
        return False
    for r in d['studies']:
        west, south, east, north = r['bounds']
        tile = f'NASADEM_HGT_n{math.floor(south):02}w{-math.floor(west):03}'
        a, b = map(instant, r['dates'])
        if (not a < b or r['granule'] != tile or not count(r['width']) or not count(r['height'])
                or not r['places'] or not all(west <= x <= east and south <= y <= north for x, y in r['places'].values())):
            return False
    return True


def maps(d):
    from import_checks import unique
    if not unique(r['id'] for r in d['records']):
        return False
    for r in d['records']:
        prefix = {25000: 'HTDP25K', 63360: 'HTDP63360K'}[r['scale']]
        # A sheet may span several quadrants and two survey years.
        key = r['id']
        if (not key.startswith(prefix + r['sheet'][:3]) or not key.endswith('TIFF')
                or not any('_' + year in key for year in (r['year'].split('-')[0], r['year'][:2] + r['year'][-2:]))):
            return False
    return True


def workplace(d):
    from import_checks import count, unique
    unique(r['url'] for r in d.values())
    # Annual publications can revise earlier counts. Each owns its own window.
    return (bool(d) and all(date.fromisoformat(r['asOf']).year > int(year)
                           and set(r['years']) == {str(y) for y in range(int(year)-4, int(year)+1)}
                           and all(len(row) == 7 and all(count(v) >= 0 for v in row) for row in r['years'].values())
                           for year, r in d.items()))


def plate(d):
    c = d['calibration']
    # Width and height are arcseconds, radius is half the diagonal in degrees.
    width, height = c['width_arcsec'], c['height_arcsec']
    return (0 <= c['ra'] < 360 and -90 <= c['dec'] <= 90 and width > 0 and height > 0
            and c['pixscale'] > 0 and math.isclose(math.hypot(width, height) / 7200, c['radius'], rel_tol=1e-6))


def case_dates(d):
    from import_checks import unique
    if not unique(r['id'] for r in d['cases']):
        return False
    for r in d['cases']:
        reviewed = date.fromisoformat(r['reviewed'])
        if reviewed > date.fromisoformat(d['reviewed']) or not r['events']:
            return False
        # Month-only observations do not identify a particular day.
        previous = ''
        for event in r['events']:
            raw = event['date']
            day = date.fromisoformat(raw + '-01' if len(raw) == 7 else raw)
            if day > reviewed or previous[:len(raw)] > raw:
                return False
            previous = raw
    return True


CHECKS = {
    'platesolvelab/data/example.json': ('sky coordinates, field size and angular radius', plate),
    'scamtrace/data/cases.json': ('case IDs, dated events and review cutoffs', case_dates),
    'civiclookup/data/election-2025.json': ('district votes, rejected ballots and published turnout', election),
    'webhistory/data.json': ('crawl dates, percentile order and desktop and mobile samples', web_metrics),
    'springclock/data/seasons.json': ('regional calendar summaries against all three source totals', seasons),
    'tariffxray/catalog.json': ('calculator charges against final CRTC rates by market', tariffs),
    'arttimeline/data/collection.json': ('provider and object IDs and artwork dates', art),
    'arttimeline/data/mac.json': ('museum object IDs and artwork dates', art),
    'arttimeline/data/colours.json': ('public domain status, object IDs and colour ranges', colours),
    'maplelabel/labelcompare/data/examples.json': ('product barcodes against requested and returned codes', labels),
    'disclosureatlas/data/edition.json': ('featured case, related cases and supporting references', disclosure),
    'ghostlinks/cases.json': ('archive dates, original addresses and redirect chains', replays),
    'streamatlas/data/stations.json': ('radio queries, limits and unique station IDs', streams),
    'mediaechoes/data/reels.json': ('film source links and review dates', reels),
    'formatshift/data/opening.json': ('album identity, disc positions and track counts', albums),
    'marketweekend/config.json': ('market hours, weekdays and exceptions', markets),
    'radarscenes/data/terrain/index.json': ('study locations, terrain tile and date pair', radar),
    'mapeditions/catalogue.json': ('map scale, year and sheet against scan IDs', maps),
    'workplacesafety/bc.json': ('annual report windows and measure counts', workplace),
}
