"""Match release summaries to the actual browser data for the same edition."""
from collections import Counter
from datetime import date, datetime, timedelta, timezone
from hashlib import sha256
import json
import math
import re
from urllib.parse import urlsplit


def encoded_hash(rows):
    # Match the collector's canonical JSON, including its final newline.
    payload = json.dumps(rows, ensure_ascii=False, sort_keys=True, separators=(',', ':'), allow_nan=False)
    return sha256((payload + '\n').encode()).hexdigest()


def increasing(keys):
    return all(a < b for a, b in zip(keys, keys[1:]))


def captured(status, data):
    from import_checks import instant
    return (all(status[k] == data[k] for k in ('captured_at', 'checked_at', 'status', 'schema'))
            and instant(data['captured_at']) <= instant(data['checked_at']))


def songs(d, songs):
    from import_checks import count
    # A title and artist can have several legitimate CRTC rulings.
    return (0 < len(songs) == count(d['count'])
            and date.fromisoformat(d['edition']) <= date.fromisoformat(d['retrieved'])
            and urlsplit(d['source']).hostname == 'open.canada.ca'
            and all(len(row) == 10 and all(type(v) is str for v in row)
                    and row[0].strip() and row[1].strip() and row[2] in ('Yes', 'No') for row in songs))


def captures(d, captures):
    from import_checks import count
    total = sampled = 0
    bounds = []
    for years in captures.values():
        for year, row in years.items():
            first, last = row['first'][0], row['last'][0]
            if (not first.startswith(year) or not last.startswith(year) or first > last
                    or count(row['versions']) > count(row['count'])):
                return False
            for stamp in (first, last):
                bounds.append(datetime.strptime(stamp, '%Y%m%d%H%M%S').date())
            total += row['count']
            if row.get('text'):
                stamp = row['text']['stamp']
                if not first <= stamp <= last or not re.fullmatch('[0-9]{14}', stamp):
                    return False
                if datetime.strptime(stamp, '%Y%m%d%H%M%S').strftime('%Y') != year:
                    return False
                sampled += 1
    return (captures.keys() <= d['sources'].keys() and len(captures) == count(d['indexed_networks'])
            and len(d['sources']) == count(d['configured_networks'])
            and total == count(d['count']) and sampled == count(d['samples'])
            and min(bounds).isoformat() == d['start'] and max(bounds).isoformat() == d['end'])


def outages(d, events):
    from import_checks import count
    cases = events['cases']
    regions = set()
    for row in cases.values():
        if (date.fromisoformat(row['start']) > date.fromisoformat(row['end'])
                or (row.get('peer') and row['peer'] not in cases)):
            return False
        regions.add(row['region'])
    return (d['retrieved'] == events['retrieved'] and len(regions) == count(d['regions'])
            and sum(not code.startswith('recent-') for code in cases) == count(d['cases'])
            and sum(len(c['bulletins']) for c in cases.values()) == count(d['bulletins']) == count(events['bulletins']))


def hosted(d, history):
    from import_checks import count, unique
    rows = d['rows']
    if len(unique(r['id'] for r in rows)) != count(d['count']) or not rows:
        return False
    domains = {r['network_domain'] for r in rows if r.get('network_domain')}
    for name in domains:
        dates = [date.fromisoformat(o['date']) for o in history['domains'][name]['observations']]
        if not dates or not increasing(dates) or dates[-1] > date.fromisoformat(history['last_attempt']):
            return False
    return bool(domains)


def tide_summary(d, doc, daily):
    from import_checks import count, instant, digest, unique
    stations = doc['stations']
    ids = unique(s['id'] for s in stations)
    if not ids or any(doc[k] != d[k] for k in ('start', 'through', 'retrieved')):
        return False
    if daily:
        start, stop = instant(d['start']), instant(d['through'])
        if (len(unique(s['station_id'] for s in stations)) != count(d['stations'])
                or doc['source'] != d['source']):
            return False
    else:
        if not digest(d['source_sha256']) or doc['source_sha256'] != d['source_sha256']:
            return False
        start = date.fromisoformat(d['start'])
        stop = date.fromisoformat(d['through']) + timedelta(days=1)
    total = 0
    for s in stations:
        if daily:
            if not digest(s['source_sha256']):
                return False
            times = []
            for e in s['events']:
                if e['kind'] not in ('low', 'high') or type(e['height']) not in (int,float) or not math.isfinite(e['height']):
                    return False
                times.append(instant(e['time']))
        else:
            times = []
            for stamp, height in s['lows']:
                if type(stamp) is not int or type(height) is not int:
                    return False
                times.append(datetime(1970, 1, 1, tzinfo=timezone.utc) + timedelta(minutes=stamp))
        if not times or not increasing(times):
            return False
        a, b = times[0], times[-1]
        if not start <= (a if daily else a.date()) <= (b if daily else b.date()) < stop:
            return False
        total += len(times)
    return total == count(d['records']) and (daily or total == count(doc['records']))


def birds(d, data):
    from import_checks import count, unique
    rows = data['records']
    keys = unique((s['species'], s['province']) for s in data['sources'])
    groups = Counter((r['species'], r['province']) for r in rows)
    return (d['tool'] == data['tool'] == 'dawnchorus' and captured(d, data)
            and len(unique(r['id'] for r in rows)) == count(d['record_count']) > 0
            and len({r['species'] for r in rows}) == count(d['species_count'])
            and groups.keys() <= keys
            and all(groups[s['species'], s['province']] == count(s['retained']) <= count(s['received'])
                    for s in data['sources'])
            and encoded_hash(rows) == data['records_sha256'])


def radar(d, data):
    from import_checks import count, instant, unique
    countries = unique(r['country'] for r in data['traffic'])
    if ('CA' not in countries or d['tool'] != 'radarscope' or d['tool'] != data['tool']
            or not captured(d, data) or len(data['outages']) != count(d['outage_count'])):
        return False
    points = 0
    for row in data['traffic']:
        dates = [instant(s) for s in row['timestamps']]
        values = row['values']
        if (len(dates) != len(values) or not dates
                or any(b-a != timedelta(hours=1) for a,b in zip(dates, dates[1:]))
                or all(v is None for v in values)
                or any(v is not None and (type(v) not in (int,float) or not 0 <= v <= 1) for v in values)):
            return False
        points += len(dates)
    contents = {k: data[k] for k in ('traffic','ip_versions','outages','outage_coverage')}
    return points == count(d['record_count']) and encoded_hash(contents) == data['content_sha256']


def specimens(d, doc):
    from import_checks import count, unique
    rows = doc['records']
    groups = doc['cohorts']
    keys = unique((r['region'], r['era']) for r in groups)
    totals = Counter((r['region'], r['era']) for r in rows)
    return (d['captured_at'] == doc['captured_at'] and d['tool'] == 'museumdrawer'
            and len(unique(r['id'] for r in rows)) == count(d['record_count']) == count(d['records']) > 0
            and totals.keys() <= keys and all(r['region'] in doc['regions'] and r['dataset'] in doc['datasets'] for r in rows)
            and all(totals[r['region'],r['era']] == count(r['loaded']) for r in groups))


def forecasts(d, doc):
    from import_checks import count, instant, unique
    stations = unique(s['id'] for s in doc['stations'])
    areas = {s['forecastId'] for s in doc['stations']}
    stamp = instant(d['retrieved_at'])
    if not (instant(doc['capturedAt']) == stamp == instant(doc['captures'][-1]['capturedAt'])
            and len(stations) == count(d['stations']) > 0):
        return False
    for group in ('observations', 'forecasts'):
        if (len(unique(r['id'] for r in doc[group])) != count(d[group])
                or any(instant(r['capturedAt']) > stamp for r in doc[group])):
            return False
    return (all(r['stationId'] in stations for r in doc['observations'])
            and all(r['areaId'] in areas for r in doc['forecasts']))


def airports(d, picker):
    from import_checks import count, instant, unique
    codes = unique(a['icao'] for a in picker['airports'])
    captures = picker['captures']
    # Counts on the picker are cumulative for the currently retained window.
    if (not captures or len(codes) != count(d['airportCount']) or not codes
            or not picker['latestReports'].keys() <= codes
            or not increasing([instant(r['at']) for r in captures])
            or not (picker['retrievedAt'] == d['retrievedAt'] == captures[-1]['at'])):
        return False
    for key, total in [('observations','observationCount'), ('forecasts','forecastCount')]:
        amounts = [count(c[key]) for c in captures]
        if sorted(amounts) != amounts or amounts[-1] != count(d[total]):
            return False
    return all(re.fullmatch('[A-Z]{4}', c) for c in codes) and bool(captures[-1]['airports']) and unique(captures[-1]['airports']) <= codes


def headlines(d, doc):
    from import_checks import count, instant
    weeks = doc['weeks']
    if not (d['collection'] == doc['collection'] and len(weeks) == count(d['weeks']) > 0
            and sum(count(w['size']) for w in weeks) == count(d['headlines'])
            and instant(d['stories_checked']).date() >= date.fromisoformat(d['through'])):
        return False
    monday = date.fromisoformat(weeks[0]['start'])
    for i,w in enumerate(weeks):
        if monday + timedelta(weeks=i) != date.fromisoformat(w['start']):
            return False
        for word, offsets in w['words'].items():
            if (not word or not offsets or not increasing(offsets)
                    or any(count(n) >= w['size'] for n in offsets)):
                return False
    return monday.weekday() == 0 and monday + timedelta(weeks=len(weeks), days=-1) == date.fromisoformat(d['through'])


def summary_records(slug, d, doc):
    from import_checks import count, instant, unique
    rows = doc['records']
    def identities(items):
        unique(s['name'] for s in items)
        # Only the full file includes source explanations.
        return {(s['name'], s['status'], s['url']) for s in items}
    if (d['id'] != slug or not captured(d, doc) or identities(doc['sources']) != identities(d['sources'])
            or len(unique(row['id'] for row in rows)) != count(d['records'])):
        return False
    if slug == 'scanreceipt':
        return all(len(r['requests']) == count(r['request_count']) and
                   instant(r['scanned_at']) <= instant(doc['checked_at']) for r in rows)
    for row in rows:
        unique(m['label'] for m in row['months'])
        if (sum(count(m['count']) for m in row['months']) != count(row['count'])
                or row['count'] > count(row['queried_rows'])):
            return False
    return True


def network_summary(d, rows):
    from import_checks import count, unique
    # Registry assignments can overlap. A union across networks is not a sum.
    if (len(unique(count(r[0]) for r in rows)) != count(d['count']) or not rows
            or sum(r[2] is True for r in rows) != count(d['routed'])):
        return False
    for _, name, active, v4, v6, size4, size6 in rows:
        if not name or type(active) is not bool:
            return False
        for histogram, width in ((v4,32),(v6,128)):
            if not all(prefix.isdecimal() and 0 < int(prefix) <= width and count(n) > 0
                       for prefix,n in histogram.items()):
                return False
        if (count(size4) > 2**32 or not size6.isdecimal() or int(size6)>2**128
                or bool(v4) != bool(size4) or bool(v6) != bool(int(size6))):
            return False
    # Country-report routing and a ten-peer RIS observation have independent
    # dates and criteria. Account for every discrepancy, in either direction.
    routed = {r[0] for r in rows if r[2]}
    four = {r[0] for r in rows if r[3]}
    six = {r[0] for r in rows if r[4]}
    observed = four | six
    if 'visibility' not in d:
        return not (observed - routed)  # Preserve the check for historic editions.
    visibility = d['visibility']
    if (count(d['min_peers']) != 10 or not isinstance(visibility, dict)
            or max(date.fromisoformat(d[k]) for k in ('registry','v4','v6')) > date.fromisoformat(d['retrieved'])):
        return False
    expected = dict(ipv4=len(four), ipv6=len(six), either=len(observed), both_sources=len(routed & observed),
                    registry_only=sorted(routed - observed), ris_only=sorted(observed - routed),
                    rows_sha256=encoded_hash(rows))
    # Canonical JSON also separates true from 1 and 1.0 from integer counts.
    return encoded_hash(visibility) == encoded_hash(expected)


def visitor_reports(d):
    from import_checks import count, unique
    if d['fields'] != ['ip','targets','reports','destination_port','protocol']:
        return False
    return (len(unique(row[0] for row in d['rows'])) <= count(d['checked'])
            and all(len(r)==5 and count(r[1]) <= count(r[2]) and count(r[3]) <= 65535
                    and count(r[4]) <= 255 for r in d['rows']))


def footprint(d):
    from import_checks import count, digest
    return (d['csv'].endswith('/dbip-city-lite-' + d['month'] + '.csv.gz')
            and datetime.strptime(d['month'], '%Y-%m').date() <= date.fromisoformat(d['routes'])
            and digest(d['nro_sha256']) and re.fullmatch('[0-9a-f]{40}', d['sha1']) is not None
            and count(d['shards']) > 0)


def extensions(d, rows):
    from import_checks import count
    if len(rows) != count(d['extensions']) or not rows:
        return False
    for key, periods in rows.items():
        if key != key.strip().lower() or not re.fullmatch(r'(?:[.][^.,\s/]+)+',key):
            return False
        for n, mean, high in periods.values():
            if not count(n) or type(mean) not in (float,int) or not 0 <= mean <= count(high):
                return False
        channels = [periods.get(k,(0,0,0)) for k in ('all_retail','all_wholesale')]
        total = periods['all']
        if sum(c[0] for c in channels) != total[0] or max(c[2] for c in channels) != total[2]:
            return False
    return True


def museums(d, doc):
    from import_checks import count, digest, instant, unique
    records = doc['records']
    dates = [date.fromisoformat(r['observed']) for r in records]
    return (len(unique(r['id'] for r in records)) == count(d['institutions']) > 0
            and len({r['region'] for r in records}) == count(d['regions'])
            and digest(doc['source']['sha256']) and instant(doc['source']['retrieved']).date().isoformat() == d['retrieved']
            and min(dates).isoformat() == d['observed_from'] and max(dates).isoformat() == d['observed_through'])


def media(rows, collections):
    from import_checks import instant, unique
    unique(g['slug'] for g in collections)
    ids = unique(r['id'] for r in rows)
    return (bool(ids) and {r['id'] for g in collections for r in g['records']} == ids
            and all(r['type'] in ('image','audio','video') and r['title'].strip()
                    and instant(r['date']) <= instant(r['checkedAt']) for r in rows))


def marine(d):
    from import_checks import count, instant, unique
    rows = d['captures']
    unique(r['file'] for r in rows)
    times = [instant(r['capturedAt']) for r in rows]
    for t,r in zip(times, rows):
        # The file was written microseconds after the capture, not at exactly the same instant.
        name = re.fullmatch(r'\./data/captures/(\d{8}T\d{12}Z)\.json',r['file'])
        if not name or not count(r['count']) or not name[1].startswith(t.strftime('%Y%m%dT%H%M%S')):
            return False
    return bool(rows) and increasing(times[::-1])


def doctor_regions(d):
    from import_checks import REGIONS, unique
    return (unique(r['code'] for r in d['regions']) == REGIONS
            and all(r['care'].strip() and r['register'].strip() and
                    all('.' in urlsplit('https://' + r[k]).netloc for k in ('url','directory')) for r in d['regions']))


def advisories(d):
    from import_checks import unique
    reviewed = date.fromisoformat(d['reviewed'])
    rows = d['records']
    return (bool(unique(r['id'] for r in rows)) and
            all(date.fromisoformat(r['date']) <= reviewed and r['publisher'].strip() and r['title'].strip()
                and urlsplit(r['url']).scheme == 'https' and urlsplit(r['url']).hostname
                and unique(r['topics']) for r in rows))


def sites(d, summary):
    from import_checks import count, digest, unique
    if (not digest(d['sites_sha256']) or not digest(d['source_sha256'])
            or any(d[key] != summary[key] for key in ('source_sha256', 'sites_sha256', 'latest_fiscal_year', 'checked_at'))):
        return False
    regions, years = summary['by_region'], summary['by_fiscal_year']
    unique(r['region'] for r in regions)
    # A site can lack coordinates or a reporting year without being invalid.
    unique('year-' + r['year'] for r in years)
    return (sum(count(r['sites']) for r in regions) == count(d['count']) == sum(count(y['sites']) for y in years) > 0
            and sum(count(r['mapped']) for r in regions) == count(d['mapped'])
            and all(r['mapped'] <= r['sites'] for r in regions)
            and max(r['year'] for r in years) == d['latest_fiscal_year']
            and all(not r['year'] or (re.fullmatch('[0-9]{4}-[0-9]{4}', r['year'])
                    and int(r['year'][:4])+1 == int(r['year'][-4:])) for r in years))


def formats(d, summary):
    from import_checks import count, unique
    rows = summary['formats']
    # These are parser runs against synthetic rows, never visitor recordings.
    if (d['reviewed'] != summary['reviewed'] or unique(r['name'] for r in rows) != d['formats'].keys()
            or not {'LTE','NR','Phone state'} <= d['formats'].keys()):
        return False
    return all(r['version'] == d['formats'][r['name']] and count(r['recognized']) > 0
               and count(r['rejected']) > 0 and r['recognized']+r['rejected'] == count(r['rows']) for r in rows)


CHECKS = {
    'phishintel/data/advisories.json': ('advisory IDs, sources, topics and publication dates', advisories),
    'asn-canada/data/reports.json': ('unique report rows, report counts and column order', visitor_reports),
    'asn-canada/data/footprint.json': ('database month, download identity and source hashes', footprint),
    'marinenames/data/index.json': ('marine name capture order, file identities and counts', marine),
    'directory/doctorcompass/config.json': ('care and registration resources in all 13 jurisdictions', doctor_regions),
}


COMPANIONS = {
    'signalwalk/data/formats.json': ('signalwalk/data/verified-formats.json','format versions and synthetic parser tests only. Personal files stay on this device',formats),
    'contaminatedplaces/data/status.json': ('contaminatedplaces/data/reconciliation.json','source and site hashes, mapped totals and fiscal-year groups',sites),
    'cancon-atlas/data/status.json': ('cancon-atlas/data/recordings.json','CRTC edition and all ten fields per recording',songs),
    'freenet-echo/data/status.json': ('freenet-echo/data/captures.json','network years, text samples and first and last captures',captures),
    'grid-dark/status.json': ('grid-dark/events.json','historical events, region coverage and utility bulletin totals',outages),
    'hosted-where/data.json': ('hosted-where/network-history.json','service IDs and dated observations for linked domains',hosted),
    'tide-and-dark/status.json': ('tide-and-dark/tides.json','low tide time order, station totals and source hash',lambda d,doc: tide_summary(d, doc, False)),
    'tide-and-dark/daylight-status.json': ('tide-and-dark/daylight.json','prediction stations, event times, types and heights',lambda d,doc: tide_summary(d, doc, True)),
    'dawnchorus/data/index.json': ('dawnchorus/data/current.json','recording IDs, species, queries and recomputed record hash',birds),
    'radarscope/data/index.json': ('radarscope/data/current.json','traffic hours, outage totals and recomputed content hash',radar),
    'museumdrawer/data/index.json': ('museumdrawer/data/current.json','GBIF record IDs, dataset links and regional era subtotals',specimens),
    'buoybench/data/status.json': ('buoybench/data/ledger.json','buoy stations, observation IDs, forecast areas and capture times',forecasts),
    'flightweather/data/status.json': ('flightweather/data/picker.json','airport identities and cumulative observation and forecast counts',airports),
    'headlinevault/coverage/captures/freshness.json': ('headlinevault/coverage/captures/title-index.json','weekly title counts, dates and index references',headlines),
    'maplephish/data/index.json': ('maplephish/data/current.json','monthly source counts and unique record IDs',lambda d,doc: summary_records('maplephish',d,doc)),
    'scanreceipt/data/index.json': ('scanreceipt/data/current.json','saved capture IDs, timestamps and request totals',lambda d,doc: summary_records('scanreceipt',d,doc)),
    'asn-canada/data/status.json': ('asn-canada/data/networks.json','unique registry IDs, routed networks and address families',network_summary),
    'domainalmanac/domainsales/data/index.json': ('domainalmanac/domainsales/data/extensions.json','normalized extensions, retail and wholesale subtotals and highs',extensions),
    'museumatlas/data/status.json': ('museumatlas/data/survey.json','survey IDs, institution totals, regions and observation dates',museums),
    'missionmedia/collection-records.json': ('missionmedia/collections.json','media IDs, dates and collection membership',media),
}
