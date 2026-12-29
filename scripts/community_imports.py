"""Check published identifiers, dates and totals using only existing response bodies."""
from collections import Counter
from datetime import date, datetime, timedelta, timezone
import hashlib
import json
import math
import re
from urllib.parse import urlsplit


def destinations(d):
    from import_checks import count, digest, unique
    rows = d['profiles']
    codes = unique(r['code'] for r in rows)
    unique(r['source'] for r in rows)
    return (len(codes) == count(d['count']) > 0
            and all(re.fullmatch('[A-Z]{2}', r['code'])
                    and re.fullmatch(r'https://travel\.gc\.ca/destinations/[-a-z0-9]+', r['source'])
                    and digest(r['section_sha256']) and r['passport'].strip() and r['visit'].strip()
                    for r in rows))


def halifax(d):
    from import_checks import count, digest, instant
    start, end = map(date.fromisoformat, (d['start'], d['through']))
    # GTFS can include unused stops and a future start date. A trip must
    # have at least one pair of stop times to offer a ride.
    return (start <= end and instant(d['retrieved']).date() <= end and digest(d['sha256'])
            and 0 < count(d['routes']) <= count(d['trips']) <= count(d['stop_times']) // 2
            and 1 < count(d['stops']) <= d['stop_times'])


def expenditures(d):
    from import_checks import count, instant, unique
    tables = unique(r['table'] for r in d['sources'])
    year = instant(d['checked_at']).year
    return (0 < len(tables) <= count(d['profile_count'])
            and all(re.fullmatch('[0-9]{8}', r['table'])
                    and re.fullmatch('[0-9]{4}', r['latest_reference_year'])
                    and int(r['latest_reference_year']) <= year for r in d['sources']))


def readership(d):
    from import_checks import count, instant
    start, report, end = (date.fromisoformat(d[k]) for k in ('archive_earliest', 'report_date', 'archive_latest'))
    # Some dates have topic histories but no published Canadian ranking.
    return (start <= report <= end <= instant(d['checked_at']).date()
            and 0 < count(d['country_days']) <= count(d['archived_country_days'])
            <= count(d['archived_days']) <= (end - start).days + 1
            and (start == end) == (d['archived_days'] == 1))


def registrations(d):
    from import_checks import count, digest, instant
    return (instant(d['source_modified_at']) <= instant(d['checked_at']) and digest(d['sha256'])
            and d['source'].endswith('/CCARCS-RIACC/download/ccarcsdb.zip')
            and 0 < count(d['records']) <= min(count(d['aircraft_rows']), 3 * 26**3))


def airports(d):
    from import_checks import count, instant
    # The collector retains table 23-10-0296's full month range from January 2019.
    first, last = (date.fromisoformat(d[k] + '-01') for k in ('first', 'latest'))
    return (first == date(2019, 1, 1) <= last <= instant(d['checked_at']).date()
            and d['source'].endswith('?pid=2310029601')
            and 0 < count(d['reporting']) <= count(d['airports']))


def revisions(d):
    from import_checks import count, instant
    # A gap means a whole returned window did not overlap an earlier one.
    return (0 <= count(d['coverage_gaps']) <= count(d['articles'])
            and d['articles'] > 0 and d['coverage_gaps'] <= count(d['records'])
            and (instant(d['latest_revision_at']) <= instant(d['checked_at']) if d['records']
                 else d['latest_revision_at'] is None))


def seeds(d):
    from import_checks import count, instant, unique
    sources, items = d['sources'], d['items']
    checked = instant(d['checked_at'])
    if not unique(r['id'] for r in sources) or not unique(r['id'] for r in items):
        return False
    counts = Counter(r['source_id'] for r in items)
    if (counts != {s['id']: count(s['items']) for s in sources}
            or any(not s['items'] or s['state'] != 'ok' or instant(s['checked_at']) != checked for s in sources)):
        return False
    for r in items:
        # Individual city downloads can be rechecked between full refreshes.
        if (instant(r['metadata_checked_at']) > instant(r['checked_at'])
                or r['download_kind'] not in ('torrent', 'file')
                or r['availability'] not in ('available', 'unavailable', 'unverified')):
            return False
        # A failed probe can retain catalogue metadata without a torrent manifest.
        if r['availability'] == 'available' and r['download_kind'] == 'torrent':
            if not re.fullmatch('[0-9a-f]{40}', r['infohash']) or not count(r['file_count']):
                return False
    return True


def vehicles(d):
    from import_checks import count, digest, unique
    sources, years = d['sources'], d['years']
    dataset = d['dataset'].rstrip('/').split('/')[-1]
    if not unique(s['id'] for s in sources) or not dataset:
        return False
    for source in sources:
        path = f"/data/dataset/{dataset}/resource/{source['id']}/download/"
        if (not urlsplit(source['url']).path.startswith(path) or not digest(source['sha256'])
                or not count(source['rows'])):
            return False
    # IDs can appear in multiple resources. Only the year shards are disjoint.
    numbers = [count(r['year']) for r in years]
    return (numbers == sorted(set(numbers), reverse=True)
            and all(r['count'] and r['year'] for r in years)
            and 0 < sum(count(r['count']) for r in years) == count(d['count'])
            <= sum(s['rows'] for s in sources))


def prescriptions(d):
    from import_checks import count, digest, instant
    # Each DIN occurs once in the combined index, but can be present in
    # multiple provinces. BC is filtered against the current DPD. Ontario
    # is a separately dated snapshot with one result per letter and digit.
    provinces = ('bc', 'on', 'ns', 'sk', 'nb')
    counts = [count(d[k + '_dins']) for k in provinces]
    hashes = d['on_results_sha256']
    if (not min(counts) or not max(counts) <= count(d['record_count']) <= sum(counts)
            or count(d['dpd_product_count']) < d['bc_dins']
            or len(hashes) != 36 or not all(map(digest, hashes))
            or instant(d['checked_at']) != instant(d['bc_checked_at'])):
        return False
    for key in provinces:
        # A formulary published in advance may be effective next month.
        edition = d[key + '_edition']
        date.fromisoformat(edition + ('-01' if len(edition) == 7 else ''))
        if (instant(d[key + '_checked_at']) > instant(d['checked_at'])
                or key != 'on' and not digest(d[key + '_sha256'])):
            return False
    return True


def projects(d):
    from import_checks import instant, unique
    checked = instant(d['checked_at'])
    if (instant(d['source_committed_at']) > checked or not re.fullmatch('[0-9a-f]{40}', d['source_commit'])
            or not unique(r['id'] for r in d['projects'])):
        return False
    for r in d['projects']:
        website = urlsplit(r['website'])
        if (not website.hostname or website.scheme not in ('http', 'https')
                or not r['name'].strip() or (r['release_date'] and not r['release'])
                or any(r[key] and date.fromisoformat(r[key]) > checked.date() for key in ('updated', 'release_date'))):
            return False
        for key in ('categories', 'platforms', 'licences'):
            unique(r[key])
    return True


def objects(d):
    from import_checks import count, digest, instant, unique
    records = d['records']
    if (not 0 < len(unique(r['id'] for r in records)) == count(d['count']) <= count(d['scanned'])
            or not digest(d['sourceSha256'])
            or date.fromisoformat(d['sourceEdition']) > instant(d['checkedAt']).date()):
        return False
    for r in records:
        years = r.get('sourceYears')
        if years is not None and (years['from'] <= years['to'] or r['start'] not in (None, years['from'])
                                  or r['end'] is not None):
            return False
        if (not re.fullmatch(r'co[0-9]+', r['id']) or not unique(r['groups'])
                or r['source'] != 'https://collection.sciencemuseumgroup.org.uk/objects/' + r['id']
                or r['start'] is not None and r['end'] is not None and r['end'] < r['start']):
            return False
    return True


def taxes(d):
    from import_checks import REGIONS, count, unique
    if d['regions'].keys() != REGIONS or count(d['record_count']) != len(REGIONS):
        return False
    unique(r['name'] for r in d['regions'].values())
    for r in d['regions'].values():
        starts = [date.fromisoformat(p['from']) for p in r['periods']]
        if not starts or starts != sorted(set(starts)):
            return False
        for p in r['periods']:
            rates = p['rates']
            if (set(rates) not in ({'HST'}, {'GST'}, {'GST', 'PST'}, {'GST', 'RST'}, {'GST', 'QST'})
                    or not all(type(v) in (int, float) and 0 <= v <= 100 for v in rates.values())):
                return False
    return True


def licences(d):
    from import_checks import count, instant, unique
    attempted, complete = instant(d['last_attempt']), instant(d['checked_at'])
    failed = unique(d['failed_sources'])
    checks = {k: instant(v) for k, v in d['source_checks'].items()}
    # A later direct check can update one source without changing the last
    # all-register attempt. A partial review cannot advance the source date.
    reviews = d.get('independent_checks', {})
    if not isinstance(reviews, dict) or not reviews.keys() <= checks.keys():
        return False
    latest = datetime.now(timezone.utc) + timedelta(minutes=5)
    def confirmed(key, stamp):
        # A failed hosted check remains in failed_sources even when an
        # independent collector verifies that same register afterwards.
        if stamp <= attempted:
            return stamp == attempted or key in failed
        review = reviews.get(key)
        return (attempted < stamp <= latest and isinstance(review, dict) and
                review.get('kind') == 'direct' and instant(review['checked_at']) == stamp)
    # A regulator's earlier successful capture remains usable on failure.
    # Separate notice or warning checks can also prevent a complete refresh.
    certificates = d.get('certificate_checks', [])
    if any(field in d for field in ('certificate_checks', 'failed_certificate_checks', 'cga_register')):
        register = d['cga_register']
        if ('cga' not in checks or not 0 < count(register['distinct']) <= count(register['rows']) <= count(d['licences'])
                or date.fromisoformat(register['edition']) > checks['cga'].date()):
            return False
        identifiers = unique(c['licence_id'] for c in certificates)
        if not identifiers or not all(re.fullmatch(r'(OGL|CGA)/[0-9]{4}/[0-9]{1,8}/[0-9]{1,8}', i) for i in identifiers):
            return False
        for c in certificates:
            day = date.fromisoformat(c['attempted'])
            last = date.fromisoformat(c['last_verified']) if c.get('last_verified') else None
            if (c['state'] not in ('invalid', 'unavailable', 'verified') or day > max(attempted, checks.get('cga', attempted)).date()
                    or (last and last > day) or (c['state'] == 'verified' and last != day)):
                return False
        if sorted(c['licence_id'] for c in certificates if c['state'] != 'verified') != sorted(d['failed_certificate_checks']):
            return False
    incomplete = bool(failed or d['failed_notice_indexes'] or d['failed_warning_lists'] or d.get('failed_certificate_checks'))
    return (0 < count(d['regulators']) == len(checks) and failed <= checks.keys()
            and all(confirmed(k, v) for k, v in checks.items())
            and complete <= attempted and (incomplete or complete == attempted))


def offshore(d):
    from import_checks import count
    dates = {k: date.fromisoformat(d[k + '_checked_at'][:10]) for k in ('archive', 'investment', 'oecd', 'trails')}
    sections = [count(d[k + '_count']) for k in ('country', 'jurisdiction', 'investigation', 'trail')]
    # The extra routes are the directory, patterns and investment overview.
    return (date.fromisoformat(d['checked_at']) == min(dates.values())
            and date.fromisoformat(d['source_edition']) <= dates['archive']
            and 0 < count(d['investment_latest_year']) <= dates['investment'].year
            and min(sections[:3]) > 0 and count(d['entity_count']) > 0
            and sum(sections) + 3 == count(d['sitemap_count']))


def fediverse(d):
    from import_checks import count
    start, end = date.fromisoformat(d['earliest']), date.fromisoformat(d['latest'])
    weeks = count(d['editions'])
    # Directory and country exports have different coverage. Only compare
    # aggregate country/software rows against servers in that same export.
    return (end <= date.fromisoformat(d['checked_at']) and 0 < weeks <= (end - start).days + 1
            and (weeks == 1) == (start == end)
            and 0 < count(d['country_software_rows']) <= count(d['represented_servers'])
            and weeks + count(d['country_profiles']) + count(d['software_profiles']) + 2
            == count(d['sitemap_pages']))


def labels(d):
    from import_checks import count, unique
    checked, attempted = date.fromisoformat(d['checked_at']), date.fromisoformat(d['last_attempt'])
    failed = unique(d['needs_review'])
    return (len(failed) <= count(d['scheduled_sources']) and date.fromisoformat(d['reviewed_at']) <= attempted
            and checked <= attempted and (bool(failed) or checked == attempted))


def receipts(d):
    from import_checks import count
    # The latest page list may be smaller than the historical union.
    histories = count(d['sitemap_count']) - count(d['receipt_count']) - 2
    editions = count(d['edition_count'])
    return (0 < count(d['page_count']) <= histories <= d['receipt_count']
            and 0 < editions <= d['receipt_count'] <= histories * (editions - 1) + d['page_count'])


def employers(d):
    from import_checks import count, instant
    period = datetime.strptime(d['edition'], '%B %Y').date()
    return (period <= date.fromisoformat(d['source_release']) <= instant(d['checked_at']).date()
            and re.fullmatch(r'https://www150\.statcan\.gc\.ca/t1/tbl1/en/tv\.action\?pid=33[0-9]{6}01', d['table']) is not None
            and 0 < count(d['industry_groups']) < count(d['result_pages']) and count(d['geographies']) > 0)


def collisions(d):
    from import_checks import REGIONS, count
    first, last = int(d['start']), int(d['end'])
    # Each annual table retains all jurisdictions plus Canada, including
    # rows where a rate is suppressed. Gaps in published years are possible.
    years, remainder = divmod(count(d['count']), len(REGIONS) + 1)
    return (not remainder and 0 < years <= last - first + 1
            and (years == 1) == (first == last) and last <= date.fromisoformat(d['retrieved']).year)


def rail(d):
    from import_checks import count, instant, unique
    captured = instant(d['captured']).date()
    rows = d['records']
    if (not 0 < len(unique(r['id'] for r in rows)) <= count(d['sourceRows'])
            or count(d['firstYear']) != captured.year - 2):
        return False
    previous = None
    for row in rows:
        day = date.fromisoformat(row['date'])
        key = day, row['id']
        if (not re.fullmatch(f'R{day:%y}[A-Z][0-9]{{4}}', row['id']) or row['mode'] != 'Rail'
                or day.year < d['firstYear'] or day > captured or previous and key >= previous):
            return False
        previous = key
    return True


def ballots(d):
    from import_checks import count, digest, instant
    latest = max(count(d['local_last_year']), count(d['national_last_year']))
    # Overlapping local races can replace national rows. Only a later
    # local year guarantees an additional race in the combined publication.
    races = count(d['national_races'])
    extra = int(d['local_last_year'] > d['national_last_year'])
    return (digest(d['sha256']) and count(d['file_id']) > 0 and latest <= instant(d['checked_at']).year
            and 0 < races <= count(d['national_records']) and races + extra <= count(d['count']))


def drop_in(d):
    from import_checks import count, instant
    days = [date.fromisoformat(day) for day in d['dates']]
    # No continuous date range is implied: holidays can have no sessions.
    return (bool(days) and days == sorted(set(days)) and days[0].isoformat() == d['first']
            and days[-1].isoformat() == d['last'] and 0 < count(d['locations']) <= count(d['count'])
            and len(days) <= d['count'] and date.fromisoformat(d['source_modified']) <= instant(d['checked_at']).date())


def recreation(d):
    from import_checks import count, instant
    # These flags overlap, and cover both recreation areas and facilities.
    total = count(d['facilities']) + count(d['areas'])
    return (date.fromisoformat(d['exportDate']) <= instant(d['checked']).date()
            and all(0 < count(d[key]) <= total for key in ('withMap', 'withState', 'withActivity', 'withAgency')))


def recreation_prices(d):
    """Match each table to its own latest saved edition, even if row counts coincide."""
    from import_checks import count, digest, instant, unique
    sources = {
        'ice': ('ice', 'youth-ice-rates'),
        'ski': ('ski', 'canada-lift-ticket-prices'),
        'clay': ('clay', 'canada-pottery-memberships'),
        'history': ('ice', 'canada-ice-price-history'),
        'rentals': ('ski', 'canada-ski-rental-prices'),
        'snowshoes': ('ski', 'canada-snowshoe-lenders'),
    }
    tables, checked, days = d['tables'], instant(d['checkedAt']), set()
    if tables.keys() != sources.keys():
        return False
    for key, table in tables.items():
        host, prefix = sources[key]
        history = table['history']
        if (not history or instant(table['checkedAt']) != checked
                or any(table[k] != history[-1][k] for k in
                       ('rows', 'file', 'csv', 'source', 'season', 'date', 'first', 'latest', 'capturedAt', 'sha256', 'digest'))):
            return False
        unique(row['file'] for row in history)
        previous = None
        for row in history:
            captured = instant(row['capturedAt'])
            day = date.fromisoformat(row['date'])
            if key == 'history':
                if row['season'] != 'multi-year':
                    return False
                suffix = ''
            else:
                if not re.fullmatch(r'20\d\d(?:-\d\d)?', row['season']):
                    return False
                suffix = '-' + row['season']
            # Multiple different editions may be captured on the same local day.
            stem = f"{key}/{day.isoformat()}-{row['digest'][:12]}"
            if (not count(row['rows']) or not digest(row['digest']) or not digest(row['sha256'])
                    or captured > checked or (previous and previous > captured)
                    or not captured.date() - timedelta(days=1) <= day <= captured.date()
                    or not date.fromisoformat(row['first']) <= date.fromisoformat(row['latest']) <= captured.date()
                    or row['source'] != f"https://{host}.meadowtrove.com/data/{prefix}{suffix}.csv"
                    or not re.fullmatch(re.escape(stem) + r'(?:-\d{6})?\.json', row['file'])
                    or row['csv'] != row['file'][:-5] + '.csv'):
                return False
            days.add(row['date'])
            previous = captured
    return (sorted(days) == d['history'] and d['latest'] == max(t['latest'] for t in tables.values())
            and count(d['rows']) == sum(count(t['rows']) for t in tables.values()))


def vendor_fees(d):
    from import_checks import REGIONS, count, digest, instant
    captured = instant(d['capturedAt'])
    kinds = {'farmers market, one day', 'craft show, whole show', 'convention artist table, whole show'}
    return (d['counts'].keys() == kinds and all(count(n) for n in d['counts'].values())
            and 0 < count(d['provinces']) <= min(len(REGIONS), count(d['rows']))
            and sum(d['counts'].values()) == d['rows'] and count(d['history']) > 0
            and date.fromisoformat(d['earliest']) <= date.fromisoformat(d['latest']) <= captured.date()
            and captured <= instant(d['checkedAt']) and digest(d['id']) and digest(d['fingerprint'])
            and bool(re.fullmatch(r'https://markets\.meadowtrove\.com/data/canada-booth-fees-20\d\d(?:-(?:20)?\d\d)?\.csv',
                                  d['source'])))


def vendor_rows(status, current):
    from import_checks import REGIONS, unique
    rows = current['rows']
    dates = [r['checked'] for r in rows]
    regions = {r['province'] for r in rows}
    # Reproduce the collector's normalized row digest. Raw CSV bytes have a separate ID.
    payload = json.dumps(rows, ensure_ascii=False, sort_keys=True, separators=(',', ':'), allow_nan=False) + '\n'
    return (status['id'] == current['id'] and len(unique(r['key'] for r in rows)) == status['rows']
            and regions <= REGIONS and len(regions) == status['provinces']
            and Counter(r['type'] for r in rows) == status['counts']
            and (min(dates), max(dates)) == (status['earliest'], status['latest'])
            and hashlib.sha256(payload.encode()).hexdigest() == status['fingerprint'])


def grouped(d, *, regional=False):
    from import_checks import REGIONS, count, unique
    groups = d['groups']
    labels = unique(r['label'] for r in groups)
    return (bool(labels) and (not regional or labels == REGIONS)
            and [r['label'] for r in groups] == sorted(labels)
            and all(r['file'] == f'group-{n}.json' and count(r['count']) > 0
                    for n, r in enumerate(groups, 1))
            and sum(r['count'] for r in groups) == count(d['count']))


CHECKS = {
    'tripbrief/data/entry-requirements.json': ('destination identities, entry sections and source fingerprints', destinations),
    'halifaxnext/status.json': ('schedule coverage, routes, trips and stop times', halifax),
    'movebench/data/status.json': ('expenditure profiles, table IDs and reference years', expenditures),
    'canadapulse/data/status.json': ('archived topic days and Canadian ranking coverage', readership),
    'planehere/registration/data/status.json': ('eligible registration marks, aircraft rows and capture dates', registrations),
    'planehere/airport-traffic/data/status.json': ('airport reporting coverage and traffic months', airports),
    'civicrevision/data/status.json': ('article coverage gaps, retained revisions and latest dates', revisions),
    'openseed/data/catalogue.json': ('catalogue IDs, provider counts and torrent manifests', seeds),
    'carbench/data/index.json': ('vehicle resource URLs, imported rows and model-year totals', vehicles),
    'dincompare/data/coverage/status.json': ('provincial DIN counts, source dates and Ontario search coverage', prescriptions),
    'selfhostfinder/data/catalogue.json': ('project IDs, source commit, categories and release dates', projects),
    'signalrelics/data/objects.json': ('museum object IDs, source links and year ranges', objects),
    'salestax/data/rates.json': ('regional tax periods and component combinations', taxes),
    'gamblingregulatorwatch/data/status.json': ('regulator checks, retained dates and failed sources', licences),
    'offshorerecords/data/status.json': ('component dates and published archive directories', offshore),
    'fedifootprint/data/status.json': ('weekly coverage, profile directories and server counts', fediverse),
    'maplelabel/data/status.json': ('automated label sources and retained check dates', labels),
    'slowweb/data/status.json': ('latest page list, historical receipts and profile totals', receipts),
    'mainstreetcensus/data/status.json': ('business edition, release date and industry coverage', employers),
    'collisionledger/data/edition.json': ('annual nationwide and provincial rate rows', collisions),
    'occurrenceatlas/data/rail.json': ('rail occurrence IDs, source row counts and date window', rail),
    'municipalballot/data/status.json': ('national candidacies, combined races and election years', ballots),
    'recreationatlas/places/toronto-drop-in/status.json': ('drop-in dates, locations and sessions', drop_in),
    'recreationatlas/us-data/status.json': ('US facilities and areas with map or activity data', recreation),
    'recreationatlas/data/prices/status.json': ('recreation price tables, source dates and saved editions', recreation_prices),
    'marketweekend/data/booths/status.json': ('vendor fee categories, dates and coverage', vendor_fees),
    'consultationwatch/data/index.json': ('consultation status files and registration counts', grouped),
    'terminalpulse/data/index.json': ('passenger movement files and airport totals', grouped),
    'pollutantledger/data/index.json': ('province and territory release files and totals', lambda d: grouped(d, regional=True)),
}


def municipalities(status, index):
    from import_checks import count, instant, unique
    groups = index['groups']
    unique(g['code'] for g in groups)
    unique(g['file'] for g in groups)
    # Protect against swapped place files, including two equally large races.
    for group in groups:
        province, place = group['code'].split(':', 1)
        filename = hashlib.sha256(group['code'].encode()).hexdigest()[:16] + '.json'
        if (group['name'] != f'{place}, {province}' or group['file'] != filename or not count(group['count'])):
            return False
    return (sum(g['count'] for g in groups) == count(status['count']) == count(index['count'])
            and index['count'] <= count(index['record_count'])
            and max(map(count, index['local_years'])) == count(status['local_last_year'])
            and date.fromisoformat(index['retrieved']) == instant(status['checked_at']).date())


def annual_rates(status, years):
    from import_checks import count
    numbers = [int(y['year']) for y in years]
    names = {'Canada', 'Newfoundland and Labrador', 'Prince Edward Island', 'Nova Scotia',
             'New Brunswick', 'Quebec', 'Ontario', 'Manitoba', 'Saskatchewan', 'Alberta',
             'British Columbia', 'Yukon', 'Northwest Territories', 'Nunavut'}
    if (not years or numbers != sorted(set(numbers), reverse=True)
            or years[0]['year'] != status['end'] or years[-1]['year'] != status['start']
            or count(status['count']) != len(years) * len(names)):
        return False
    for y in years:
        if not y['url'].rstrip('/').endswith('-' + y['year']) or y['rates'].keys() != names:
            return False
        for values in y['rates'].values():
            if len(values) != 6 or any(v is not None and not (type(v) in (float, int)
                                                             and math.isfinite(v) and v >= 0) for v in values):
                return False
        fatal, injury, deaths, serious, injuries = map(count, y['counts'])
        if fatal > deaths or injury > injuries or serious > injuries:
            return False
    return True


def draws(status, rounds):
    from import_checks import count, unique
    if (not rounds or len(unique(r['number'] for r in rounds)) != count(status['count'])
            or rounds[0]['date'] != status['end'] or rounds[-1]['date'] != status['start']):
        return False
    previous = date.fromisoformat(status['retrieved'])
    for row in rounds:
        day = date.fromisoformat(row['date'])
        # The source has both round 91a and 91b. Older instructions are
        # numbered HTML pages, newer ones identify the round in the query.
        key = row['number']
        if (not re.fullmatch('[1-9][0-9]*[a-z]?', key) or day > previous
                or not row['source'].endswith(('?q=' + key, '-' + key + '.html'))
                or count(row['score']) > 1200 or not count(row['invitations'])):
            return False
        previous = day
    return True


def movements(status, series):
    from import_checks import count, instant, unique
    rows, months = series['airports'], series['months']
    if (not rows or not months or months[0] != status['first'] or months[-1] != status['latest']
            or instant(status['checked_at']) != instant(series['checked_at']) or series['source'] != status['source']
            or len(unique(r['id'] for r in rows)) != count(status['airports'])):
        return False
    previous = None
    for month in months:
        stamp = date.fromisoformat(month + '-01')
        index = stamp.year * 12 + stamp.month
        if previous is not None and index != previous + 1:
            return False
        previous = index
    unique(vector for r in rows for vector in r['vectors'])
    for airport in rows:
        if len(airport['vectors']) != 3 or len(airport['values']) != len(months):
            return False
        for total, itinerant, local in airport['values']:
            if None not in (total, itinerant, local) and total != itinerant + local:
                return False
            for value in (total, itinerant, local):
                if value is not None:
                    count(value)
    return sum(r['values'][-1][0] is not None for r in rows) == count(status['reporting'])


COMPANIONS = {
    'marketweekend/data/booths/status.json': ('marketweekend/data/booths/current.json', 'vendor booth identities, fee fingerprint and regional totals', vendor_rows),
    'municipalballot/data/status.json': ('municipalballot/data/index.json', 'municipality filenames and race totals', municipalities),
    'collisionledger/data/edition.json': ('collisionledger/data/years.json', 'jurisdiction rate tables and casualty totals', annual_rates),
    'drawledger/data/edition.json': ('drawledger/data/rounds.json', 'immigration round numbers and instruction links', draws),
    'planehere/airport-traffic/data/status.json': ('planehere/airport-traffic/data/traffic.json', 'monthly airport movements and reporting totals', movements),
}
