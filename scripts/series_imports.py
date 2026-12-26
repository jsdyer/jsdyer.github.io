"""In-memory checks for published series, lookup tables and collection histories."""
from datetime import date, timedelta
import re
from urllib.parse import urlsplit

from history_imports import month, number


def broadband(d):
    from import_checks import REGIONS, count, unique
    # A provider may offer several technologies. Only the pair is a key.
    pairs = unique((provider, tech) for provider, tech in d['services'])
    return (date.fromisoformat(d['gridDate']) <= date.fromisoformat(d['built'])
            and date.fromisoformat(d['coverageDate']) <= date.fromisoformat(d['built'])
            and unique(code for code, name, n in d['regions']) == REGIONS
            and all(name and count(n) for code, name, n in d['regions'])
            and bool(unique(d['funds'])) and bool(pairs) and all(p for p, t in pairs)
            and {t for p, t in pairs} == unique(d['technologies']))


def mobile(d):
    from import_checks import REGIONS, count, digest, unique
    checked = date.fromisoformat(d['processed'])
    # Segments shared by providers collapse to one geometry. Tile names and
    # provider indices are local to the province, never global identifiers.
    if not digest(d['sha256']) or d['regions'].keys() != REGIONS:
        return False
    for region in d['regions'].values():
        if (not unique(region['providers']) or not unique(region['tiles'])
                or not 0 < count(region['segments']) <= count(region['rows'])
                or date.fromisoformat(region['fileDate']) > checked
                or any(not re.fullmatch(r'-?\d+_-?\d+', t) for t in region['tiles'])):
            return False
    return True


def telecom(d):
    from import_checks import REGIONS, count, unique
    measures = d['measures']
    unique(code for key, code, label, sheet in measures)
    # The two coverage sheets use different source columns.
    return (d['provinces'].keys() == REGIONS and count(d['places']) > 0 and count(d['prices']) > 0
            and {'fixed', 'gigabit', 'lte', 'nr'} <= unique(r[0] for r in measures)
            and all(label and count(sheet) == (2 if key in {'lte', 'nr', 'allmobile', 'hspa', 'ltea'} else 1)
                    for key, code, label, sheet in measures)
            and dict((key, code) for key, code, *_ in measures).items()
            >= {'fixed': '50/10/U', 'gigabit': 'Gigabit', 'lte': 'LTE', 'nr': 'NR'}.items())


def onion(d):
    from import_checks import count
    days, series = count(d['days']), d['world']
    if (not days or date.fromisoformat(d['first']) + timedelta(days=days - 1) > date.fromisoformat(d['refreshed'])
            or not {'relay', 'bridge', 'relays', 'bridges', 'advertised', 'used', 'addresses', 'traffic'} <= series.keys()
            or not d['countries'] or not all(re.fullmatch('[a-z]{2}', cc) and sources in
                 (['relay'], ['bridge'], ['relay', 'bridge']) for cc, sources in d['countries'].items())):
        return False
    for values in series.values():
        if len(values) != days or any(v is not None and (not number(v) or v < 0) for v in values):
            return False
    # Paired comparison days must retain missing slots on both axes.
    for group in ('small', 'medium', 'large', 'timeouts', 'failures'):
        for a, b, n in zip(*(series[group + '_' + s] for s in ('public', 'onion', 'count'))):
            if n is None:
                if a is not None or b is not None:
                    return False
            elif not count(n) or a is None or b is None or (group in ('timeouts', 'failures') and max(a, b) > 100):
                return False
    return True


def rolling(d):
    from import_checks import instant
    return min(map(instant, d['rolling_cases'].values())) == instant(d['oldest_retrieval'])


def outcomes(cases):
    from import_checks import count, instant, unique
    if not unique(c['id'] for c in cases):
        return False
    for case in cases:
        start, stop = (date.fromisoformat(case[k]) for k in ('since', 'until'))
        if (not start < stop or ('days' in case and (stop - start).days != count(case['days']))
                or ('eventDate' in case and not start <= date.fromisoformat(case['eventDate']) < stop)
                or ('days' in case and stop > instant(case['capturedAt']).date())):
            return False
        totals = {}
        for row in case['rows']:
            day = row['date']
            if day in totals or not start <= date.fromisoformat(day) < stop:
                return False
            totals[day] = [count(row[k]) for k in ('ok', 'anomaly', 'confirmed', 'failure')]
        # This breakdown is optional. When present it must reproduce each
        # dated outcome, even if swapping whole days preserves the grand total.
        if case['networks']:
            actual = {}
            for days in case['networks'].values():
                for day, cells in days.items():
                    if len(cells) != 4 or day not in totals:
                        return False
                    values = actual.setdefault(day, [0] * 4)
                    for i, n in enumerate(cells):
                        values[i] += count(n)
            if actual != totals:
                return False
    return True


def notices(d):
    from import_checks import count, instant, unique
    rows = d['notices']
    # Update notices can repeat a serial. Public source paths are distinct.
    unique(r['path'] for r in rows)
    matched = {code for r in rows for code in r['matched']}
    for row in rows:
        cited = unique(row['cves'])
        if cited & matched != unique(row['matched']):
            return False
    return (sum(bool(r['matched']) for r in rows) == count(d['matchedNotices'])
            and len(matched) == count(d['matchedCVEs'])
            and max(date.fromisoformat(r['updated']) for r in rows)
            == date.fromisoformat(d['latest']) <= instant(d['checked']).date())


def valid_score(pair):
    return pair is None or (len(pair) == 2 and all(number(n) and 0 <= n <= 1 for n in pair))


def catalogue(d, scores=False):
    from import_checks import count, instant, unique
    released = instant(d['kevDate' if scores else 'released'])
    built = instant(d['built'])
    if not unique(r['id'] for r in d['rows']) or released > built:
        return False
    if scores and (date.fromisoformat(d['epssDate']) > built.date()
                   or not all(map(valid_score, d['featuredScores'].values()))):
        return False
    for row in d['rows']:
        key = row['id']
        added = date.fromisoformat(row['added'])
        if (not re.fullmatch(r'CVE-\d{4}-\d{4,}', key)
                or added > released.date() or added > date.fromisoformat(row['due'])):
            return False
        if scores:
            if not valid_score(row['score']) or row['score'] != d['featuredScores'].get(key, row['score']):
                return False
        elif count(row['year']) != int(key[4:8]):
            return False
    return True


def monthly(d):
    from import_checks import count, instant, month_index
    rows, stamp = d['months'], instant(d['checked']).date()
    start = month_index(d['first'])
    return (0 < len(rows) == count(d['count']) and count(d['refreshed']) <= len(rows)
            and rows[-1]['month'] == d['latest']
            and all(month_index(r['month']) == start + i and count(r['count'])
                    and r['month'] < date.fromisoformat(r['checked']).isoformat()[:7]
                    and date.fromisoformat(r['checked']) <= stamp for i, r in enumerate(rows)))


def quarters(d):
    from import_checks import instant
    periods = list(map(date.fromisoformat, d['quarters']))
    return (bool(periods) and periods[0] <= date.fromisoformat(d['updated']) <= instant(d['checked_at']).date()
            and all(p.day == 1 and p.month in (2, 5, 8, 11) for p in periods)
            and all(12 * (a.year - b.year) + a.month - b.month == 3 for a, b in zip(periods, periods[1:])))


def report_date(link, end, checked):
    stamp = date.fromisoformat(end)
    url = urlsplit(link)
    return (stamp <= date.fromisoformat(checked) and end[5:] in ('03-31', '09-30')
            and url.hostname in {'crtc.gc.ca', 'www.crtc.gc.ca'}
            and bool(re.fullmatch(r'/(eng|fra)/internet/pub/' + stamp.strftime('%Y%m%d') + r'\.htm', url.path)))


def six_months(d):
    previous = None
    for r in d['periods']:
        start = date.fromisoformat(r['start'])
        end = date.fromisoformat(r['end'])
        if (not report_date(r['source'], r['end'], d['reviewed']) or not 180 <= (end - start).days <= 183
                or (previous is not None and start != previous + timedelta(days=1))):
            return False
        # Whole-number percentages can round to 99 or 101.
        for values in (r['channels'], r['sms']):
            if values and (not all(number(v) and 0 <= v <= 100 for v in values.values())
                           or abs(sum(values.values()) - 100) > len(values) / 2):
                return False
        if not r['channels']:
            return False
        previous = end
    return previous is not None


def memory(d):
    from import_checks import instant, unique
    built = date.fromisoformat(d['built'])
    records = d['records']
    return (bool(unique(r['code'] for r in records)) and instant(d['retrievedAt']).date() <= built
            and all(r['institution'] and r['title'] and r['link'] and date.fromisoformat(r['modified']) <= built
                    for r in records))


def linked(dataset, resource):
    return resource.startswith(dataset.replace('/data/en/dataset/', '/data/dataset/') + '/resource/')


def disclosures(d, kind, prefix):
    from import_checks import count, instant
    n = count(d['count'])
    # Both builders write 200 records per detail file, zero-based.
    return (d['kind'] == kind and linked(d['dataset'], d['csv']) and 0 < count(d['institutions']) <= n
            and len(d['shards']) == (n + 199) // 200
            and all(file == f'{prefix}-{i:02d}.json.gz' for i, file in enumerate(d['shards']))
            and max(date.fromisoformat(d[k]) for k in ('modified', 'latest')) <= instant(d['generated']).date())


def register(d):
    from import_checks import digest, unique
    organizations = {}
    if (not unique(r['id'] for r in d['records']) or not digest(d['sha256']) or not linked(d['catalogue'], d['source'])
            or date.fromisoformat(d['updated']) > date.fromisoformat(d['built'])):
        return False
    for r in d['records']:
        # A department may list the same tool more than once. The source ID
        # combines a reporting cycle and organization with its entry number.
        prefix, suffix = r['id'].rsplit('-', 1)
        if (not suffix.isdigit() or organizations.setdefault(prefix, r['organization']) != r['organization']
                or not all(r[k] for k in ('name', 'nameFr', 'organization', 'description', 'descriptionFr'))):
            return False
    return True


def removals(d):
    from import_checks import count
    return (d['mode'] == 'graveyard' and not d['shards'] and count(d['count']) >= 100
            and len(d['index']) == (d['count'] + 11999) // 12000
            and all(name == f'index-{i}.json.gz' for i, name in enumerate(d['index']))
            and date.fromisoformat(d['newest']) <= date.fromisoformat(d['publisherDate']) <= date.fromisoformat(d['built']))


def trails(d):
    from import_checks import count, instant
    regions = d['regions']
    return ({'toronto', 'vancouver', 'langley', 'halifax', 'surrey', 'saanich',
             'hamilton', 'kitchener', 'waterloo'} <= regions.keys()
            and min(instant(r['retrieved_at']) for r in regions.values()) == instant(d['oldest_retrieval'])
            and all(count(r['segments']) and date.fromisoformat(r['source_updated']) <= instant(r['retrieved_at']).date()
                    for r in regions.values()))


def wrecks(d):
    from import_checks import count, digest, instant, unique
    meta = d['meta']
    rows = d['rows']
    # Several wrecks can share a position or a map feature. Ontario guide
    # entries are independent of the Nova Scotia map service.
    if (not digest(meta['csvSha256']) or len(unique(r['id'] for r in rows)) != count(meta['mapped'])
            or not 0 < len(rows) <= min(count(meta['count']), count(meta['atlasMapped']))
            or sum(r['id'].startswith('on-fathom-') for r in rows) != count(meta['ontarioCount'])
            or instant(meta['sourceUpdated']) > instant(meta['checked'])):
        return False
    for r in rows:
        lon, lat = r['point']
        if (not number(lon) or not number(lat) or not -180 <= lon < 0 < lat <= 90
                or (r['mapId'] is None) != r['id'].startswith('on-fathom-')):
            return False
    return True


def heritage(d):
    from import_checks import REGIONS, count, digest, instant, unique
    # The source also contains entries outside the Canadian selection.
    return (0 < count(d['count']) <= count(d['sourceRows']) and digest(d['sourceSha256'])
            and linked(d['catalogUrl'], d['downloadUrl']) and d['provinces'].keys() == REGIONS
            and bool(unique(d['designations'])) and bool(unique(d['themes'].values()))
            and date.fromisoformat(d['extractDate']) <= date.fromisoformat(d['resourceDate'])
            <= instant(d['builtAt']).date())


def photos(d):
    from import_checks import count, unique
    rows = d['photos']
    latest = date.fromisoformat(d['retrieved']).year
    # Archive links can repeat or be absent. Use local and accession IDs.
    unique(r[1] for r in rows)
    return (0 < len(unique(r[0] for r in rows)) == count(d['count'])
            and all(1800 <= count(year) <= latest and number(lat) and number(lon)
                    and 44 <= lat <= 46 and -65 <= lon <= -62
                    for key, ref, year, lat, lon, link in rows))


def licences(d):
    from import_checks import count, instant
    return (d['coverage'] == 'full' and 0 < count(d['mapped']) <= count(d['licences'])
            and instant(d['retrieved_at']).strftime('%Y%m%dT%H%M%SZ') == d['retrieved'])


def cameras(d):
    from import_checks import count, instant
    areas = d['areas']
    return ({'bc', 'calgary', 'toronto', 'ns', 'nl', 'van', 'surrey'} <= areas.keys()
            and min(instant(r['retrieved']) for r in areas.values()) == instant(d['retrieved'])
            and sum(count(r['cameras']) for r in areas.values()) == count(d['cameras'])
            and count(d['highways']) <= d['cameras']
            and all(type(r['retained']) is bool for r in areas.values())
            and not all(r['retained'] for r in areas.values()))


# Statistics Canada combines the four Atlantic provinces in a single table.
# The three territories likewise use one table. Keep all 13 geography keys.
TABLES = {region: str(178 + i) for i, members in enumerate(
    ['NL PE NS NB', 'QC', 'ON', 'MB', 'SK', 'AB', 'BC', 'YT NT NU']) for region in members.split()}


def services(d):
    from import_checks import count, instant, unique
    rows = d['regions']
    if (unique(r['code'] for r in rows) != TABLES.keys()
            or sum(count(r['count']) for r in rows) != count(d['services'])
            or not date(count(d['through']), 1, 1) <= date.fromisoformat(d['released'])
            <= instant(d['retrieved']).date() <= instant(d['checked_at']).date()):
        return False
    for r in rows:
        table = f"35-10-0{TABLES[r['code']]}-01"
        if not r['count'] or r['table'] != table or urlsplit(r['source']).query != 'pid=' + table.replace('-', ''):
            return False
    return True


def satellites(d):
    from import_checks import count, instant, unique
    rows = d['objects']
    unique(r['name'] for r in rows)
    if not unique(count(r['omm']['NORAD_CAT_ID']) for r in rows):
        return False
    # A propagated epoch may be slightly ahead of the retrieval time.
    for r in rows:
        orbit = r['omm']
        instant(orbit['EPOCH'])
        for field, high in [('ECCENTRICITY', 1), ('INCLINATION', 180), ('RA_OF_ASC_NODE', 360),
                            ('ARG_OF_PERICENTER', 360), ('MEAN_ANOMALY', 360)]:
            v = orbit[field]
            if not number(v) or not 0 <= v <= high or (field == 'ECCENTRICITY' and v == 1):
                return False
        if not number(orbit['MEAN_MOTION']) or orbit['MEAN_MOTION'] <= 0:
            return False
    return True


def observations(d):
    from import_checks import unique
    rows = d['records']
    targets = {r['title'] for r in rows}
    if (not unique(r['fields']['Observation ID'] for r in rows)
            or d['coverage'] != f'{len(rows)} observations · {len(targets)} targets'):
        return False
    for r in rows:
        f = r['fields']
        if ((r['a'], r['b'], r['c'], r['date']) != (f['Telescope'], f['Product type'], r['title'],
                                                  f['Observation start (UTC)'])
                or not date.fromisoformat(r['date']) <= date.fromisoformat(f['Sample checked (UTC)'])
                <= date.fromisoformat(d['updated'])):
            return False
    return True


def captures(d):
    from import_checks import count, instant, unique
    rows = d['captures']
    if not unique(r['date'] for r in rows) or max(instant(r['captured']) for r in rows) > instant(d['built']):
        return False
    for row in rows:
        coverage = row['coverage']
        # Older partial captures carry a status message per missing product.
        # Never require success or expose the message in the dashboard.
        required = {'kp', 'sun', 'asteroids', 'earth', 'apod', 'events'}
        if (date.fromisoformat(row['date']) != instant(row['captured']).date()
                or not required <= row['status'].keys() or not all(row['status'][p] for p in required)
                or not all(count(coverage[key]) for key in ('apod_days', 'asteroid_days', 'space_weather_days'))):
            return False
    return True


def features(d):
    from import_checks import count
    return ({'Mars', 'Moon'} <= d['bodies'].keys() and all(d['bodies'].values())
            and sum(map(count, d['bodies'].values())) == count(d['features']))


def source_books(d):
    from import_checks import instant
    sources = d['sources']
    filing = month(d['filings_through'])
    year = d['rates_through']
    if (sources.keys() != {'counts', 'rates'} or not re.fullmatch(r'\d{4}', year)
            or filing > instant(sources['counts']['retrieved_at']).date()
            or int(year) > instant(sources['rates']['retrieved_at']).year
            or instant(d['oldest_retrieval']) != min(instant(s['retrieved_at']) for s in sources.values())):
        return False
    for key, dataset, pattern in (
        ('counts', '746709f1-c729-44a1-ba84-7be5eadd3664', r'historical_insolvency_statistics_monthly_[^/]+\.xlsx'),
        ('rates', '0e52f1b0-089a-430e-bbd1-1367d7328a2e', r'insolvency_rates_[^/]+_en\.xls')):
        location = urlsplit(sources[key]['file'])
        if (sources[key]['dataset'] != 'https://open.canada.ca/data/en/dataset/' + dataset
                or location.hostname != 'ised-isde.canada.ca'
                or not re.fullmatch(pattern, location.path.split('/')[-1], re.I)):
            return False
    return True


def adds(values, whole, first, second):
    # A blank is unknown. Only reconcile a complete triplet.
    return all(None in triplet or triplet[0] == triplet[1] + triplet[2]
               for triplet in zip(values[whole], values[first], values[second]))


def insolvency(d, snapshot):
    from import_checks import REGIONS, count, month_index
    if d['sources'] != snapshot['sources'] or snapshot['version'] != 1:
        return False
    data, rates = snapshot['counts'], snapshot['rates']
    periods = data['periods']
    if (not periods or periods[-1] != d['filings_through'] or periods[0] != '1987-01'
            or any(month_index(p) != month_index(periods[0]) + i for i, p in enumerate(periods))
            or data['values'].keys() != data['areas'].keys() or data['areas'].keys() != REGIONS | {'CA'}):
        return False
    measures = ['insolvency', 'bankruptcy', 'proposal']
    groups = ['total', 'consumer', 'business', 'corporate']
    fields = {g + '-' + m for g in groups for m in measures}
    for series in data['values'].values():
        if series.keys() != fields or any(len(v) != len(periods) for v in series.values()):
            return False
        for values in series.values():
            for n in values:
                if n is not None:
                    count(n)
        # Corporate filings overlap business filings. Do not add them again.
        if (not all(adds(series, *(g + '-' + m for m in measures)) for g in groups)
                or not all(adds(series, *(g + '-' + m for g in groups[:3])) for m in measures)):
            return False
    # Rates can have different start years, denominators and rounding.
    # Check their year axes and area identities independently of counts.
    if not {'consumer-regions', 'business-regions', 'consumer-metros',
            'business-metros', 'business-sectors'} <= rates.keys():
        return False
    for key, book in rates.items():
        years = book['periods']
        if (not years or years[-1] != d['rates_through'] or not book['areas']
                or any(y != str(int(years[0]) + i) for i, y in enumerate(years))
                or book['areas'].keys() != book['values'].keys()
                or (key.endswith('-regions') and not data['areas'].items() <= book['areas'].items())):
            return False
        for area, series in book['values'].items():
            if (series.keys() != set(measures)
                    or any(len(v) != len(years) or any(n is not None and (not number(n) or n < 0) for n in v)
                           for v in series.values())):
                return False
    return True


def collectors(d):
    from import_checks import count, instant
    first, last = date.fromisoformat(d['first']), date.fromisoformat(d['latest'])
    return (first <= last < instant(d['checked']).date()
            and 0 < count(d['samples']) <= (last - first).days + 1 and count(d['stations']) >= 2)


def collector_history(d, history):
    from import_checks import count, instant, unique
    days = history['observations']
    # A checked backfill date can lack observations. A station may enter or
    # leave the sample. The station total applies only to the latest day.
    if (len(days) != count(d['samples']) or min(days) != d['first'] or max(days) != d['latest']
            or len(days[d['latest']]) != count(d['stations'])):
        return False
    checked = instant(d['checked']).date()
    if any(date.fromisoformat(day) >= checked for day in unique(history['checkedDates'])):
        return False
    for day, stations in days.items():
        if not stations or date.fromisoformat(day) >= checked:
            return False
        for row in stations.values():
            if len(row) != 4 or any(v is not None and count(v) >= 10**10 for v in row):
                return False
    return True


def seasons(d):
    from import_checks import count
    # Only completed calendar seasons are eligible for the archive.
    checked = date.fromisoformat(d['retrieved'])
    return (date.fromisoformat(d['sourceUpdated']) <= checked
            and 0 < count(d['firstSeason']) <= count(d['lastSeason']) < checked.year
            and 2000 <= count(d['tracks']) <= count(d['positions']) and d['positions'] >= 100000
            and 0 < count(d['harbourWindows']) <= d['tracks'])


def evenings(d):
    from import_checks import count, instant
    # Each of the two sites has the same rolling span and a separate
    # 14-evening example, 18–31 March 2024. Both endpoints are included.
    start = date.fromisoformat(d['coverage_start'])
    end = date.fromisoformat(d['coverage_end'])
    retrieved = date.fromisoformat(d['retrieved'])
    return (retrieved == instant(d['retrieved_at']).date()
            and 7 <= (retrieved - start).days <= 8 and (end - start).days == 127
            and count(d['evenings']) == 2 * ((end - start).days + 1 + 14))


COMPANIONS = {
    'routearchaeologist/collectors/status.json': ('routearchaeologist/collectors/history.json',
        'sample dates, station counts and observation columns', collector_history),
    'insolvencyatlas/data-status.json': ('insolvencyatlas/snapshot.json', 'monthly filing totals and annual rate series', insolvency),
}


CHECKS = {
    'routearchaeologist/collectors/status.json': ('historical sample range and station coverage', collectors),
    'stormtracks/data-status.json': ('completed storm seasons and track coverage', seasons),
    'otherworldnames/crater-light-status.json': ('both observing sites and archived example nights', evenings),
    'broadbandatlas/data/index.json': ('regional coverage and technology keys', broadband),
    'broadbandatlas/data/mobile/index.json': ('provincial road segments and tile identities', mobile),
    'telecompulse/data/manifest.json': ('broadband measures and source columns', telecom),
    'onionpulse/data/snapshot.json': ('dated network series and paired observation gaps', onion),
    'blockedorgone/data-status.json': ('oldest rolling case retrieval', rolling),
    'blockedorgone/snapshots.json': ('daily outcome totals across reporting networks', outcomes),
    'exploitgraveyard/data/canada.json': ('Canadian notice matches and unique references', notices),
    'exploitgraveyard/data/kev.json': ('published identifiers and listing dates', catalogue),
    'patchsignal/kev.json': ('published score pairs and catalogue dates', lambda d: catalogue(d, True)),
    'patchsignal/months.json': ('complete monthly reporting periods', monthly),
    'registrarwatch/data/index.json': ('quarterly publication dates', quarters),
    'abusepulse/data/snapshots.json': ('six-month reports and channel shares', six_months),
    'abusepulse/data/source-status.json': ('CRTC publication and reporting period',
        lambda d: report_date(d['source'], d['period_end'], d['checked_at'])),
    'governmentmemory/records.json': ('record codes and source revision dates', memory),
    'ministersays/data/manifest.json': ('question period note files and source identity',
        lambda d: disclosures(d, 'question-period', 'fields')),
    'wrongdoings/data/manifest.json': ('disclosure files and source identity',
        lambda d: disclosures(d, 'wrongdoing', 'search')),
    'algorithmwatch/register.json': ('bilingual records and organization codes', register),
    'datasetexplorer/opendatagraveyard/data/manifest.json': ('deletion index coverage and publication dates', removals),
    'trailglass/data/status.json': ('municipal trail coverage and retained dates', trails),
    'shipwrecks/data/nearby.json': ('wreck IDs, mapped rows and guide entries', wrecks),
    'forgottenplaces/data/manifest.json': ('heritage resource identity and Canadian coverage', heritage),
    'halifaxtimelens/data/photos.json': ('photo accessions and Halifax locations', photos),
    'langleytrades/data/status.json': ('licence coverage and retrieval timestamps', licences),
    'highwayframe/data/status.json': ('camera totals and oldest area retrieval', cameras),
    'violationsheet/data/status.json': ('regional services and Statistics Canada table numbers', services),
    'satpasses/elements.json': ('satellite identifiers and orbital element ranges', satellites),
    'skyarchive/catalog.json': ('observation identities and target counts', observations),
    'nasa/data/index.json': ('capture dates and reported product coverage', captures),
    'otherworldnames/data-status.json': ('named features per celestial body', features),
    'insolvencyatlas/data-status.json': ('monthly and annual insolvency sources', source_books),
}
