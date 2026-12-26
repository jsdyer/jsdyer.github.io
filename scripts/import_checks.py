"""Reconcile selected published snapshots in memory. Never fetch a second file."""
from collections import Counter
from data_integrity import SPECTRUM_KINDS
from datetime import date, datetime, timezone
import hashlib
import json
import math
import re
from urllib.parse import urlsplit

from snapshot_imports import CHECKS as SNAPSHOT_CHECKS
from verification_imports import CHECKS as VERIFICATION_CHECKS
from curated_imports import CHECKS as CURATED_CHECKS
from community_imports import CHECKS as COMMUNITY_CHECKS
from inventory_imports import CHECKS as INVENTORY_CHECKS
from reference_imports import CHECKS as REFERENCE_CHECKS
from regional_imports import CHECKS as REGIONAL_CHECKS
from resource_imports import CHECKS as RESOURCE_CHECKS
from series_imports import CHECKS as SERIES_CHECKS
from continuity_imports import CHECKS as CONTINUITY_CHECKS
from reference_imports import review_issues
from archive_imports import CHECKS as ARCHIVE_CHECKS
from economic_imports import CHECKS as ECONOMIC_CHECKS
from nature_imports import CHECKS as NATURE_CHECKS
from network_imports import CHECKS as NETWORK_CHECKS
from public_imports import CHECKS as PUBLIC_CHECKS
from record_imports import CHECKS as RECORD_CHECKS
from transport_imports import CHECKS as TRANSPORT_CHECKS
from record_imports import BREACHES, LABOUR, MEMBER_INDEX, labour_issues
from history_imports import CHECKS as HISTORY_CHECKS
from large_imports import CHECKS as LARGE_CHECKS
from edition_imports import CHECKS as EDITION_CHECKS
from popular_imports import CHECKS as POPULAR_CHECKS
from expansion_imports import CHECKS as EXPANSION_CHECKS


REGIONS = set('AB BC MB NB NL NS NT NU ON PE QC SK YT'.split())


def count(n):
    # A boolean or a numeric string must not mask a missing count.
    if type(n) is not int or n < 0:
        raise ValueError('invalid count')
    return n


def unique(values):
    seen = set()
    for value in values:
        if not value or value in seen:
            raise ValueError('missing or repeated identifier')
        seen.add(value)
    return seen


def digest(value):
    return bool(re.fullmatch('[0-9a-f]{64}', value))


def facilities(d):
    rows = d['sources']
    return (bool(unique(row['id'] for row in rows))
            and sum(count(row['records']) for row in rows) == count(d['records']))


def retained_sources(d, key):
    rows = d['sources']
    ids = unique(row['id'] for row in rows)
    if key == 'rows':
        retained = {r['id'] for r in rows if r['retained']}
    else:
        retained = {r['id'] for r in rows if r['check_status'] == 'retained'}
    # A retained capture still counts, but it must be labelled as such.
    return (bool(ids) and unique(d['retained_sources']) == retained
            and sum(count(row[key]) for row in rows) == count(d['record_count']))


def toronto(d):
    # The importer writes all 16 first-hex-digit buckets, including empty ones.
    return (unique(d['shards']) == {f'toronto-capture/{i:x}.json' for i in range(16)}
            and 0 < count(d['record_count']) <= count(d['row_count'])
            and digest(d['sha256']))


def surrey(d):
    matched = count(d['matched_ids'])
    reports = count(d['report_ids'])
    unassigned = count(d['unassigned_rows'])
    return (matched <= count(d['directory_ids']) <= count(d['directory_rows'])
            and matched <= reports and reports - matched <= unassigned
            and unassigned + matched <= count(d['record_count']))


def charging(d):
    stations = unique(r['id'] for r in d['records'])
    return (len(stations) == count(d['recordCount'])
            and len(stations) + count(d['excludedCoordinates']) == count(d['sourceRecords']))


def donations(d):
    # Never add the submitted and reviewed amounts together. Match each group
    # to the correct version, province and file, even if national counts match.
    shards = d['source_shards']
    unique(s['file'] for s in shards)
    unique((s['version'], s['province'], s['sha256']) for s in shards)
    expected = {(s['version'], s['province'], s['sha256']): count(s['count']) for s in shards}
    actual = Counter()
    unique(r['id'] for r in d['records'])
    for r in d['records']:
        rows = count(r['rows'])
        if (rows != sum(map(count, r['distribution'].values()))
                or any(type(r[k]) is not int for k in ('amount_cents', 'monetary_cents', 'nonmonetary_cents'))
                or r['amount_cents'] != r['monetary_cents'] + r['nonmonetary_cents']):
            return False
        actual[r['version'], r['province'], r['shard_sha256']] += rows
    return (all(digest(s['sha256']) for s in shards) and dict(actual) == expected
            and sum(actual.values()) == count(d['total_records']))


def files(rows, key, expected):
    return (bool(unique(r['file'] for r in rows))
            and sum(count(r[key]) for r in rows) == count(expected))


def spectrum(d):
    regions = d['tx_by_region']
    return (set(regions) == REGIONS and all(count(n) for n in regions.values())
            and digest(d['bands_sha256']) and count(d['csv_bytes']) > 0)


def atlas(d):
    if set(d['imports']) != SPECTRUM_KINDS:
        return False
    for kind, info in d['imports'].items():
        # The original national sources must still cover every region.
        # More specialized files can be empty, for example maritime in SK.
        sizes = [count(n) for n in info['regions'].values()]
        if (not digest(info['csvSha256']) or set(info['regions']) != REGIONS
                or not sum(sizes) or (kind in ('fixed', 'terrestrial') and not all(sizes))):
            return False
    for shard in d['shards']:
        kind, province = shard['kind'], shard['province']
        info = d['imports'][kind]
        if (shard['file'] != f'{kind}-{province.lower()}.json'
                or shard['extractDate'] != info['extractDate']
                or shard['csvSha256'] != info['csvSha256']):
            return False
    return True


def catalogue(d):
    if not digest(d['checks']['idSha256']):
        return False
    for key, prefix in [('index', 'index'), ('shards', 'records')]:
        names = d[key]
        if not names or names != [f'{prefix}-{i}.json.gz' for i in range(len(names))]:
            return False
    return True


def contracts(rows):
    # An edit can only concern a disclosure present on both dates. The tool
    # itself replays the source fields. Here we check its published index.
    if not isinstance(rows, list) or not rows:
        return False
    previous, prior = 0, ''
    for i, row in enumerate(rows):
        stamp = row['captured_at']
        when = datetime.strptime(stamp, '%Y-%m-%dT%H:%M:%SZ')
        fingerprint = row['records_sha256']
        expected = when.strftime('archive/%Y-%m/%Y%m%dT%H%M%SZ-') + fingerprint[:12] + '.json.gz'
        total, added, removed, changed = (count(row[k]) for k in ('count', 'added', 'removed', 'changed'))
        if (stamp <= prior or row['file'] != expected or not digest(fingerprint) or not digest(row['sha256'])
                or row['initial'] is not (i == 0) or not total
                or total != previous + added - removed or changed > total - added):
            return False
        # The exporter samples changes first, then arrivals and departures.
        examples = row['examples']
        unique(e['id'] for e in examples)
        kinds = (['changed'] * min(12, changed) + ['added'] * min(12, added)
                 + ['removed'] * min(12, removed))[:12]
        if [e['kind'] for e in examples] != kinds:
            return False
        previous, prior = total, stamp
    return True


def canopy(d):
    cities = d['cities']
    # A city can disappear while a recomputed grand total still balances.
    if not {'vancouver', 'montreal', 'halifax', 'edmonton'} <= set(cities):
        return False
    unique(c['source'] for c in cities.values())
    day = date.fromisoformat(d['checked_at'])
    return (all(date.fromisoformat(c['checked_at']) == day and count(c['count']) > 0
                for c in cities.values())
            and sum(c['count'] for c in cities.values()) == count(d['count']))


def border(d):
    rows = d['records']
    crossings = unique(r['crossing'] for r in rows)
    if not crossings or crossings & unique(d['missing_current']):
        return False
    for row in rows:
        if row['id'] != f"Current report:{row['crossing']}:{row['reported_at']}":
            return False
        for traffic in (row, row['commercial']):
            lo, hi = traffic['lower'], traffic['upper']
            status = traffic['status']
            if status in ('missing', 'closed'):
                if lo is not None or hi is not None:
                    return False
            elif status == 'censored':
                if (count(lo), count(hi)) != (0, 5):
                    return False
            elif status != 'numeric' or count(lo) != count(hi) or lo > 1440:
                return False
    payload = json.dumps(rows, sort_keys=True, ensure_ascii=False, separators=(',', ':'), allow_nan=False)
    return hashlib.sha256(payload.encode()).hexdigest() == d['records_sha256']


def instant(value):
    stamp = datetime.fromisoformat(value.replace('Z', '+00:00'))
    if stamp.tzinfo is None:
        raise ValueError('missing timezone')
    return stamp.astimezone(timezone.utc)


def care(d):
    if not retained_sources(d, 'record_count'):
        return False
    checked = {}
    for row in d['sources']:
        if row['check_status'] not in ('reviewed', 'retained', 'verified') or not row['record_count']:
            return False
        if 'finder_comparison' in row:
            comparison = row['finder_comparison']
            if (row['id'] != 'mb' or row['check_status'] != 'retained'
                    or row.get('check_failed_at') != 'short_inventory'
                    or not count(comparison['matched']) <= count(comparison['open']) <= count(comparison['reported'])
                    or comparison['matched'] > row['record_count']):
                return False
        checked[row['id']] = instant(row['checked_at'])
    if not {code.lower() for code in REGIONS} <= set(checked):
        return False
    # The batch starts before some provincial requests finish. The true
    # collection-wide check date is the oldest included check, even on retry.
    reviews = d['reviewed_sources']
    if (set(reviews) != {r['id'] for r in d['sources'] if r['check_status'] == 'reviewed'}
            or any(instant(when) != checked[key] for key, when in reviews.items())):
        return False
    automatic = [when for key, when in checked.items() if key not in reviews]
    return (instant(d['checked_at']) == min(checked.values())
            and instant(d['automated_checked_at']) == min(automatic))


def ontario_phones(d):
    instant(d['phone_checked_at'])
    return count(d['phone_matches']) > 0 and d['phone_failed_at'] is None


def import_trail(d):
    years = d['trade_years']
    checked_year = instant(d['checked_at']).year
    profiles, pairs = count(d['product_count']), count(d['product_year_count'])
    if (not years or any(not 1000 <= count(y) <= checked_year for y in years)
            or sorted(set(years)) != years or years[-1] != count(d['latest_year'])
            or not 0 < profiles <= pairs <= len(years) * profiles):
        return False
    # A code may exist in only one release. Do not require a dense panel.
    if 'products_by_year' in d:
        totals = d['products_by_year']
        if (set(totals) != {str(y) for y in years} or sum(map(count, totals.values())) != pairs
                or max(totals.values()) > profiles):
            return False
    if 'list_counts' in d:
        # Raw importer code counts include unpublished profiles. Labels can
        # be missing and one importer can be listed under several origins.
        if set(d['list_counts']) != {str(y) for y in years}:
            return False
        for year, row in d['list_counts'].items():
            if (count(row['labels']) > count(row['codes']) or d['products_by_year'][year] > row['codes']
                    or not count(row['national']) or not count(row['origins'])):
                return False
    return True


def business_bench(d):
    profiles, cohorts = count(d['industry_count']), count(d['regional_cohorts'])
    if not 1000 <= count(d['year']) <= instant(d['checked_at']).year or not 0 < profiles <= cohorts:
        return False
    # Earlier summaries only expose the two headline figures. The regional
    # count includes Canada once per industry, plus published subgroups.
    if 'cohorts_by_area' in d:
        areas = d['cohorts_by_area']
        return (areas['00'] == profiles and all(re.fullmatch('[0-9]{2}', k) for k in areas)
                and sum(map(count, areas.values())) == cohorts and max(areas.values()) <= profiles)
    # Seventeen ISED area codes were possible in the older summaries.
    return cohorts <= profiles * 17


def processing_history(d):
    programs = d['programs']
    observed = instant(d['latestObservedAt'])
    issued = date.fromisoformat(d['latestSourceDate'])
    if (not isinstance(programs, dict) or not {'visitor-outside-canada', 'supervisa', 'study', 'work'} <= set(programs)
            or not digest(d['latestHash']) or not count(d['captureCount']) or not count(d['seriesCount'])
            or issued > observed.date() or observed > instant(d['checkedAt'])):
        return False
    if 'programStats' not in d:
        return True
    stats = d['programStats']
    if (set(stats) != set(programs) or stats['visitor-outside-canada']['issued'] != d['latestSourceDate']):
        return False
    # Permit programs can be issued on different days. Unavailable estimates
    # are still present in the feed, unlike absent country/program pairs.
    for row in stats.values():
        if (date.fromisoformat(row['issued']) > observed.date() or not count(row['rows'])
                or count(row['numbered']) + count(row['unavailable']) != row['rows']):
            return False
    return sum(row['rows'] for row in stats.values()) == d['seriesCount']


def month_index(label):
    first = date.fromisoformat(label + '-01')
    if first.isoformat()[:7] != label:
        raise ValueError('invalid month')
    return first.year * 12 + first.month


def period_index(label):
    if len(label) == 7:
        return month_index(label)
    if len(label) == 10:
        return date.fromisoformat(label).toordinal()
    return instant(label).timestamp()


def reviewed_camping_gaps(row):
    # See docs/audits/camp-calendar-2026-12-18.md. Only this exact archive
    # was reviewed. The seal includes all saved editions and their dates.
    return (row.get('archive_sha256') == 'bf70fc92aa12da835ffd45935da4bb8d65c39854763977cf2a29cb54a95af386'
            and row.get('newly_blank') == 12 and row.get('rows') == 1469 and row.get('periods') == 14
            and (row.get('first'), row.get('last')) == ('2011-01', '2024-01')
            and row.get('unit') == 'extra days ahead'
            and row.get('feed') == 'https://coolcode.ca/campcalendar/data/weekends.json')


# Review evidence in docs/audits/world-bank-2026-12-21.md. Each checksum
# covers all dated editions. A later release cannot inherit this decision.
REVIEWED_WDI = {
    'annualcpi': (
        '17a08a350178ab28a4494b0ac41d3a79d11c02bfada0885cdc568e877bee2b13',
        'https://api.worldbank.org/v2/en/indicator/FP.CPI.TOTL.ZG?downloadformat=csv',
        '% per year', '1960-01', '2025-01', 66, 11557, 12),
    'manufacturing': (
        '2b5bf68e097e2b123c8f035c90c27dbbe1a7025b00ac80bdc11e783f6ae4dc37',
        'https://api.worldbank.org/v2/en/indicator/NV.IND.MANF.ZS?downloadformat=csv',
        '% of GDP', '1960-01', '2025-01', 66, 10159, 86),
    'remittances': (
        '05acf969cb4d993dbba40b3157e6d95acb6ccc9553c17c0d2d8b6bb7499fc322',
        'https://api.worldbank.org/v2/en/indicator/BX.TRF.PWKR.DT.GD.ZS?downloadformat=csv',
        '% of GDP', '1970-01', '2025-01', 56, 9278, 4),
}


def reviewed_wdi_gaps(key, row):
    return (key in REVIEWED_WDI and row.get('id') == key and row.get('errors') == []
            and row.get('publisher') == 'World Bank · World Development Indicators'
            and tuple(row.get(field) for field in (
                'archive_sha256', 'feed', 'unit', 'first', 'last', 'periods', 'rows', 'newly_blank'
            )) == REVIEWED_WDI[key])


def drawers(d):
    attempted = instant(d['attempted'])
    if not d['drawers'] or not isinstance(d['errors'], list):
        return False
    errors = 0
    sealed = any('archive_sha256' in r for r in d['drawers'].values())
    for key, row in d['drawers'].items():
        if not re.fullmatch(r'[a-z][a-z0-9_-]{0,49}', key):
            return False
        if sealed and not re.fullmatch(r'[a-f0-9]{64}', row.get('archive_sha256', '')):
            return False
        if not key or key != row['id'] or not isinstance(row['errors'], list):
            return False
        errors += len(row['errors'])
        when = instant(row['attempted'])
        if (when > attempted or (not row['errors'] and not row['checked'])
                or (row['checked'] is not None and instant(row['checked']) > when)):
            return False
        # Drawers can have gaps, different cadences, and future predictions.
        # Compare like precisions and require at least one row per saved period.
        first, last = row['first'], row['last']
        periods = count(row['periods'])
        if (not 0 < periods <= count(row['rows']) or len(first) != len(last)
                or (first == last) != (periods == 1)
                or period_index(last) - period_index(first) + 1 < periods):
            return False
        if count(row.get('newly_blank', 0)) > row['rows']:
            return False
        if row.get('complete_history') and periods < count(row['minimum_periods']):
            return False
    return errors == len(d['errors']) and (bool(errors) or instant(d['checked_at']) == attempted)


def device_ledger(d):
    """Use the signed-off source accounting from the lookup readback."""
    checked = instant(d['checked_at']).date()
    sources = d['sources']
    if (count(d['verified_shards']) != 256 or not isinstance(sources, list) or
            unique(r['state'] for r in sources) != {'active', 'archived'}):
        return False
    total = 0
    for r in sources:
        state = r['state']
        fmt = 'json' if state == 'active' else 'xml'
        base = 'https://health-products.canada.ca/api/medical-devices/'
        if (r['url'] != base + f'licence/?state={state}&type=json&lang=en'
                or r['identifiers'] != base + f'deviceidentifier/?state={state}&type={fmt}'
                or not count(r['licences']) or date.fromisoformat(r['latest']) > checked):
            return False
        # An active licence can have archived identifiers. Compare source
        # identifiers to distinct (identifier, licence, source) links.
        linked, matches = count(r['links']), count(r['matched_rows'])
        if (not linked or matches != linked + count(r['repeated_rows'])
                or count(r['identifier_rows']) != matches + count(r['blank_rows']) + count(r['unmatched_rows'])):
            return False
        total += linked
    return count(d['links']) == total


# Independent reference pairs for Table 14-10-0063-01. A change of province,
# average or median can preserve every count while changing the result.
WAGE_SERIES = {
    'CA': (2132579, 2132581), 'NL': (2135999, 2136001), 'PE': (2139419, 2139421),
    'NS': (2142839, 2142841), 'NB': (2146259, 2146261), 'QC': (2149679, 2149681),
    'ON': (2153099, 2153101), 'MB': (2156519, 2156521), 'SK': (2159939, 2159941),
    'AB': (2163359, 2163361), 'BC': (2166779, 2166781)
}


def hourly_wages(d):
    areas = d['areas']
    checked = date.fromisoformat(d['checked'])
    through = checked.year * 12 + checked.month
    if set(areas) != set(WAGE_SERIES) or type(d.get('fallback', False)) is not bool:
        return False
    for code, pair in WAGE_SERIES.items():
        if set(areas[code]) != {'average', 'median'}:
            return False
        for name, vector in zip(('average', 'median'), pair):
            series = areas[code][name]
            rates = series['rates']
            if count(series['vector']) != vector or not isinstance(rates, dict) or len(rates) < 60:
                return False
            # Suppressed rates are omitted from the public file. The collector
            # checks continuity against all 160 months before that omission.
            if any(month_index(m) > through or type(n) not in (int, float) or not math.isfinite(n)
                   or n <= 0 for m, n in rates.items()):
                return False
            if through - max(map(month_index, rates)) > 3:
                return False
    return True


def grocery_watch(d):
    if count(d['schema']) != 1:
        return False
    for key, source in [('index', 'https://vynn.ai/index/weekly'),
                        ('week', 'https://grocerypulse.ca/free-data/basket-totals.csv'),
                        ('month', 'https://grocerypulse.ca/free-data/basket-totals-monthly.csv')]:
        entry = d[key]
        rows = entry['rows']
        if not rows or type(entry['fallback']) is not bool or entry['source'] != source:
            return False
        checked = date.fromisoformat(entry['accessed'])
        dates = [date.fromisoformat(row['date']) for row in rows]
        if dates != sorted(dates) or dates[-1] > checked:
            return False
        if key == 'index':
            unique(dates)
            for row in rows:
                val = row['value']
                if type(val) not in (int, float) or not 0 < val < 10000 or type(row['setup']) is not bool:
                    return False
                if row['items'] is not None and not count(row['items']):
                    return False
                if row['change'] is not None and not re.fullmatch(r'[+−-]?\d+(\.\d+)?%', row['change']):
                    return False
        else:
            unique((r['date'], r['slug'], r['chain']) for r in rows)
            for stamp, r in zip(dates, rows):
                if (not all(isinstance(r[k], str) and r[k].strip() for k in ('slug', 'chain', 'city'))
                        or date.fromisoformat(r['through']) > stamp or month_index(r['month']) > stamp.year * 12 + stamp.month
                        or not 0 < count(r['cents']) < 10000000 or type(r['low']) is not bool
                        or count(r['observed']) + count(r['estimated']) != 50
                        or r['result'] not in ('not_compared', 'lowest', 'too_close_to_call')):
                    return False
    return True


def price_atlas(d):
    months, products, coverage = d['months'], d['products'], d['coverage']
    areas = set(d['groups'])
    if (not isinstance(months, list) or not months or not products or set(coverage) != areas
            or not (REGIONS | {'CA'}) <= areas):
        return False
    start = month_index(months[0])
    if any(month_index(m) != start + i for i, m in enumerate(months)):
        return False
    unique(p['name'] for p in products)
    vectors = unique(v for p in products for v in p['vectors'].values())
    if not all(re.fullmatch(r'v[0-9]+', v) for v in vectors):
        return False
    # Recompute the published span and product count from numeric values.
    # Late entry, full suppression and unavailable regions all use nulls.
    first, last, totals = {}, {}, Counter()
    observed = 0
    # A vector needs at least one row. After its first numeric value the
    # source supplies an entry every month, including any suppressions.
    minimum_rows = len(vectors)
    for row in products:
        before = observed
        if (row['id'] != row['vectors']['CA'] or set(row['regions']) != areas
                or not set(row['vectors']) <= areas):
            return False
        for code, prices in row['regions'].items():
            if not isinstance(prices, list) or len(prices) != len(months):
                return False
            seen = False
            for i, price in enumerate(prices):
                if price is None:
                    continue
                if type(price) not in (int, float) or not math.isfinite(price) or price <= 0:
                    return False
                if not seen:
                    if code not in row['vectors']:
                        return False
                    minimum_rows += len(months) - i - 1
                    totals[code] += 1
                    first[code] = min(first.get(code, i), i)
                    seen = True
                observed += 1
                last[code] = max(last.get(code, i), i)
        if observed == before:
            return False
    for code, meta in coverage.items():
        if (count(meta['products']) != totals[code]
                or meta['status'] != ('published' if totals[code] else 'unavailable')
                or meta['first'] != (months[first[code]] if totals[code] else None)
                or meta['last'] != (months[last[code]] if totals[code] else None)):
            return False
    # Padded nulls before a vector starts and areas with no vector are not
    # source rows. Only the importer can count explicitly unavailable rows.
    if 'integrity' in d:
        stats = d['integrity']
        return (digest(stats['csvSha256']) and stats['latestMonth'] == months[-1]
                and count(stats['seriesCount']) == len(vectors)
                and count(stats['observedRows']) == observed
                and count(stats['sourceRows']) == observed + count(stats['unavailableRows'])
                and minimum_rows <= stats['sourceRows'] <= len(months) * len(vectors))
    return True


# Key by exact probe path. Other collections in the same tool often have
# entirely different units, particularly records versus distinct identifiers.
DOCUMENTS = 'documenttrail/data/status.json'
CARE = 'carecompass/data/status.json'
DRAWERS = 'datadrawer/data/status.json'
CHECKS = {
    'deviceledger/data/status.json': ('device identifier links, repeated records and 256 lookup files', device_ledger),
    DRAWERS: ('collection IDs, dates, period and row counts, and archive checksum format', drawers),
    'priceatlas/work-time/hourly.json': ('provincial wage vectors, months and positive hourly rates', hourly_wages),
    'priceatlas/grocery-watch/data.json': ('Vynn release dates and GroceryPulse 50-item baskets by date, market and chain', grocery_watch),
    'priceatlas/snapshot.json': ('price vectors, monthly observations and geographic coverage', price_atlas),
    'importtrail/data/status.json': ('trade years and product counts', import_trail),
    'processinghistory/data/index.json': ('processing time releases and program counts', processing_history),
    'businessbench/data/status.json': ('industry profiles and regional counts', business_bench),
    'contractpatterns/data/history.json': ('contract capture identities and disclosure changes', contracts),
    'canopycensus/data/index.json': ('tree inventory cities, dates and totals', canopy),
    'borderpulse/data/current.json': ('crossing identities, wait ranges and report fingerprint', border),
    DOCUMENTS: ('document refresh status',
        lambda d: isinstance(d['documents'], dict) and bool(d['documents'])
        and isinstance(d['errors'], list)),
    'spectrum-explorer/data/status.json': ('transmitter regions and band fingerprint', spectrum),
    'spectrumatlas/manifest.json': ('map file regions, source dates and fingerprints', atlas),
    'datasetexplorer/data/manifest.json': ('catalogue file sequence and ID fingerprint', catalogue),
    'carecompass/data/ontario-phone-status.json': ('Ontario child care phone lookup and last successful check',
                                                    ontario_phones),
    CARE: ('child care regions, source dates and retained counts', care),
    'waitatlas/data/status.json': ('wait time source totals and retained captures',
                                   lambda d: retained_sources(d, 'rows')),
    'carehomeatlas/data/status.json': ('care home source identifiers and counts', facilities),
    'schoolcompass/data/status.json': ('school source identifiers and counts', facilities),
    'tradelicence/data/status.json': ('licence source identifiers and counts', facilities),
    'schoolcompass/data/catchment-status.json': ('school catchment layers and totals',
        lambda d: bool(unique((r['district'], r['level']) for r in d['layers']))
        and sum(count(r['records']) for r in d['layers']) == count(d['records'])),
    'inspectiontrail/data/toronto-status.json': ('Toronto inspection files and establishment totals', toronto),
    'inspectiontrail/data/surrey-status.json': ('Surrey inspection matches and unmatched reports', surrey),
    'waternotice/data/status.json': ('water notice source totals',
        lambda d: sum(map(count, d['source_counts'].values())) == count(d['record_count'])),
    'chargegaps/data/afdc.json': ('charging station IDs and coordinate exclusions', charging),
    'donationradar/data/current.json': ('contribution counts and amounts by version and province', donations),
    'registrationcheck/data/status.json': ('registration status totals',
        lambda d: sum(map(count, d['status_counts'].values())) == count(d['record_count'])),
    'atip/data/manifest.json': ('access request monthly totals and archive files',
        lambda d: files(d['shards'], 'records', d['total'])
        and sum(map(count, d['countsByMonth'].values())) == d['total']),
    'atip/atippopularity/data/manifest.json': ('request package files and row counts',
        lambda d: files(d['chunks'], 'rows', d['rows'])),
    'briefings/data/manifest.json': ('briefing files and record counts',
        lambda d: files(d['shards'], 'rows', d['records'])),
    'strangeskies/data/manifest.json': ('aviation files and record counts',
        lambda d: files(d['shards'], 'count', d['total'])),
    'auroratrace/data/archive.json': ('storm dates, files and measurement counts',
        lambda d: bool(unique(r['date'] for r in d['nights'])) and files(d['nights'], 'count', d['count'])),
}
for additions in (VERIFICATION_CHECKS, POPULAR_CHECKS, EXPANSION_CHECKS, EDITION_CHECKS, LARGE_CHECKS, HISTORY_CHECKS, ARCHIVE_CHECKS, ECONOMIC_CHECKS, NATURE_CHECKS,
                  NETWORK_CHECKS, PUBLIC_CHECKS, RECORD_CHECKS, TRANSPORT_CHECKS,
                  COMMUNITY_CHECKS, INVENTORY_CHECKS, REFERENCE_CHECKS, REGIONAL_CHECKS,
                  RESOURCE_CHECKS, SERIES_CHECKS, CONTINUITY_CHECKS, CURATED_CHECKS, SNAPSHOT_CHECKS):
    if CHECKS.keys() & additions.keys():
        raise ValueError('Duplicate published import rule')
    CHECKS.update(additions)

SUPPORTED = {path.split('/')[0] for path in CHECKS}


def import_rule(tool_id, url):
    """Only report a file check on a tool that actually runs it."""
    path = urlsplit(url).path.lstrip('/')
    # Notice Garage reads its index from Recall Radar. The file is shared,
    # but the make and campaign checks still apply.
    if (path.split('/')[0] == tool_id or (tool_id == 'noticegarage' and path == MEMBER_INDEX)
            or (tool_id == 'doctorcompass' and path == 'directory/doctorcompass/config.json')
            or (tool_id == 'harbournow' and path == 'portwindow/data/status.json')):
        return CHECKS.get(path)


def check_import(tool_id, url, document):
    """Return static review prompts. Do not copy downloaded field values to Admin."""
    path = urlsplit(url).path.lstrip('/')
    rule = import_rule(tool_id, url)
    if not rule:
        return []
    label, check = rule
    try:
        if check(document):
            if path == 'warningreplay/data/polar.json' and document['status'] != 'ok':
                if not document['samples']:
                    return ['BarentsWatch has no verified polar low check yet. The alert count is unknown.']
                return ['The latest BarentsWatch check failed. The replay retains earlier observations.']
            if path in REFERENCE_CHECKS and tool_id != 'harbournow':
                return review_issues(path, document)
            if path == LABOUR:
                return labour_issues(document)
            if path == BREACHES and document['opcStatus'] != 'current':
                return ['Privacy Commissioner news could not be refreshed. The breach tracker is checked separately.']
            if path == 'atipdecisions/data/current.json' and document['coverage_complete'] is False:
                n, advertised = len(document['records']), document['source_reported_count']
                return [f'{n:,} distinct decisions. The source lists {advertised:,}. Check for repeated listings across pages.']
            if path == CARE:
                # A safety stop preserves the last complete count, masking the
                # rejected download in a comparison of published totals alone.
                # Never pass through source error text, URLs or provider data.
                failures = {('mb', 'short_inventory'): 'Manitoba returned too few listings',
                            ('sk', 'interactive_registry'): 'Saskatchewan changed its registry'}
                issues = []
                for source in document['sources']:
                    if source['check_status'] != 'retained':
                        continue
                    reason = failures.get((source['id'], source.get('check_failed_at')))
                    if reason:
                        kept = source['record_count']
                        day = instant(source['checked_at']).date().isoformat()
                        if 'finder_comparison' in source:
                            match = source['finder_comparison']
                            reason = (f"Manitoba returned {match['open']:,} open listings. "
                                      f"{kept - match['matched']:,} earlier IDs were absent. "
                                      "Absence does not confirm closure")
                        issues.append(f'{reason}. Kept {kept:,} listings verified {day} UTC.')
                return issues
            if path == DRAWERS:
                issues = []
                if document['errors']:
                    issues.append(f"Data Drawer collection errors · {len(document['errors'])}")
                gaps = {k: r['newly_blank'] for k, r in document['drawers'].items()
                        if r.get('newly_blank') and not (k == 'campdays' and reviewed_camping_gaps(r))
                        and not reviewed_wdi_gaps(k, r)}
                if gaps:
                    examples = ', '.join(sorted(gaps)[:4])
                    issues.append(f"Previously numeric readings now blank ({sum(gaps.values())}) · {examples}")
                return issues
            if path == DOCUMENTS and document['errors']:
                errors = document['errors']
                blocked = sum(isinstance(e, str) and e.endswith('HTTP Error 403: Forbidden') for e in errors)
                detail = ' · ' + str(blocked) + ' requests denied (HTTP 403)' if blocked else ''
                return [f"Document refresh errors · {len(errors)}{detail}"]
            return []
    except (AttributeError, IndexError, KeyError, TypeError, ValueError, ArithmeticError, RecursionError, StopIteration):
        pass
    return ['Check ' + label]
