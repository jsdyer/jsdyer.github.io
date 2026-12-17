"""Check published archive identities and aggregate counts without any network requests."""
from collections import Counter
from datetime import date, datetime, timedelta, timezone
import hashlib
import json
import math
import re
from urllib.parse import parse_qs, urlsplit


def number(n):
    return type(n) in (float, int) and math.isfinite(n)


def checksum(value, *, sort=False):
    raw = json.dumps(value, ensure_ascii=False, sort_keys=sort, separators=(',', ':'), allow_nan=False)
    return hashlib.sha256(raw.encode()).hexdigest()


def receipts(d, tide):
    from import_checks import count, digest, instant, unique
    first, last = instant(d['archive_began']), instant(d['last_capture'])
    forecasts = d['receipts']
    if not unique(r['id'] for r in forecasts):
        return False
    files, stations = set(), {}
    # Several observed hours can come from one observation file. Archive counts
    # also include receipts outside the rolling window visible to the browser.
    def capture(r, entity, forecast):
        stamp, path = r['captured_at'], r['file']
        at = instant(stamp)
        prefix = at.strftime('archive/%Y-%m/%Y%m%dT%H%M%SZ-')
        if not first <= at <= last or not re.fullmatch(prefix + r'[a-f0-9]{20}\.json\.gz', path):
            raise ValueError('wrong archive path or time')
        if forecast and path != prefix + r['id'] + '.json.gz':
            raise ValueError('wrong receipt')
        files.add(path)
        if tide:
            # The gauge identifier in a public request is different from its
            # display code. They should still form a one-to-one mapping.
            url = urlsplit(r['source_url'])
            gauge = re.fullmatch('/api/v1/stations/([^/]+)/data', url.path).group(1)
            kind = 'wlp' if forecast else 'wlo'
            if (parse_qs(url.query)['time-series-code'] != [kind]
                    or stations.setdefault(entity, gauge) != gauge):
                raise ValueError('station or series mismatch')
        elif entity != 'ontario':
            raise ValueError('wrong demand region')
        return at

    def point(item):
        target, value = instant(item['target']), item['value']
        if not number(value) or target.minute or target.second or target.microsecond:
            raise ValueError('invalid reading')
        if tide:
            if not -10 <= value <= 25 or type(item['reviewed']) is not bool:
                raise ValueError('invalid water level')
        else:
            # Ontario delivery hour 1 starts at midnight fixed EST, even in July.
            hour = count(item['delivery_hour'])
            start = date.fromisoformat(item['delivery_date'])
            if (not 1 <= hour <= 24 or not 0 < value < 60000
                    or target != datetime(start.year, start.month, start.day, tzinfo=timezone.utc)
                    + timedelta(hours=hour + 4)):
                raise ValueError('mismatched IESO interval')
        return target

    for r in forecasts:
        origin = capture(r, r['entity'], True)
        if (not digest(r['source_sha256']) or r['kind'] != 'forecast' or not r['items']
                or r['units'] != ('m' if tide else 'MW')):
            return False
        if tide:
            if r['provenance'] != 'prospective' or r['series'] != 'wlp' or len(r['items']) < 48:
                return False
        else:
            issued = instant(r['issued_at'])
            if issued > origin + timedelta(minutes=5) or len(r['items']) > 24:
                return False
            if r['provenance'] == 'published_archive':
                origin = issued
            elif r['provenance'] != 'prospective':
                return False
        if not tide:
            report = re.fullmatch(r'PUB_Adequacy3_(\d{8})(?:_v\d+)?\.xml',
                                  urlsplit(r['source_url']).path.split('/')[-1])
        for item in r['items']:
            if not tide and (not report or report[1] != item['delivery_date'].replace('-', '')):
                return False
            target = point(item)
            if target <= origin:
                return False
            origin = target
    for key, obs in d['observations'].items():
        entity, stamp = key.split('|')
        if not tide and not urlsplit(obs['source_url']).path.endswith('/PUB_Demand_' + obs['delivery_date'][:4] + '.csv'):
            return False
        if stamp != obs['target'] or point(obs) > capture(obs, entity, False):
            return False
    return (len(files) <= count(d['archive_count']) and len(stations) == len(set(stations.values()))
            and instant(d['collection']['checked_at']) >= last)


def gdp(d):
    from import_checks import count, unique
    prior, published = None, None
    sectors = {'goods', 'services', 'all'}
    for r in d['releases']:
        month = date.fromisoformat(r['month'] + '-01')
        current = date.fromisoformat(r['published'])
        if (month > current or current > date.fromisoformat(d['checked'])
                or prior and ((prior.replace(day=28) + timedelta(days=4)).replace(day=1) != month
                              or published >= current)):
            return False
        prior, published = month, current
        if (r['series'].keys() != sectors
                or any(len(v) != 6 or not all(map(number, v)) for v in r['series'].values())):
            return False
        if r.get('method') == 'derived':
            if r['vectors'].keys() != sectors or r['levels'].keys() != sectors:
                return False
            unique(map(count, r['vectors'].values()))
            for key, values in r['levels'].items():
                if (len(values) != 7 or not all(number(x) and x > 0 for x in values)
                        or r['series'][key] != [round((b/a - 1)*100, 1) for a, b in zip(values, values[1:])]):
                    return False
        elif 'levels' in r or 'vectors' in r:
            return False
    return bool(prior)


def watchlist(d):
    from import_checks import instant, unique
    start, end = instant(d['started_at']), instant(d['checked_at'])
    expected = {}
    for vector, series in d['series'].items():
        if str(series['definition']['vector']) != vector or not series['history']:
            return False
        # On the first check a whole back history arrives, but just its most
        # recent period receives an event. Subsequent new periods get their own.
        initial = min(values[0]['observed_at'] for values in series['history'].values())
        latest = max(k for k, v in series['history'].items() if v[0]['observed_at'] == initial)
        for period, versions in series['history'].items():
            date.fromisoformat(period[:10])
            prior = None
            for v in versions:
                value, at = v['value'], v['observed_at']
                if (v['period'] != period or not start <= instant(at) <= end
                        or value is not None and (not number(value) or v['status'] in (1, 2, 8, 9, 10))):
                    return False
                kind = 'new period'
                if prior is not None:
                    if (instant(at) <= instant(prior['observed_at']) or v['release_time'] < prior['release_time']):
                        return False
                    changed = any(prior[key] != v[key] for key in ('value', 'scalar', 'symbol', 'status'))
                    kind = 'revision' if changed else 'release'
                elif at == initial:
                    kind = 'initial capture' if period == latest else None
                if kind:
                    expected[vector, period, at] = (kind, prior and prior['value'], value, v['release_time'])
                prior = v
    if not unique(e['id'] for e in d['events']):
        return False
    for e in d['events']:
        payload = json.dumps({k:v for k, v in e.items() if k != 'id'}, sort_keys=True).encode()
        if (hashlib.sha256(payload).hexdigest()[:24] != e['id']
                or expected.pop((e['vector'], e['period'], e['observed_at']), None)
                != (e['type'], e['old'], e['value'], e['release_time'])):
            return False
    return not expected


def provincial(d):
    from import_checks import instant, digest, unique
    checked = instant(d['checked_at'])
    pages = d['pages']
    if (not unique(page for page, _ in pages) or pages[0][0] != d['source']
            or not all(digest(h) for _, h in pages)):
        return False
    # The publisher can list the same act title at distinct URLs.
    def pairs(records):
        return unique((title.strip(), url.strip()) for title, url in records)
    current = pairs(d['records'])
    if not current or any(not name or not url for name, url in current):
        return False
    diff = d['comparison']
    return diff is None or (instant(diff['previous']) <= checked and pairs(diff['added']) <= current
                            and not pairs(diff['absent']) & current)


def laws(d):
    from import_checks import count, unique
    docs = d['documents']
    states = Counter(doc['state'] for doc in docs)
    changed = count(d['change_count'])
    return (len(unique(doc['id'] for doc in docs)) == count(d['document_count']) > 0
            and sum(count(doc['units']) for doc in docs) == count(d['record_count']) > 0
            and set(states) <= ({'baseline'} if d['baseline'] else {'changed', 'unchanged'})
            and states['changed'] <= changed and bool(states['changed']) == bool(changed))


def privacy(d):
    from import_checks import digest, unique, instant
    sections = unique(d['sections'])
    unique(r['id'] for r in d['editions'])
    checked = instant(d['checked_at'])
    xml = {}
    for key, text in d['texts'].items():
        if (checksum(text) != key or text[0][0] != 'note'
                or not all(value for _, value in text)):
            return False
    for edition in d['editions']:
        if (edition['sections'].keys() != sections or not digest(edition['sha256'])
                or instant(edition['retrieved_at']) > checked):
            return False
        if edition['kind'] == 'xml':
            stamp = edition['current_to']
            date.fromisoformat(stamp)
            xml[edition['id']] = stamp
            base = 'xml-' + stamp
        elif edition['kind'] == 'historical':
            base = edition['from']
            if date.fromisoformat(base) > date.fromisoformat(edition['through']):
                return False
        else:
            return False
        if edition['id'] not in (base, base + ':' + edition['sha256'][:12]):
            return False
        for section, key in edition['sections'].items():
            first = next((value for kind, value in d['texts'][key] if kind == 'text'), '')
            if not re.match(re.escape(section) + r'\b', first):
                return False
    # Formatting-only XML refreshes may have a new source digest without a text change.
    return (bool(sections) and digest(d['xml_checked_sha256'])
            and xml[d['latest_xml_id']] == d['xml_current_to'] == max(xml.values()))


def archive(d):
    """Check the published record digest and map sampled changes back to the proper row."""
    from import_checks import count, instant, unique
    rows, changes = d['records'], d['changes']
    if (not unique(r['id'] for r in rows) or instant(d['captured_at']) > instant(d['checked_at'])
            or checksum(rows, sort=True) != d['records_sha256']):
        return False
    current = {row['id']: row for row in rows}
    keys, observed = set(), Counter()
    totals = {kind:count(changes[kind]) for kind in ('added', 'removed', 'changed')}
    # The archive only publishes examples for up to 300 changes.
    for example in changes['examples']:
        kind = example['kind']
        if kind == 'removed':
            key = example['before']['id']
            if key in current:
                return False
        else:
            key = example['after']['id']
            if example['after'] != current.get(key):
                return False
            if kind == 'changed' and key != example['before']['id']:
                return False
        if key in keys:
            return False
        keys.add(key)
        observed[kind] += 1
    remaining = 300
    for kind in ('added', 'changed', 'removed'):
        if observed[kind] != min(remaining, totals[kind]):
            return False
        remaining -= observed[kind]
    return totals['added'] + totals['changed'] <= len(current)


def census(d):
    from import_checks import count
    if not archive(d):
        return False
    for row in d['records']:
        if row['status'] == 'ok':
            for key, field in [('cookie_count', 'cookies'), ('request_count', 'requests'),
                               ('third_party_count', 'third_party_domains')]:
                if count(row[key]) != len(row[field]):
                    return False
        elif row['third_party_count'] is not None or row['cookie_count'] is not None:
            return False
    return True


def hosting(d):
    from import_checks import count
    rows, ranking = d['records'], d['ranking']
    if (not archive(d) or count(ranking['selected']) != len(rows)
            or count(ranking['ranked_limit']) != sum('Tranco sample' in r['groups'] for r in rows)):
        return False
    for row in rows:
        countries = sorted({r['country'] for r in row['addresses'] if r.get('country')})
        if (row['domain'] != row['id'] or row['countries'] != (countries or ['Unknown'])
                or row['list_id'] != ranking['ranking']['list_id']
                or row['ranking_date'] != ranking['ranking']['configuration']['endDate']):
            return False
    return True


def providers(d):
    from import_checks import count
    if not archive(d):
        return False
    for row in d['records']:
        for field in ('ipv6', 'dnssec'):
            if (row[field]['rate'] != row[field + '_rate']
                    or row[field]['samples'] != row[field + '_samples']):
                return False
        status = row['rpki']
        total = sum(count(status[k]) for k in ('valid', 'unknown', 'invalid'))
        if (row['id'] != 'AS' + str(count(row['asn'])) or row['rpki_valid'] != status['valid_pct']
                or not 0 < total == count(status['total_announced']) == count(status['checked']) == len(status['checks'])):
            return False
    return True


def transitions(d):
    from import_checks import instant, unique
    if not archive(d):
        return False
    selected = unique(r['probe'] for r in d['selected_probes'])
    observations = {(r['probe'], r['root'], r['timestamp']): r for r in d['records']}
    if len(observations) != len(d['records']) or not {key[0] for key in observations} <= selected:
        return False
    # A transition can start in an older snapshot. Its ending point must be
    # present now, and an earlier point still in scope must match the same pair.
    for event in d['transitions']:
        pair = event['probe'], event['root']
        before = observations.get((*pair, event['previous_time']))
        after = observations[(*pair, event['time'])]
        if (event['before'] == event['after'] or instant(event['previous_time']) >= instant(event['time'])
                or after['instance'] != event['after'] or after['asn'] != event['asn']
                or before and before['instance'] != event['before']):
            return False
    return True


def software(d):
    from import_checks import instant, count, unique
    checked = instant(d['checked_at'])
    history = unique((r['repository'], count(r['release_id'])) for r in d['history'])
    if not unique(r['id'] for r in d['records']):
        return False
    for r in d['records'] + d['history']:
        repo = r['repository']
        observed = instant(r['first_observed_at']) if 'first_observed_at' in r else checked
        if (not instant(r['published_at']) <= observed <= checked or (repo, count(r['release_id'])) not in history
                or not r['url'].startswith('https://github.com/' + repo + '/releases/tag/')
                or r['source'] != 'https://api.github.com/repos/' + repo + '/releases/latest'):
            return False
    return True


def directory(d):
    from import_checks import count
    stamps = [date.fromisoformat(e['date']) for e in d['editions']]
    checked = date.fromisoformat(d['retrieved'])
    if (not stamps or stamps != sorted(set(stamps)) or stamps[-1] > checked
            or d['first'] != stamps[0].isoformat() or d['latest_change'] != stamps[-1].isoformat()
            or not all(e['rows'] for e in d['editions'])
            or count(d['count']) != len(d['editions'][-1]['rows'])):
        return False
    # Older issuer summaries are retained when that source is unavailable.
    return all(date.fromisoformat(entry['date']) <= checked
               and count(entry['count']) == sum(map(count, entry['issuers'].values()))
               for entry in d['certificates'].values())


def calendars(d):
    from import_checks import count, unique
    # A directory address may occur in several collections. Count only the
    # dated calendar highlights here, leaving the address inventory separate.
    unique(r['title'] for r in d['records'])
    total = 0
    for record in d['records']:
        for year, copy in record['years'].items():
            day = date.fromisoformat(copy['date'])
            if str(day.year) != year or day > date.fromisoformat(record['cdx_checked']):
                return False
            total += 1
    return total == count(d['captures']) > 0


def blocking(d):
    from import_checks import instant, count, unique
    start, end, tracked = instant(d['tracking_since']), instant(d['built']), count(d['tracked_domains'])
    if not unique(row['id'] for row in d['captures']):
        return False
    for item in d['captures']:
        if (item['id'] != item['captured'][:13] or not start <= instant(item['captured']) <= end):
            return False
    for totals in d['block_times'].values():
        later, first = count(totals['blockedLater']), count(totals['blockedAtFirstCheck'])
        median = totals['medianHours']
        if (first + later + count(totals['notBlocked']) != tracked
                or median is not None and (not number(median) or median < 0)):
            return False
    return bool(d['block_times'])


def grades(d):
    from import_checks import count, unique, digest
    ready = sum(row['observatory_state'] == 'ready' for row in d['sites'])
    return (len(unique(row['host'] for row in d['sites'])) == count(d['record_count']) > 0
            and ready == count(d['available_count']) and digest(d['config_sha256']))


def properties(d):
    from import_checks import count, unique, REGIONS
    groups = unique(d['groups'])
    total = count(d['count'])
    # An unmapped or ambiguous contaminated-site reference can have no region.
    return (groups == REGIONS and 0 < count(d['properties']) <= total and count(d['mapped']) <= total
            and all(re.fullmatch('[0-9]{8}', key) and (code is None or code in groups)
                    for key, code in d['siteRegions'].items()))


def anchors(d):
    from import_checks import unique
    days = [date.fromisoformat(day) for day in d['dates']]
    return (days == sorted(set(days)) and d['dates'][0] == d['start'] and d['dates'][-1] == d['end']
            and days[-1] <= date.fromisoformat(d['retrieved'])
            and all(unique(r[key] for r in d['anchors']) for key in ('anchor', 'probe', 'measurement')))


def mushrooms(d):
    from import_checks import instant, count
    first, last = date.fromisoformat(d['period']['start']), date.fromisoformat(d['period']['end'])
    captured = instant(d['captured_at'])
    return (first <= last <= captured.date() and captured <= instant(d['checked_at'])
            and sum(count(n) for n in d['areas'].values()) == count(d['records']) > 0)


CHECKS = {
    'tidereceipt/data/index.json': ('tide station identities, receipt times and gauge observations', lambda d: receipts(d, True)),
    'gridreceipt/data/index.json': ('grid demand receipts, Ontario delivery hours and reported intervals', lambda d: receipts(d, False)),
    'releasereceipt/receipts.json': ('GDP publication sequence and monthly rates derived from levels', gdp),
    'releasereceipt/watchlist.json': ('release and revision events against the saved vector histories', watchlist),
    'lawdelta/data/index.json': ('BC document identities, unit totals and change states', laws),
    'lawdelta/data/federal/privacy-act.json': ('federal edition dates, section references and text hashes', privacy),
    **{f'lawdelta/data/provinces/{code}.json': ('provincial title pages and recorded additions and absences', provincial)
       for code in ('mb', 'nb', 'nl', 'ns')},
    'govtrackercensus/data/current.json': ('published record digest, change examples and available report totals', census),
    'maplehosting/data/current.json': ('ranking sample, edition identity and change evidence', hosting),
    'ispreportcard/data/current.json': ('provider identifiers, sample totals and change evidence', providers),
    'anycastcompass/data/current.json': ('published sample identities and matching change timestamps', transitions),
    'rackexpiry/data/github-releases.json': ('software release identifiers, sources and first observation dates', software),
    'gc-subdomain-watch/data.json': ('directory edition dates, latest row count and issuer totals', directory),
    'gc-domain-graveyard/data.json': ('archived calendar years and dated copy totals', calendars),
    'shieldcheck/data/index.json': ('hourly capture identities and tracked sample totals', blocking),
    'govgrade/data/index.json': ('government site identities and available report count', grades),
    'federal-property-atlas/data/status.json': ('property and parcel counts, region coverage and site references', properties),
    'boomerang-meter/data/status.json': ('observed dates and distinct measurement references', anchors),
    'mushroomcalendar/data/index.json': ('regional observation totals and collection window', mushrooms),
}
