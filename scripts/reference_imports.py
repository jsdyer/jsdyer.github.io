"""Reconcile published indexes, identifiers and source coverage in one response."""
from collections import Counter
from datetime import date, datetime
import hashlib
import json
import re
from urllib.parse import parse_qs, unquote, urlsplit

CLAM = 'donairafterdark/clamcounter/data/status.json'
PORTS = 'portwindow/data/status.json'


def capture_times(rows, key):
    """Capture lists are newest first. Different runs may be on the same day."""
    from import_checks import instant, unique
    times = [instant(row[key]) for row in rows]
    if not times or times != sorted(unique(times), reverse=True):
        raise ValueError('Missing, repeated or unordered capture')
    return times


def api_history(d):
    from import_checks import count
    rows = d['captures']
    times = capture_times(rows, 'capturedAt')
    return (d['latest'] == rows[0]['file'] and all(
        row['file'] == f'data/captures/{stamp:%Y%m%dT%H%M%SZ}.json'
        and 0 < count(row['apiCount']) <= count(row['versionCount'])
        for row, stamp in zip(rows, times)))


def government_history(d):
    from import_checks import count
    rows = d['captures']
    times = capture_times(rows, 'captured_at')
    # The list of watched datasets can change between editions.
    return (d['captured_at'] == rows[0]['captured_at'] and count(d['dataset_count']) == rows[0]['dataset_count']
            and all(r['id'] == stamp.strftime('%Y%m%dT%H%M%SZ') and count(r['dataset_count'])
                    and r['file'] == f"./data/snapshots/{r['id']}/snapshot.json"
                    for r, stamp in zip(rows, times)))


def access_history(d):
    from import_checks import count
    times = capture_times(d['captures'], 'capturedAt')
    for row, stamp in zip(d['captures'], times):
        # JavaScript serializes milliseconds. Dropping them risks linking a
        # second scan in the same second to the wrong accessibility receipt.
        name = stamp.isoformat(timespec='milliseconds').replace('+00:00', 'Z')
        if (name != row['capturedAt'] or row['path'] != 'captures/' + re.sub('[:.]', '-', name) + '.json'
                or not 0 < count(row['checked']) <= count(row['pages'])):
            return False
    return True


def restroom_history(d):
    from import_checks import count, instant
    rows = d['captures']
    times = capture_times(rows, 'capturedAt')
    # Added coverage changes the region fingerprint. Only the first row
    # must agree with the public headline, never force equal historic counts.
    return (d['capturedAt'] == rows[0]['capturedAt'] and d['sourceUpdatedAt'] == rows[0]['sourceUpdatedAt']
            and count(d['count']) == rows[0]['count']
            and all(r['file'] == f'captures/{stamp:%Y%m%dT%H%M%SZ}.json'
                    and re.fullmatch('[a-f0-9]{16}', r['scope']) and count(r['count'])
                    and instant(r['sourceUpdatedAt']) <= stamp for r, stamp in zip(rows, times)))


def hotspot(d):
    from import_checks import instant, count
    stamp = instant(d['captured_at'])
    return (d['status'] == 'ready' and d['errors'] == [] and instant(d['checked_at']) == stamp
            and count(d['snapshot_count']) > 0 and d['current'] == 'current.json' and d['history'] == 'history.json'
            and bool(re.fullmatch(r'\.\./archive/' + stamp.strftime('%Y%m%dT%H%M%SZ') + r'-[0-9a-f]{12}\.json',
                                  d['latest_snapshot'])))


def docks(d):
    from import_checks import count, instant, unique
    checked = instant(d['capturedAt'])
    ids = unique(row['id'] for row in d['networks'])
    # Tracked networks are collected together, even though their histories
    # can start on different dates and have different station counts.
    return (bool(ids) and all(row['file'] == row['id'] + '.json' and instant(row['capturedAt']) == checked
                              and count(row['captures']) and count(row['stations']) for row in d['networks']))


def funding(d):
    from import_checks import count
    example = d['exampleFunder']
    funded = count(d['worksWithFunding'])
    return (funded <= count(d['workCount']) and 0 < count(example['workCount']) <= funded
            and count(example['worksWithAwardText']) <= example['workCount']
            and example['worksWithAwardText'] <= count(d['worksWithAwardText']) <= funded
            and bool(re.fullmatch(r'10\.\d{4,9}/\S+', example['doi'])))


def open_copies(d):
    from import_checks import count
    if not 0 < count(d['count']) == len(d['records']):
        return False
    for doi, r in d['records'].items():
        if not re.fullmatch(r'10\.\d{4,9}/\S+', doi) or r['doi'] != doi:
            return False
        if r['status'] == 'listed':
            if not r.get('landing') and not r.get('pdf'):
                return False
            # Publisher URLs need not use a DOI. When the landing URL is a
            # DOI resolver it must refer to the requested work.
            target = urlsplit(r.get('landing') or '')
            if target.hostname == 'doi.org' and unquote(target.path[1:]).casefold() != doi.casefold():
                return False
        elif r['status'] not in ('unlisted', 'not-indexed') or r.get('pdf') or r.get('landing'):
            return False
    return True


def datasets(d):
    from import_checks import count, unique
    spec = d['spec']
    codes = [side['code'] for side in d['sides']]
    if (not codes or codes != spec['codes'] or len(unique(codes)) != len(codes)
            or count(spec['from']) > count(spec['to'])):
        return False
    for side in d['sides']:
        # One multinational dataset can appear on both sides of a comparison.
        items = side['items']
        unique(r['id'].casefold() for r in items)
        if not count(side['page']) or len(items) > count(side['total']):
            return False
        for row in items:
            if (not spec['from'] <= count(row['year']) <= spec['to']
                    or len(row['authors']) > count(row['creatorCount'])
                    or len(row['related']) > count(row['relatedCount'])):
                return False
    return True


def packages(d):
    from import_checks import count, instant, unique
    captured = instant(d['capturedAt'])
    packages = d['packages']
    if not unique(item['pkg']['name'] for item in packages):
        return False
    registries = d['registries']
    unique((r['registry'], r['name']) for r in registries)
    for p in [item['pkg'] for item in packages] + registries:
        versions = unique(r['version'] for r in p['versions'])
        if not versions or instant(p['capturedAt']) > captured:
            return False
        # A pre-release can postdate the stable release. Compare timestamps
        # instead of ordering the version strings or assuming the latest tag.
        dates = [instant(r['publishedAt']).timestamp() if r['publishedAt'] else float('-inf')
                 for r in p['versions']]
        if dates != sorted(dates, reverse=True):
            return False
    for item in packages:
        package, stats = item['pkg'], item['stats']
        if (unquote(urlsplit(package['source']).path[1:]) != package['name']
                or package['tags']['latest'] not in {r['version'] for r in package['versions']}):
            return False
        if stats is None:
            if not item['statsError']:
                return False
            continue
        target = urlsplit(stats['source'])
        if (item['statsError'] or unquote(target.path) != '/v1/stats/packages/npm/' + package['name']
                or parse_qs(target.query).get('period') != [stats['period']]):
            return False
        days = [date.fromisoformat(point[0]) for point in stats['points']]
        if (not days or days != sorted(unique(days)) or days[0].isoformat() != stats['from']
                or days[-1].isoformat() != stats['through']
                or sum(count(n) for _, n in stats['points']) != count(stats['hits'])):
            return False
        # The period counter can be independent of jsDelivr's dated values.
        # Check both figures against the signed discrepancy shown on the card.
        if 'reportedHits' in stats or 'difference' in stats:
            if (type(stats.get('difference')) is not int or 'reportedHits' not in stats
                    or count(stats['reportedHits']) - stats['hits'] != stats['difference']):
                return False
    return True


def newspapers(d):
    from import_checks import count, digest, unique
    if not unique(t['id'] for t in d['topics']):
        return False
    for topic in d['topics']:
        query = parse_qs(urlsplit(topic['sourceUrl']).query)
        if (query.get('qs') != [topic['query']] or query.get('ops') != [topic['operator']]
                or query.get('start_date') != [f"{topic['fromYear']}-01-01"]
                or query.get('end_date') != [f"{topic['toYear']}-12-31"]
                or not digest(topic['sourceSha256'])):
            return False
        rows = topic['records']
        # The saved shelf is a sample. The total covers all search matches.
        if len(unique(r['id'] for r in rows)) > count(topic['total']) or (topic['total'] and not rows):
            return False
        for page in rows:
            day = date.fromisoformat(page['date'])
            parts = urlsplit(page['url']).path.strip('/').split('/')
            if (not count(topic['fromYear']) <= day.year <= count(topic['toYear'])
                    or len(parts) < 3 or parts[0] != 'resource' or parts[2] != day.isoformat()
                    or (page['lccn'] and page['lccn'] != parts[1])):
                return False
    return True


def canada(d):
    from import_checks import count, unique, REGIONS
    for year, rows in d['years'].items():
        if not unique(count(r['id']) for r in rows):
            return False
        regions = set()
        for row in rows:
            # Observance can move earlier or later. Federal-only holidays can
            # legitimately have an empty list of provinces and territories.
            actual, observed = date.fromisoformat(row['date']), date.fromisoformat(row['observedDate'])
            codes = unique(p['id'] for p in row['provinces'])
            if (str(actual.year) != year or abs((actual - observed).days) > 7
                    or count(row['federal']) > 1 or (not codes and not row['federal'])):
                return False
            regions.update(codes)
        if regions != REGIONS:
            return False
    return bool(d['years'])


def uk(d):
    from import_checks import count, unique
    minimum = {'england-and-wales': 8, 'scotland': 9, 'northern-ireland': 10}
    years = [count(y) for y in d['years']]
    if (not years or d['divisions'].keys() != minimum.keys()
            or any(b != a + 1 for a, b in zip(years, years[1:]))):
        return False
    for division, rows in d['divisions'].items():
        days = [date.fromisoformat(r['date']) for r in rows]
        if days != sorted(unique(days)) or {d.year for d in days} != set(years):
            return False
        for year in years:
            months = [day.month for day in days if day.year == year]
            if len(months) < minimum[division] or 1 not in months or 12 not in months:
                return False
    return True


def menu_state(items):
    statuses = {r['status'] for r in items}
    if not statuses or statuses - {'ok', 'needs_review', 'error'}:
        raise ValueError('Empty or unexpected source status')
    return 'error' if 'error' in statuses else 'needs_review' if 'needs_review' in statuses else 'ok'


def menus(d):
    from import_checks import count, digest, instant, unique
    attempted = instant(d['attempted_at'])
    sources = d['sources']
    if not 0 < len(unique(r['id'] for r in sources)) == count(d['source_count']):
        return False
    for source in sources:
        unique(r['id'] for r in source['resources'])
        if menu_state(source['resources']) != source['status']:
            return False
        for r in source['resources']:
            if not count(r['attempts']):
                return False
            if r['status'] != 'error' and not (digest(r['sha256']) and digest(r['definition_sha256'])):
                return False
        for r in [source, *source['resources']]:
            if instant(r['attempted_at']) != attempted:
                return False
            if r['status'] == 'error':
                if r['checked_at'] and instant(r['checked_at']) > attempted:
                    return False
            elif instant(r['checked_at']) != attempted:
                return False
    # The top-level check date is the last fully successful attempt. Review
    # is manual, independent of the automated content check.
    reviewed = [r['reviewed_at'] for r in sources]
    oldest = min(map(date.fromisoformat, reviewed)).isoformat() if all(reviewed) else None
    return (d['reviewed_at'] == oldest and menu_state(sources) == d['status']
            and (instant(d['checked_at']) == attempted if d['status'] != 'error'
                 else not d['checked_at'] or instant(d['checked_at']) <= attempted))


def port_schedules(d):
    from import_checks import count, digest, instant, unique
    rows = d['ports']
    if not 0 < len(unique(p['code'] for p in rows)) == count(d['configured_port_count']):
        return False
    attempts = Counter(p['status'] for p in rows)
    if attempts.keys() - {'ok', 'retained', 'unavailable', 'pending'}:
        return False
    seasons, checked = set(), []
    # A release notice can coexist with a retained schedule. It counts as
    # pending in the collector totals, while the earlier calls stay visible.
    outcomes = {'ok': (), 'retained': ('pending', 'policy', 'download', 'validation'),
                'unavailable': ('policy', 'download', 'validation'), 'pending': ('pending',)}
    retained_pending = 0
    latest = instant(d['attempted_at'])
    for p in rows:
        if 'check_outcome' in p and p['check_outcome'] not in outcomes[p['status']]:
            return False
        if p['status'] == 'retained' and p.get('check_outcome') == 'pending':
            retained_pending += 1
        attempted = instant(p['attempted_at'])
        if attempted > latest:
            return False
        if p['status'] in ('ok', 'retained'):
            stamp = instant(p['checked_at'])
            if not count(p['count']) or stamp > attempted or (p['status'] == 'ok' and stamp != attempted):
                return False
            seasons.add(count(p['season']))
            checked.append(stamp)
        elif count(p['count']) or p['season'] is not None or p['checked_at'] is not None:
            return False
    # Last-good schedules still contribute their calls to the published
    # tally. Only the oldest available port defines this comparison's age.
    failed = attempts['retained'] + attempts['unavailable'] - retained_pending
    pending = attempts['pending'] + retained_pending
    return (bool(checked) and min(checked) == instant(d['checked_at']) and digest(d['sha256'])
            and sorted(seasons) == d['seasons'] and len(checked) == count(d['port_count'])
            and sum(p['count'] for p in rows) == count(d['count'])
            and attempts['ok'] == count(d['successful_count']) and failed == count(d['failed_count'])
            and pending == count(d['pending_count'])
            and d['state'] == ('partial' if failed or pending else 'ok'))


def review_issues(path, d):
    """Show incomplete checks without repeating raw errors, URLs or untrusted labels."""
    issues = []
    if path == CLAM:
        statuses = Counter(r['status'] for source in d['sources'] for r in source['resources'])
        if statuses['error']:
            issues.append(f"Menu or hours checks that failed · {statuses['error']}")
            # Count access failures without exposing response titles or URLs.
            blocked = [sum(r['status'] == 'error' and
                           str(r.get('error', '')).startswith('SourceCheckError: Access wall; no retry:')
                           for r in source['resources']) for source in d['sources']]
            if sum(blocked):
                sites = sum(bool(n) for n in blocked)
                issues.append(f"Automated access blocked for {sum(blocked)} check{'s' if sum(blocked) != 1 else ''} across {sites} restaurant" +
                              ("s" if sites != 1 else ""))
        if statuses['needs_review']:
            issues.append(f"Menu or hours sources awaiting review · {statuses['needs_review']}")
    if path == PORTS and d['state'] == 'partial':
        statuses = Counter(row['status'] for row in d['ports'])
        statuses['pending'] += sum(row['status'] == 'retained' and row.get('check_outcome') == 'pending'
                                   for row in d['ports'])
        parts = [f"{statuses[key]} {description}" for key, description in
                 [('retained', 'kept from earlier checks'), ('unavailable', 'unavailable'), ('pending', 'pending')]
                 if statuses[key]]
        issues.append('Port schedules · ' + ', '.join(parts))
        names = {'VAN':'Vancouver', 'VIC':'Victoria', 'JNU':'Juneau', 'HAL':'Halifax',
                 'CHT':'Charlottetown', 'SJN':'Saint John', 'SYD':'Sydney', 'LOU':'Louisbourg'}
        for state, label in [('retained','Using the last verified schedule'), ('unavailable','No verified schedule'),
                             ('pending','Awaiting publication')]:
            ports = [names[row['code']] for row in d['ports'] if row['code'] in names and
                     (row['status'] == state or (state == 'pending' and row.get('check_outcome') == 'pending'))]
            if ports:
                issues.append(label + ' · ' + ', '.join(ports))
        policy = [names[row['code']] for row in d['ports'] if row['code'] in names and row.get('check_outcome') == 'policy']
        if policy:
            issues.append('Automated access could not be confirmed. No schedule was requested · ' + ', '.join(policy))
    return issues


def take_down(d):
    from import_checks import count, instant
    # Only a fully successful run can advance the last-success timestamp.
    checked, failed = count(d['checked']), count(d['failed'])
    if not checked or checked + failed != count(d['watched']):
        return False
    attempted = instant(d['last_attempt'])
    if failed:
        return d['last_success'] is None or instant(d['last_success']) < attempted
    return instant(d['last_success']) == attempted


def park_advisories(d):
    from import_checks import count, digest
    # Park selection excludes inactive and hidden areas. A published advisory
    # may cover an area without an individual park link. Zero alerts is valid.
    return (0 < count(d['count']) <= count(d['source_park_count']) and digest(d['sha256'])
            and count(d['linked_advisory_count']) <= count(d['advisory_count']) <= count(d['source_advisory_count']))


def appliances(d):
    from import_checks import instant, digest
    view = re.fullmatch(r'/d/([a-z0-9]{4}-[a-z0-9]{4})', urlsplit(d['source']).path)
    return (bool(view) and urlsplit(d['source']).hostname == urlsplit(d['download']).hostname
            and urlsplit(d['download']).path == f'/api/v3/views/{view[1]}/export.csv'
            and d['market'] == 'Canada' and digest(d['sha256'])
            and instant(d['sourceUpdatedAt']) <= instant(d['capturedAt']))


def nutrients(d):
    from import_checks import count, digest, unique
    files = d['files']
    # File numbers are the food code modulo the configured shard count.
    # Check for gaps in the sequence without hardcoding a particular size.
    expected = {'index.json'} | {f'foods-{i}.json' for i in range(len(files) - 1)}
    omitted = unique((r['food_code'], r['measure_code']) for r in d['omitted_portions'] if r['reason'].strip())
    return (len(files) > 1 and expected == files.keys() and all(map(digest, files.values()))
            and digest(d['source_sha256']) and d['source_url'].endswith(f"_{d['edition']}.zip")
            and 0 < count(d['count']) <= count(d['nutrient_records'])
            and len(omitted) == len(d['omitted_portions'])
            and all(food.isdecimal() and measure.isdecimal() for food, measure in omitted))


CHECKS = {
    'hotspotledger/data/index.json': ('hotspot capture time and latest archive link', hotspot),
    'apiarchaeology/data/manifest.json': ('API definition counts and dated capture files', api_history),
    'govdatagaps/data/manifest.json': ('dataset totals and snapshot identifiers by date', government_history),
    'researchledger/data/funding-coverage.json': ('award coverage against funded works', funding),
    'researchledger/data/open-copies.json': ('open copy identifiers and article links', open_copies),
    'researchledger/data/datasets.json': ('dataset countries, publication years and creators', datasets),
    'packagepulse/data/defaults.json': ('package release histories and daily CDN totals', packages),
    'headlinevault/oldnews-oddities/data/shelf.json': ('newspaper search dates and issue links', newspapers),
    'accessreceipt/data/index.json': ('accessibility receipt dates and successful page counts', access_history),
    'dockdiary/data/index.json': ('network identifiers and dated bike station files', docks),
    'restroomreach/data/index.json': ('restroom archive dates and latest record count', restroom_history),
    'holidayclock/data/canada.json': ('Canadian holiday identifiers and provincial coverage', canada),
    'holidayclock/data/uk.json': ('bank holiday coverage and dates by UK division', uk),
    'takedown-watcher/data/status.json': ('watched target totals and last successful check', take_down),
    'parkready/data/status.json': ('published parks and linked advisory counts', park_advisories),
    'tariffbench/data/appliances-status.json': ('appliance export and catalogue identity', appliances),
    CLAM: ('menu resource checks and review dates', menus),
    PORTS: ('current and retained port schedules by season', port_schedules),
    'recipemath/data/status.json': ('food file numbers, release year and omitted portions', nutrients),
}


def annual_rates(status, data):
    from import_checks import count
    years = data['years']
    latest = count(status['latest_year'])
    # This Bank of Canada series begins in 2017. Currency coverage changes
    # over time. USD is the only required annual benchmark.
    if (data['checked_at'] != status['checked_at'] or not 2017 <= latest <= 9999
            or sorted(years) != [str(y) for y in range(2017, latest+1)]):
        return False
    for rates in years.values():
        if 'USD' not in rates or not all(re.fullmatch('[A-Z]{3}', code)
                and re.fullmatch(r'(?:0|[1-9][0-9]*)(?:\.[0-9]+)?', value) and float(value) > 0
                for code, value in rates.items()):
            return False
    return sum(len(rates) for rates in years.values()) == count(status['observation_count'])


def rfc_archive(status, data):
    from import_checks import instant, count, month_index, digest
    rows = data['captures']
    times = capture_times(rows, 'capturedAt')
    if (status['checkedAt'] != data['checkedAt'] or instant(status['checkedAt']) < times[0]
            or status['source'] != data['source'] or len(rows) != count(status['retainedCaptures'])):
        return False
    for row, stamp in zip(rows, times):
        key = stamp.strftime('%Y%m%dT%H%M%SZ-') + row['sourceSha256'][:10]
        if (not digest(row['sourceSha256']) or not digest(row['sha256'])
                or not count(row['bytes']) or not count(row['recordCount']) or not month_index(row['through'])
                or row['id'] != key or row['file'] != f'captures/{key}.json.gz'):
            return False
    # The source may have been checked more recently than its last change.
    return (all(status[k] == rows[0][k] for k in ('capturedAt', 'through', 'sourceSha256'))
            and count(status['records']) == rows[0]['recordCount'])


def fireballs(status, data):
    from import_checks import count
    rows = data['captures']
    times = capture_times(rows, 'capturedAt')
    for i, (row, stamp) in enumerate(zip(rows, times)):
        if (row['file'] != f'captures/{stamp:%Y%m%dT%H%M%SZ}.json'
                or count(row['located']) > count(row['count'])
                or datetime.fromisoformat(row['earliest']) > datetime.fromisoformat(row['latest'])):
            return False
        # The collector disables comparison for a changed search scope. The
        # oldest retained capture can refer to an already pruned predecessor.
        delta = row['comparison']
        if delta is not None:
            added, absent, changed = (count(delta[k]) for k in ('added', 'absent', 'changed'))
            if added + changed > row['count']:
                return False
            if i + 1 < len(rows) and rows[i+1]['count'] + added - absent != row['count']:
                return False
    return (len(rows) == count(status['captures']) and count(status['records']) == rows[0]['count']
            and count(status['located']) == rows[0]['located'] and status['through'] == rows[0]['latest']
            and status['retrieved_at'] == rows[0]['capturedAt'])


def checkouts(status, data):
    from import_checks import count, unique, month_index
    books = data['books']
    if status['checked_at'] != data['checked_at'] or not 0 < len(unique(b['id'] for b in books)) == count(status['records']):
        return False
    for book in books:
        groups = book['groups']
        if (parse_qs(urlsplit(book['query']).query).get('$q') != ['"' + book['title'] + '"']
                or not unique((r['title'],r['author'],r['format'],r['channel']) for r in groups)):
            return False
        title = book['title'].casefold()
        for row in groups:
            name = row['title'].casefold()
            if (not name.startswith(title) or name[len(title):len(title)+1].isalnum()
                    or book['surname'].casefold() not in row['author'].casefold()
                    or row['format'] not in ('BOOK', 'EBOOK', 'AUDIOBOOK', 'SOUNDDISC')
                    or not row['months']):
                return False
            # Gaps can reflect missing reports. Never fill them with zeros.
            for month, n in row['months'].items():
                month_index(month)
                count(n)
    return True


def transit_network(status, data):
    from import_checks import count, unique
    routes = data['routes']
    if (not all(status[k] == data[k] for k in ('retrieved', 'feedStart', 'feedEnd', 'feedVersion'))
            or date.fromisoformat(data['feedStart']) > date.fromisoformat(data['feedEnd'])
            or not 0 < len(unique(r['id'] for r in routes)) == count(status['routes'])):
        return False
    # Most routes have no retained line. Count routes with shapes rather than
    # counting each direction as another line.
    mapped = [r for r in routes if r.get('shapes')]
    if len(mapped) != count(status['lines']) or len(mapped) != count(data['lines']):
        return False
    for row in mapped:
        for points in row['shapes'].values():
            if len(points) < 2:
                return False
            for latitude, longitude in points:
                if not (-90 <= latitude <= 90 and -180 <= longitude <= 180):
                    return False
    return True


def backbones(status, data):
    from import_checks import count
    networks = data['networks']
    if not (0 < len(networks) == count(status['count']) and data['checked_at'] == status['checked_at']):
        return False
    for key, network in networks.items():
        if key != str(count(network['asn'])):
            return False
        if network['ripe']['status'] == 'ok' and str(network['ripe']['data']['resource']) != key:
            return False
    # Match the collector's UTF-8 serialization, including its trailing newline.
    encoded = (json.dumps(data, ensure_ascii=False, indent=2, allow_nan=False) + '\n').encode()
    return hashlib.sha256(encoded).hexdigest() == status['sha256']


COMPANIONS = {
    'fxreceipt/annual-status.json': ('fxreceipt/annual-rates.json', 'annual exchange rate dates and observations', annual_rates),
    'rfctrail/data/status.json': ('rfctrail/data/index.json', 'RFC edition dates and source fingerprints', rfc_archive),
    'fireballledger/data/status.json': ('fireballledger/data/index.json', 'fireball archive counts, additions and removals', fireballs),
    'bookgraveyard/sources/borrow-waves-status.json': ('bookgraveyard/sources/borrow-waves.json',
        'checkout months and book titles by author and format', checkouts),
    'translink/data/network-status.json': ('translink/data/network.json', 'TransLink feed, unique route IDs and route shapes', transit_network),
    'backbonecompare/data/status.json': ('backbonecompare/data/networks.json', 'network IDs and published data checksum', backbones),
}
