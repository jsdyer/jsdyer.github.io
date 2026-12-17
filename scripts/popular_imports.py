"""Check public stop, business and import snapshots without fetching source archives."""
from datetime import date, datetime
from hashlib import sha256
import json
import re
from zoneinfo import ZoneInfo


STOPS = 'carecompass/data/boarding-stops.json'
CONTEXT = 'mainstreetcensus/data/context.json'
ORIGINS = 'importtrail/data/origin-status.json'
TRANS_LINK = 'https://gtfs-static.translink.ca/gtfs/google_transit.zip'
NOTICE = ('Route and arrival data used in this product or service is provided by permission of TransLink. '
          'TransLink assumes no responsibility for the accuracy or currency of the Data used in this product or service.')
CIMT = 'https://www150.statcan.gc.ca/n1/pub/71-607-x/2021004/zip/CIMT-CICM_Imp_{}.zip'
PROVINCES = set('10 11 12 13 24 35 46 47 48 59 60 61 62'.split())
POPULATION = {'17100142': ('2016', 'census subdivision'),
              '17100135': ('2016', 'census metropolitan area and census agglomeration'),
              '17100155': ('2021', 'census subdivision'),
              '17100148': ('2021', 'census metropolitan area and census agglomeration')}


def stop_digest(d):
    # The TransLink archive hash and the digest of the published rows serve
    # different purposes. Only the latter can be recomputed from this probe.
    fields = ('source', 'version', 'sha256', 'through', 'checked', 'count', 'stops')
    payload = json.dumps([d[k] for k in fields], ensure_ascii=False, allow_nan=False, separators=(',', ':'))
    return sha256(payload.encode()).hexdigest()


def boarding_stops(d, today=None):
    from import_checks import count, digest, instant
    local = ZoneInfo('America/Vancouver')
    checked = instant(d['checked']).astimezone(local).date()
    # A retained snapshot may still have the right count after the service
    # calendar expires. The browser disables nearby stops after the last day.
    if (d['source'] != TRANS_LINK or d['source_notice'] != NOTICE or not d['version'].strip()
            or not digest(d['sha256']) or not count(d['count']) == len(d['stops']) >= 6000
            or date.fromisoformat(d['through']) < max(checked, today or datetime.now(local).date())
            or stop_digest(d) != d['digest']):
        return False
    ids, codes = set(), set()
    for key, code, name, lat, lon in d['stops']:
        # Multiple bays can legitimately share a display name.
        if (not re.fullmatch('[0-9]+', key) or key in ids or not name.strip()
                or not re.fullmatch('[0-9]{5}', code) or code in codes
                or type(lat) is not int or not 48_000_000 < lat < 50_000_000
                or type(lon) is not int or not -124_000_000 < lon < -121_000_000):
            return False
        ids.add(key)
        codes.add(code)
    return True


def population_keys(year, values):
    from import_checks import count
    # The business snapshots switched census geography in June 2022. A
    # familiar municipal code under a different vintage is a different key.
    vintage = '2016' if year < '2022' else '2021'
    areas, metros = set(), 0
    for key, n in values.items():
        count(n)  # A published zero survives. It cannot be used as a divisor.
        if re.fullmatch(vintage+'A0005[0-9]{7}', key):
            areas.add(key[9:11])
        elif re.fullmatch(vintage+'S0503[0-9]{3}', key):
            metros += 1
        else:
            return False
    return areas == PROVINCES and metros >= 35 and len(values)-metros >= 4900


def period_label(period):
    if not re.fullmatch('20[0-9]{2}-(06|12)', period):
        raise ValueError('Not a Canadian Business Counts period')
    return ('June ' if period.endswith('-06') else 'December ') + period[:4]


def business_context(d):
    from import_checks import count, digest, instant, unique
    today = instant(d['checked']).date()
    sources, editions, population = d['sources'], d['province'], d['population']
    products = unique(p['product'] for p in editions.values())
    if (count(d['schema']) != 1 or set(sources) != products | POPULATION.keys()
            or products & editions.keys() or len(unique(r['sha256'] for r in sources.values())) != len(sources)):
        return False
    for pid, source in sources.items():
        if (source['id'] != pid or not digest(source['sha256'])
                or date.fromisoformat(source['release']) > today):
            return False
        if pid in POPULATION:
            vintage, kind = POPULATION[pid]
            title = 'Population estimates, July 1, by '+kind+', '+vintage+' boundaries'
            if source['title'] not in (title, title+', inactive'):
                return False
    periods = unique(p['period'] for p in editions.values())
    expected = {f'{year}-{month}' for year in range(2020, 2026) for month in ('06', '12')}
    if not (expected | {'2026-06'}) <= periods:
        return False
    total = 0
    for eid, pack in editions.items():
        pid = pack['product']
        label = period_label(pack['period'])
        if (not all(re.fullmatch('33[0-9]{6}', k) for k in (eid, pid))
                or sources[pid]['title'] != 'Canadian Business Counts, without employees, '+label
                or sources[pid]['release'][:7] < pack['period'] or set(pack['areas']) != PROVINCES):
            return False
        for cells in pack['areas'].values():
            # Code 1 includes unclassified locations, so never require equality.
            if (not count(cells['1']) or len(cells) < 35
                    or any(not re.fullmatch('1|[0-9]{4}', k) for k in cells)
                    or sum(count(n) for k, n in cells.items() if k != '1') > cells['1']):
                return False
            total += len(cells)-1
    years = {period[:4] for period in periods}
    # July estimates can lag the employer edition. No carry-forward.
    if not {str(y) for y in range(2020, 2026)} <= population.keys() <= years:
        return False
    for year, values in population.items():
        if not population_keys(year, values):
            return False
        # The retained years use a fixed geographic universe within each
        # census vintage. A substituted key can leave every total unchanged.
        if '2020' <= year <= '2025':
            first = '2020' if year < '2022' else '2022'
            if values.keys() != population[first].keys():
                return False
        total += len(values)
    return count(d['count']) == total


def context_editions(d, index):
    from import_checks import instant, unique
    editions = index['editions']
    if (instant(index['context_checked']) != instant(d['checked'])
            or unique(e['id'] for e in editions) != d['province'].keys()):
        return False
    latest = max(editions, key=lambda e: e['period'])
    routes = index['benchmark_urls']
    if (not routes or routes.keys() != set(latest['benchmark_codes'])
            or any(url != 'https://coolcode.ca/businessbench/records/'+code+'/#by-revenue'
                   for code, url in routes.items())):
        return False
    for ed in editions:
        pair, industries = d['province'][ed['id']], ed['industries']
        if (ed['period'] != pair['period'] or ed['label'] != period_label(ed['period'])
                or ed['title'] != 'Canadian Business Counts, with employees, census metropolitan areas '
                                  'and census subdivisions, '+ed['label']
                or any(not re.fullmatch('[0-9]{4}', k) or not v.strip() for k, v in industries.items())):
            return False
        # Earlier NAICS definitions cannot safely feed a current financial profile.
        codes = unique(ed['benchmark_codes'])
        if ((codes and ed['period'] < '2022-12') or not codes <= routes.keys()
                or any(industries[k] != latest['industries'][k] for k in codes)):
            return False
        observed = set().union(*pair['areas'].values()) - {'1'}
        # Some editions omit up to three industries across all provinces.
        if not observed <= industries.keys() or len(industries.keys()-observed) > 3:
            return False
    return True


def origin_status(d):
    from import_checks import count, digest, instant, unique
    years, products = d['years'], count(d['product_count'])
    checked = instant(d['checked_at'])
    # These are completed calendar years in the HS 2022 family. ISED company
    # coverage is a separate release and is deliberately not a denominator.
    completed = {str(y) for y in range(2022, min(checked.year, 2027))}
    if (d['classification'] != 'HS2022' or not digest(d['index_sha256'])
            or not {'2022', '2023', '2024', '2025'} <= years.keys() <= completed):
        return False
    unique(r[field] for r in years.values() for field in ('sha256','saved_sha256'))
    pairs = annual_products = 0
    for year, row in years.items():
        rows = row['rows']
        if (count(row['year']) != int(year) or row['source'] != CIMT.format(year)
                or not digest(row['sha256']) or not digest(row['saved_sha256'])
                or set(rows) != {'hs2','hs6','hs10'}
                or not 0 < count(rows['hs2']) <= count(rows['hs6']) <= count(rows['hs10'])
                or not 0 < count(row['product_count']) <= products
                or not row['product_count'] <= count(row['all_products']) <= rows['hs6']
                or not row['product_count'] <= count(row['pairs']) <= rows['hs6']
                or count(row['all_value']) - count(row['excluded_value']) < row['product_count']
                or (row['all_products'] == row['product_count'] and row['excluded_value'])):
            return False
        annual_products += row['product_count']
        pairs += row['pairs']
    return products <= annual_products and pairs == count(d['observation_count'])


def origin_digest(index):
    # Recreate origins.encode exactly. The publisher includes one final LF.
    payload = json.dumps(index, ensure_ascii=False, sort_keys=True, allow_nan=False, separators=(',', ':'))
    return sha256((payload+'\n').encode()).hexdigest()


def origin_index(d, index):
    from import_checks import count, digest, instant, unique
    products, files, years = index['products'], index['files'], index['years']
    if (origin_digest(index) != d['index_sha256'] or instant(index['checked_at']) != instant(d['checked_at'])
            or years.keys() != d['years'].keys()
            or len(products) != count(d['product_count']) or not index['examples']):
        return False
    for key, labels in products.items():
        if (not re.fullmatch('[0-9]{6}', key) or not isinstance(labels, list) or len(labels) != 3
                or not all(isinstance(name, str) for name in labels) or not labels[0].strip()):
            return False
    # Exactly one reviewed HS4 shard for each group of HS6 keys, including
    # leading-zero codes. No URL from the remote document is fetched.
    if (files.keys() != {k[:4] for k in products} or not all(digest(h) for h in files.values())
            or len(unique(files.values())) != len(files)):
        return False
    origins = set()
    for year, countries in years.items():
        row = d['years'][year]
        if (row['pairs'] > row['product_count'] * len(countries)
                or any(not re.fullmatch('[A-Z]{2}', k) or not v.strip() for k, v in countries.items())):
            return False
        origins.update(countries)
    return all(k in products and origin in origins and label.strip() for k, origin, label in index['examples'])


CHECKS = {
    STOPS: ('TransLink calendar, stop and bay IDs, coordinates and published stop digest', boarding_stops),
    CONTEXT: ('census boundary years, provincial totals and population coverage', business_context),
    ORIGINS: ('completed customs years, HS levels, source receipts and product-origin counts', origin_status),
}

COMPANIONS = {
    CONTEXT: ('mainstreetcensus/data/editions.json',
              'matched business editions, industry codes and financial profile links', context_editions),
    ORIGINS: ('importtrail/data/origin-index.json',
              'customs index digest, release years, products, country codes and HS4 file coverage', origin_index),
}
