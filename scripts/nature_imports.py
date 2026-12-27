"""Verify public scientific and environmental snapshots without fetching more files."""
from collections import Counter
from datetime import date, datetime, timedelta
import math
import re
from urllib.parse import parse_qs, unquote, urlsplit


def bounded(value, low, high):
    return type(value) in (int, float) and math.isfinite(value) and low <= value <= high


def polar_lows(d):
    """An empty alert list requires a real check. Missed hours are never filled."""
    from import_checks import instant, count
    if set(d) != {'samples','status','checked','last_attempt','count'}:
        return False
    if not isinstance(d['samples'], list) or d['status'] not in ('ok','rejected','missing','quota','invalid','upstream'):
        return False
    attempt = instant(d['last_attempt'])
    if not d['samples']:
        return d['checked'] is None and d['count'] is None and d['status'] != 'ok'
    checked = instant(d['checked'])
    if checked > attempt or (checked == attempt) != (d['status'] == 'ok'):
        return False
    previous = checked - timedelta(days=30)
    for row in d['samples']:
        at = instant(row['at'])
        if (set(row) != {'at','sent'} or not previous < at <= checked
                or not isinstance(row['sent'], list) or len(row['sent']) > 1000
                or any(instant(t) > at + timedelta(minutes=5) for t in row['sent'])):
            return False
        previous = at
    return checked == previous and len(d['samples'][-1]['sent']) == count(d['count'])


def ice_charts(d):
    from import_checks import count, unique
    charts = d['charts']
    days = [date.fromisoformat(c['date']) for c in charts]
    if (not days or days != sorted(set(days)) or len(days) != count(d['count'])
            or days[0].isoformat() != d['first'] or days[-1].isoformat() != d['latest']
            or days[-1] > date.fromisoformat(d['retrieved'])):
        return False
    unique(c['id'] for c in charts)
    # A second asset with role "product" may be a GIS archive. A PDF and
    # its quicklook must identify the same issue and concentration chart.
    for day, chart in zip(days, charts):
        key = day.strftime('%Y%m%d')
        stem = (f'https://www.polarview.aq/images/ilp/products/22_CIS/'
                f'2213_CanadaEastCoast_Conc/{key}/WIS57CT_{key}')
        if chart['image'] != stem + '.ql.jpg' or chart['pdf'] != stem + '.pdf':
            return False
    return True


def ontario_wells(d):
    from import_checks import count, unique
    names = unique(r['township'] for r in d['coverage'])
    rejected = Counter(r['township'] for r in d['rejected'])
    rejected_ids = unique(r['rejected'] for r in d['rejected'])
    if not names or not rejected.keys() <= names:
        return False
    # A bounded sample deliberately does not use every valid candidate.
    selected = 0
    ids = []
    for row in d['coverage']:
        name = row['township']
        query = parse_qs(urlsplit(row['query_url']).query)
        expected = "GEOGRAPHIC_TOWNSHIP_NAME='" + name.replace("'", "''") + "' AND GEO IS NOT NULL AND DEPTH_M > 0"
        candidates = count(row['candidates'])
        available = candidates - rejected[name]
        if (query['where'] != [expected] or query['orderByFields'] != ['WELL_ID']
                or candidates > int(query['resultRecordCount'][0])
                or available < 2 or not 0 < count(row['selected']) <= available):
            return False
        selected += row['selected']
        keys = row['selected_ids']
        if (not isinstance(keys, list) or len(keys) != row['selected'] or
                any(not re.fullmatch('[0-9]{5,9}', key) for key in keys) or keys != sorted(keys)):
            return False
        ids.extend(keys)
    return selected == count(d['count']) == len(unique(ids) - rejected_ids)


def lake_profiles(d):
    from import_checks import count, unique
    if not unique(s['code'] for s in d['stations']):
        return False
    days = []
    for s in d['stations']:
        if (not s['code'].endswith('_SD') or not bounded(s['lat'], -90, 90)
                or not bounded(s['lon'], -180, 180)):
            return False
        previous = None
        visits = set()
        for stamp, depth, oxygen, temperature, _ in s['values']:
            day = date.fromisoformat(stamp)
            if (not bounded(depth, 0, math.inf) or previous and (day, depth) < previous
                    or oxygen is None and temperature is None
                    or oxygen is not None and not bounded(oxygen, 0, math.inf)
                    or temperature is not None and not bounded(temperature, -math.inf, math.inf)):
                return False
            previous = day, depth
            visits.add(day)
            days.append(day)
        if len(visits) < 2:
            return False
    return (len(days) == count(d['count']) and min(days).isoformat() == d['start']
            and max(days).isoformat() == d['end'])


def ocean(d):
    from import_checks import count, instant, unique
    if not unique(s['id'] for s in d['series']):
        return False
    labels = ['Corrected dissolved oxygen (mL/L)', 'Water temperature (K)']
    for s in d['series']:
        first, last = date.fromisoformat(s['start']), date.fromisoformat(s['end'])
        source = 'https://dap.oceannetworks.ca/erddap/tabledap/' + s['id']
        fields = len(s['columns'])
        temperature = ',temperature' if fields == 2 else ''
        end = last + timedelta(days=1)
        query = f'time,oxygen_corrected{temperature}&time>={first}T00:00:00Z&time<{end}T00:00:00Z'
        if (s['source'] != source + '.html' or fields not in (1, 2) or s['columns'] != labels[:fields]
                or unquote(s['raw']).replace(',Temperature&', ',temperature&') != source + '.csv?' + query):
            return False
        # Zero minutes means every row. Otherwise the importer keeps the
        # first sample in an occupied interval and makes no rows for gaps.
        minutes = count(s['minutes'])
        total = count(s['sourceRows'])
        if len(s['rows']) > total or not minutes and len(s['rows']) != total:
            return False
        previous, measured = None, False
        for stamp, values in s['rows']:
            when = instant(stamp)
            key = int(when.timestamp()) // (minutes * 60) if minutes else when
            if (not first <= when.date() <= last or previous is not None and key <= previous
                    or len(values) != fields or values[0] is not None and not bounded(values[0], 0, 30)
                    or fields == 2 and values[1] is not None and not bounded(values[1], 265, 320)):
                return False
            previous = key
            measured |= values[0] is not None
        if not measured:
            return False
    return True


def rivers(d):
    from import_checks import digest, instant, unique
    captures = d['captures']
    if not unique(c['file'] for c in captures):
        return False
    previous = None
    for c in captures:
        stamp = instant(c['capturedAt'])
        ids = unique(c['stationIds'])
        fingerprint = c['sha256']
        if (previous and stamp >= previous or not digest(fingerprint)
                or c['file'] != f'captures/{stamp:%Y%m%dT%H%M%SZ}-{fingerprint[:8]}.json'
                or not ids or any(not re.fullmatch('[0-9]{2}[A-Z]{2}[A-Z0-9]{3}', key) for key in ids)):
            return False
        previous = stamp
    return True


def quake(d):
    from import_checks import count, instant, unique
    # Match the Canadian bulletin to the US origin and the same event's
    # "Did You Feel It?" product. The latter can be revised much later.
    ca, us = instant(d['canada']['time']), instant(d['us']['time'])
    event = d['usSource'].rstrip('/').split('/')[-1]
    product = urlsplit(d['areaSource']).path.split('/')
    if (abs(ca - us) > timedelta(seconds=20)
            or not d['canadaSource'].endswith(f'/{ca:%Y/%Y%m%d.%H%M}/index-en.php')
            or product[1:4] != ['product', 'dyfi', event] or product[-1] != 'cdi_zip.txt'
            or int(product[-2]) // 1000 != int(instant(d['dyfiDate']).timestamp())):
        return False
    areas = unique(a['area'] for a in d['areas'])
    total = 0
    for area in d['areas']:
        if not bounded(area['intensity'], 0, 12) or not count(area['reports']):
            return False
        total += area['reports']
    # Some responses have no area in the published geographic breakdown.
    return len(areas) == count(d['count']) and 0 < total <= count(d['reports'])


def plume(d):
    from import_checks import count, digest, unique
    gauge = parse_qs(urlsplit(d['gauge']).query)
    first, last = map(date.fromisoformat, gauge['datetime'][0].split('/'))
    flow = d['flow']
    unique(date.fromisoformat(day) for day in flow)
    if (gauge['STATION_NUMBER'] != ['08MF005'] or len(flow) != (last - first).days + 1
            or any(not first <= date.fromisoformat(day) <= last for day in flow)):
        return False
    days = unique(row['date'] for row in d['scenes'])
    for row in d['scenes']:
        day = row['date']
        source = parse_qs(urlsplit(row['source']).query)
        if (not bounded(flow[day], 0, math.inf) or row['image'] != day + '.jpg'
                or source['TIME'] != [day] or source['BBOX'] != [d['bbox']]
                or source['LAYERS'] != ['MODIS_Terra_CorrectedReflectance_TrueColor']
                or not digest(row['sha256'])):
            return False
    return len(days) == count(d['count']) > 0


def sites(d):
    from import_checks import REGIONS, count, digest, unique
    if (unique(d['groups']) != REGIONS or set(d['regions']) != REGIONS
            or not digest(d['source_sha256'])):
        return False
    for field in ('firstFiscal', 'lastFiscal'):
        start, end = map(int, d[field].split('-'))
        if end != start + 1:
            return False
    # Rows with no recognized province have already been excluded.
    records = mapped = 0
    for row in d['regions'].values():
        if count(row['mapped']) > count(row['count']) or not row['count']:
            return False
        records += row['count']
        mapped += row['mapped']
    return (d['firstFiscal'] <= d['lastFiscal'] and records == count(d['count'])
            and mapped == count(d['mapped']))


def warnings(d):
    from import_checks import count, digest, unique
    years = d['years']
    unique(y['source'] for y in years.values())
    unique(y['digest'] for y in years.values())
    issued = {}
    for year, group in years.items():
        if not digest(group['digest']) or not unique(row[0] for row in group['rows']):
            return False
        for uid, colour, hazards, regions in group['rows']:
            match = re.search(r'_(20[0-9]{6}_[0-9]{4})', uid)
            if not uid.startswith('NSWWS_') or not match:
                return False
            stamp = datetime.strptime(match[1], '%Y%m%d_%H%M')
            # Some New Year updates are filed with the preceding year.
            # A reissue can have the same UUID but a different full ID.
            if (stamp.year != int(year) and not (stamp.year == int(year) + 1 and stamp.month == 1)
                    or colour not in ('Yellow', 'Amber', 'Red')
                    or any(not isinstance(items, list) or not items or not all(x.strip() for x in items)
                           for items in (hazards, regions))):
                return False
            item = (colour, hazards, regions)
            if issued.setdefault(uid, item) != item:
                return False
    return len(issued) == count(d['count']) > 0


def chirp(d):
    from import_checks import count, digest, unique
    rate, seconds = count(d['rate']), count(d['inputSeconds'])
    traces = d['traces']
    if (rate != 4096 or seconds != 32 or d['referenceGPS'] != 1126259462.4
            or count(d['count']) != len(traces)
            or unique(row['site'] for row in traces) != {'H1', 'L1'}):
        return False
    unique(row['sha256'] for row in traces)
    # The importer stores a one-second excerpt from each 32-second record.
    # The start is rounded to the nearest sample before cropping.
    reference = d['referenceGPS'] - 1126259447
    expected = round((reference - 0.75) * rate) / rate - reference
    for row in traces:
        site = row['site']
        filename = f'{site[0]}-{site}_GWOSC_4KHZ_R1-1126259447-{seconds}.txt.gz'
        if (not row['source'].endswith('/GW150914/v3/' + filename) or not digest(row['sha256'])
                or not 0.75 <= reference <= seconds - 0.25 or row['startOffset'] != expected
                or len(row['trace']) != rate or not any(row['trace'])
                or not all(bounded(v, -math.inf, math.inf) for v in row['trace'])):
            return False
    return True


CHECKS = {
    'iceweeks/data/index.json': ('ice chart issue dates, previews and matching PDF files', ice_charts),
    'welllayers/data/ontario-status.json': ('Ontario township queries, selected wells and rejected records', ontario_wells),
    'lakeprofiles/data/profiles.json': ('deep-water station visits, depths and observation dates', lake_profiles),
    'oceanobservatory/data/series.json': ('ocean sensor source queries, units and sample intervals', ocean),
    'riverpulse/data/index.json': ('river station IDs, capture dates and file fingerprints', rivers),
    'quakeecho/data/edition.json': ('earthquake bulletin match and felt report areas', quake),
    'plumediary/data/edition.json': ('satellite scene dates, geographic bounds and daily gauge readings', plume),
    'toxic-ground/data/status.json': ('regional inventory totals, mapped sites and fiscal years', sites),
    'warningreplay/data/uk-archive.json': ('UK warning issue IDs, annual files and classifications', warnings),
    'warningreplay/data/polar.json': ('BarentsWatch check times and reported polar low counts', polar_lows),
    'sciencearcade/chirproom/data/edition.json': ('detector files, sample timing and trace lengths', chirp),
}
