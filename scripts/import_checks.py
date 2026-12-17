"""Reconcile selected published snapshots in memory. Never fetch a second file."""
from collections import Counter
from datetime import date, datetime
import hashlib
import json
import re
from urllib.parse import urlsplit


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
    for kind in ('fixed', 'terrestrial'):
        info = d['imports'][kind]
        if (not digest(info['csvSha256']) or set(info['regions']) != REGIONS
                or not all(count(n) for n in info['regions'].values())):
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


# Key by exact probe path. Other collections in the same tool often have
# entirely different units, particularly records versus distinct identifiers.
DOCUMENTS = 'documenttrail/data/status.json'
CHECKS = {
    'contractpatterns/data/history.json': ('contract capture identities and disclosure changes', contracts),
    'canopycensus/data/index.json': ('tree inventory cities, dates and totals', canopy),
    'borderpulse/data/current.json': ('crossing identities, wait ranges and report fingerprint', border),
    DOCUMENTS: ('document refresh status',
        lambda d: isinstance(d['documents'], dict) and bool(d['documents'])
        and isinstance(d['errors'], list)),
    'spectrum-explorer/data/status.json': ('transmitter regions and band fingerprint', spectrum),
    'spectrumatlas/manifest.json': ('map file regions, source dates and fingerprints', atlas),
    'datasetexplorer/data/manifest.json': ('catalogue file sequence and ID fingerprint', catalogue),
    'carecompass/data/status.json': ('child care source totals and retained provinces',
                                     lambda d: retained_sources(d, 'record_count')),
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
    'atippopularity/data/manifest.json': ('request package files and row counts',
        lambda d: files(d['chunks'], 'rows', d['rows'])),
    'briefings/data/manifest.json': ('briefing files and record counts',
        lambda d: files(d['shards'], 'rows', d['records'])),
    'strangeskies/data/manifest.json': ('aviation files and record counts',
        lambda d: files(d['shards'], 'count', d['total'])),
    'auroratrace/data/archive.json': ('storm dates, files and measurement counts',
        lambda d: bool(unique(r['date'] for r in d['nights'])) and files(d['nights'], 'count', d['count'])),
}
SUPPORTED = {path.split('/')[0] for path in CHECKS}


def check_import(tool_id, url, document):
    """Return static review prompts. Do not copy downloaded field values to Admin."""
    path = urlsplit(url).path.lstrip('/')
    if path not in CHECKS or path.split('/')[0] != tool_id:
        return []
    label, check = CHECKS[path]
    try:
        if check(document):
            if path == DOCUMENTS and document['errors']:
                errors = document['errors']
                blocked = sum(isinstance(e, str) and e.endswith('HTTP Error 403: Forbidden') for e in errors)
                detail = ' · ' + str(blocked) + ' requests denied (HTTP 403)' if blocked else ''
                return [f"Document refresh errors · {len(errors)}{detail}"]
            return []
    except (AttributeError, IndexError, KeyError, TypeError, ValueError, OverflowError, RecursionError):
        pass
    return ['Check ' + label]
