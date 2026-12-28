"""Check the relationships behind schedule, weather and historical summaries."""
from calendar import monthrange
from datetime import date, datetime, timedelta
import math
import re
from urllib.parse import parse_qs, urlsplit


def dates(d):
    from import_checks import instant
    times = [instant(v) for k,v in d.items() if k != 'oldest']
    return {'halifax','translink'} <= d.keys() and min(times) == instant(d['oldest'])


def transit(d):
    from import_checks import instant, count, unique
    doc = d['collection']
    if (not count(d['archive_count']) or instant(d['last_capture']) > instant(doc['checked_at'])
            or not unique(p['name'] for p in doc['providers'])):
        return False
    for p in doc['providers']:
        if p['status'] != 'collected':
            return False
        if 'sample' in p:
            fields = ('vehicle_reports','with_stop','monitored_stop','identifiable_fresh','encounters')
            counts = [count(p['sample'][k]) for k in fields]
            if sorted(counts, reverse=True) != counts:
                return False
    return True


def international(d):
    from import_checks import instant, count
    # The catalogue and operator directories refresh on a different schedule.
    live = {'nyc','london','stm','sto'}
    sources = d['sources']
    return (live | {'directory','operators','england'} <= sources.keys()
            and all(count(r['count']) and instant(r['checked']) for r in sources.values())
            and max(instant(sources[k]['checked']) for k in live) == instant(d['checked']))


def hourly_forecasts(d, city):
    """Reconcile the published comparison with its own hour and source receipt."""
    from import_checks import count, instant
    if d['city'] != city or set(d['sources']) != {city}:
        return False
    source = d['sources'][city]
    checked = instant(d['checkedAt'])
    if instant(source['checkedAt']) != checked:
        return False
    sample = d['sample']
    captured = instant(sample['checkedAt'])
    issued = instant(sample['issuedAt']).timestamp()
    # A quiet hour or a failed check may retain a previous sample. Its date
    # must stay earlier. Credential health is monitored independently.
    if source['status'] == 'ok':
        if instant(source['lastSuccessAt']) != checked or d['issue'] not in (None, 'quiet', 'unmatched'):
            return False
        if (captured == checked) != (d['issue'] is None):
            return False
    elif (source['status'] not in ('missing', 'rejected', 'upstream', 'quota', 'invalid')
          or d['issue'] is not None or not captured <= instant(source['lastSuccessAt']) < checked):
        return False
    if captured > checked or not -120 <= captured.timestamp() - issued <= 300:
        return False
    total, rows = count(sample['total']), sample['rows']
    if not 0 < total <= 1_000_000 or not isinstance(rows, list) or len(rows) != min(total, 100):
        return False
    return all(issued <= count(row['forecast']) <= issued + 3600
               and abs(count(row['scheduled']) - issued) <= 7200
               and all(isinstance(row[k], str) and row[k].strip() for k in ('route', 'stop', 'towards'))
               for row in rows)


def swedish_forecasts(d, city):
    """Daily capture of a single hour. Verify both feeds and each displayed trip."""
    from import_checks import count, instant
    sample, sources = d['sample'], d['sources']
    if d['issue'] is not None or set(sources) != {'static', 'realtime'}:
        return False
    captured = instant(sample['checkedAt'])
    issued = instant(sample['issuedAt']).timestamp()
    if (captured != instant(d['checkedAt']) or not -120 <= captured.timestamp() - issued <= 300
            or any(s['status'] != 'ok' or instant(s['checkedAt']) != captured
                   or instant(s['lastSuccessAt']) != captured for s in sources.values())):
        return False
    rows = sample['rows']
    if not isinstance(rows, list) or not rows:
        return False
    if city == 'stockholm':
        # Stockholm publishes the first 100 matches. Its reported total covers all matches.
        total = count(sample['total'])
        if d['city'] != city or total > 1_000_000 or len(rows) != min(total, 100):
            return False
    else:
        # Regional UL publishes all matches with signed deviations in seconds.
        if (sample['operator'] != 'ul' or len(rows) != count(sample['matched'])
                or len(rows) + count(sample['cancelled']) > count(sample['updates'])):
            return False
    return all(issued <= count(row['forecast']) <= issued + 3600
               and abs(count(row['scheduled']) - issued) <= 7200
               and all(isinstance(row[k], str) and row[k].strip() for k in ('route', 'stop', 'towards'))
               and (city == 'stockholm' or (type(row['delay']) is int
                    and row['forecast'] - row['scheduled'] == row['delay']))
               for row in rows)


def transit_feed(d):
    from import_checks import count, digest, instant
    a,b = date.fromisoformat(d['start']),date.fromisoformat(d['through'])
    # A schedule can end early during a changeover. Match the date of
    # collection in Halifax, independent of UTC midnight.
    from zoneinfo import ZoneInfo
    when = instant(d['retrieved']).astimezone(ZoneInfo('America/Halifax')).date()
    return (a <= when <= b and digest(d['sha256']) and d['edition'].strip()
            and d['source'] == 'https://gtfs.halifax.ca/static/google_transit.zip'
            and 0 < count(d['routes']) <= count(d['trips']) <= count(d['stop_times'])//2
            and 1 < count(d['stops']) <= d['stop_times'])


def promise(d):
    from import_checks import count, digest
    years = d['years']
    first = int(years[0][:4])
    return (years == [f'{y}-{y+1}' for y in range(first, first+len(years))]
            and d['sha256'].keys() == {'service','standards'}
            and all(map(digest,d['sha256'].values())) and len(set(d['sha256'].values()))==2
            and 0 < count(d['organizations']) <= count(d['services'])
            <= count(d['service_years']) <= d['services']*len(years) and count(d['standards']) > 0)


def rinks(d):
    from import_checks import count, digest
    periods=[]
    for u in d['weather']:
        parts=urlsplit(u)
        if parts.netloc!='api.weather.gc.ca':
            return False
        q=parse_qs(parts.query)
        start,finish=map(date.fromisoformat,q['datetime'][0].split('/'))
        if not q['CLIMATE_IDENTIFIER'][0].isdigit() or start > finish:
            return False
        if periods and periods[-1]+timedelta(days=1)!=start:
            return False
        periods.extend([start,finish])
    return (periods and periods[0]<=date.fromisoformat(d['first'])<=date.fromisoformat(d['last'])<=periods[-1]
            and 0<count(d['count'])<=count(d['reports']) and digest(d['sha256'])
            and bool(re.fullmatch(r'calendar-[a-f0-9]{16}\.json\.gz', d['file'])))


def road_reference(d):
    from import_checks import count, digest
    start, suffix = d['latest_winter'].split('–')
    end = int(start) + 1
    checked = date.fromisoformat(d['checked_at'])
    index = urlsplit(d['index'])
    if not re.fullmatch(r'\d{4}', start) or str(end)[-2:] != suffix or index.scheme != 'https':
        return False
    # Older captures refer to the Infrastructure PDF. The current reference
    # is a dated GNWT workbook with a separately published JSON extract.
    if 'workbook' not in d:
        pdf = urlsplit(d['pdf'])
        return (pdf.scheme == 'https' and pdf.netloc == index.netloc == 'www.inf.gov.nt.ca'
                and str(end) in pdf.path and date.fromisoformat(d['updated']) <= checked)
    workbook = urlsplit(d['workbook'])
    issued = date.fromisoformat(d['issued'])
    return ('pdf' not in d and workbook.scheme == 'https' and workbook.netloc == index.netloc == 'gnwt.ca'
            and workbook.path.endswith('.xlsx') and str(issued.year) in workbook.path
            and 0 < count(d['first']) <= count(d['last']) == int(start)
            and end <= issued.year and issued <= checked
            and d['archive'] == f'infrastructure-{issued}.json' and digest(d['sha256']))


def rolling(doc):
    from import_checks import digest, instant, count, unique
    rows = doc['captures']
    times = [instant(r['capturedAt']) for r in rows]
    if not rows or times != sorted(set(times),reverse=True) or times[0]>instant(doc['checkedAt']):
        return False
    for stamp,r in zip(times,rows):
        if instant(r['sourceUpdatedAt'])>stamp:
            return False
        if doc['schema']=='coolcode.orbitalcensus.v1':
            code = r['sourceSha256']
            kept, original = count(r['recordCount']),count(r['sourceRecordCount'])
            if (not digest(code) or not 0 < kept <= original or not count(r['bytes'])
                    or not (r['coverage']['owners'] or r['coverage']['objectTypes']) and original!=kept):
                return False
            suffix = code[:10]
        elif doc['schema']=='coolcode.chargegaps.index.v1':
            commit=r['sourceCommit']
            if (not re.fullmatch('[a-f0-9]{40}',commit) or not digest(r['sha256'])
                    or not count(r['count']) or not count(r['expandedBytes']) or not unique(r['coverage'])):
                return False
            suffix = commit[:8]
        else:
            return False
        if r['file'] != 'captures/'+stamp.strftime('%Y%m%dT%H%M%SZ')+'-'+suffix+'.json.gz':
            return False
    return True


def models(d):
    from import_checks import digest, count, instant, unique
    for field in ('MODELS','MAP_IMAGES'):
        section = d[field]
        if not section['runs']:
            return False
        for series in section['runs'].values():
            stamps = list(map(instant,series))
            if not stamps or stamps!=sorted(set(stamps)) or stamps[-1]>instant(section['checked']):
                return False
    images=d['MAP_IMAGES']
    runs={instant(t).replace(tzinfo=None) for seq in images['runs'].values() for t in seq}
    if not unique(r['file'] for r in images['frames']):
        return False
    for frame in images['frames']:
        start=datetime.fromisoformat(frame['run'])
        h=count(frame['hours'])
        if (start not in runs or start+timedelta(hours=h)!=datetime.fromisoformat(frame['valid'])
                or not digest(frame['sha256']) or
                frame['file']!=f"map-{start:%Y%m%d%H}-{frame['product']}-{h:02}.png"):
            return False
    return True


def climate(d):
    from import_checks import count
    y,m = map(int,d['month'].split('-'))
    last=monthrange(y,m)[1]
    if not 0<len(d['examples'])<=count(d['stations']):
        return False
    for station,doc in d['examples'].items():
        if not re.fullmatch('[A-Z0-9]{11}',station) or not doc['days']:
            return False
        for day,(high,low,rain) in doc['days'].items():
            if str(int(day))!=day or not 1<=int(day)<=last:
                return False
            if any(v is not None and (type(v) not in (float,int) or not math.isfinite(v)) for v in (high,low,rain)):
                return False
            if (high is not None and low is not None and high<low) or rain is not None and rain<0:
                return False
    return True


def month_key(value):
    if not re.fullmatch(r'\d{4}-\d{2}',value):
        raise ValueError
    month=date.fromisoformat(value+'-01')
    return month.year*12+month.month


def layers(d):
    times=list(map(month_key,d['months']))
    return bool(times and times==list(range(times[0],times[-1]-1,-1)))


def uk_hours(d):
    from import_checks import count, instant, unique
    days=list(map(date.fromisoformat,d['dates']))
    fields=unique(d['fields'])
    end=datetime.fromisoformat(d['last'])
    checked=instant(d['checked']).replace(tzinfo=None)
    # Count is successful reporting locations. The collector has a 245-location budget.
    return (days and days==sorted(set(days)) and days[-1]==end.date() and checked-timedelta(hours=12)<=end<=checked+timedelta(hours=1)
            and re.fullmatch(r'\d{4}-\d{2}-\d{2}T\d{2}',d['last']) and 0<count(d['count'])<=245 and {'temperature','humidity','mslp','wind_speed'}<=fields)


def seats(d):
    from import_checks import count, unique
    if not 0<len(d['records'])==count(d['notices']):
        return False
    models=set()
    for row in d['records']:
        a,b=row['start'],row['end']
        if len(a)!=len(b) or len(a) not in (7,10) or not unique(row['models']):
            return False
        key=month_key if len(a)==7 else date.fromisoformat
        if key(a)>key(b) or not row['subject'] or not row['seat']:
            return False
        date.fromisoformat(row['published'])
        models.update(row['models'])
    return len(models)==count(d['models'])


def recalls(d):
    from import_checks import instant, count
    return (date.fromisoformat(d['transportUpdated'])<=date.fromisoformat(d['built'])<=instant(d['retrievedAt']).date()
            and 0<count(d['matched'])<=count(d['records']))


def us_notices(d):
    from import_checks import instant, count
    if d['exports'].keys() != {'Recall', 'Warning'} or d['sources'].keys() != d['exports'].keys():
        return False
    dates, rows = [], 0
    for kind, stamp in d['exports'].items():
        exported = date.fromisoformat(stamp)
        source = d['sources'][kind]
        extra = count(source['added'])
        latest = source['latestAdded']
        if not count(source['exported']) or (extra == 0) != (latest is None):
            return False
        if extra and date.fromisoformat(latest) <= exported:
            return False
        dates.append(date.fromisoformat(latest) if extra else exported)
        rows += source['exported'] + extra
    return (rows == count(d['notices']) and max(dates) == date.fromisoformat(d['latest'])
            <= instant(d['checked']).date())


def water(d):
    from import_checks import unique
    edition = date.fromisoformat(d['edition'])
    if not unique(r['id'] for r in d['records']):
        return False
    for r in d['records']:
        if not r['community_id'] or not r['system'] or not r['id'].startswith('isc-'):
            return False
        if r['status']!=('Lifted' if r['lifted'] else 'Active'):
            return False
        if not (date.fromisoformat(r['issued']) <= date.fromisoformat(r['long_term'])
                <= date.fromisoformat(r['lifted'] or d['edition']) <= edition):
            return False
    return True


def regions(d):
    from import_checks import unique, count
    if len(unique(r['region'] for r in d['regions']))!=17:
        return False
    tags=set()
    for r in d['regions']:
        tags.add(parse_qs(urlsplit(r['url']).query)['tag'][0])
        if date.fromisoformat(r['edition'])>date.fromisoformat(d['checked']):
            return False
        for place,(active,lifted) in r['places'].items():
            if not place.strip() or count(active)+count(lifted)<1:
                return False
    return tags==set(map(str,range(1,18)))


def compliance(d):
    from import_checks import count
    if not 0<len(d['rows'])==count(d['count']):
        return False
    for row in d['rows']:
        # One source entry says 2/29/2019. An unparseable date must stay
        # blank in the normalized field, never roll into March.
        raw=row['decision']
        try:
            day = date.fromisoformat(raw).isoformat()
        except ValueError:
            day = None
        if row['day']!=day or not (row['legal'] or row['operating']):
            return False
    return True


def budgets(d):
    from import_checks import unique, instant, count
    return (unique(r['table'] for r in d['sources']) ==
            {'11100222','11100233','11100223','11100224','11100225','11100192'}
            and count(d['profile_count'])>0 and all(1900<int(r['latest_reference_year'])<=instant(d['checked_at']).year
                                                    for r in d['sources']))


CHECKS = {
    'transitreceipt/data/world/sweden.json': ('Uppsala source times, matches, cancellations and forecast deviations',
                                             lambda d: swedish_forecasts(d, 'uppsala')),
    'transitreceipt/data/world/stockholm.json': ('Stockholm source times, matched total and forecast sample',
                                                lambda d: swedish_forecasts(d, 'stockholm')),
    'transitreceipt/data/world/portland.json': ('Portland arrival counts, source time and forecast hour',
                                               lambda d: hourly_forecasts(d, 'portland')),
    'transitreceipt/data/world/helsinki.json': ('Helsinki departure counts, source time and forecast hour',
                                               lambda d: hourly_forecasts(d, 'helsinki')),
    'transitreceipt/data/status.json': ('vehicle samples, provider results and archive check time', transit),
    'transitreceipt/data/world/status.json': ('international transit sources and most recent city checks', international),
    'transitreceipt/data/schedule-status.json': ('oldest local schedule check across both agencies', dates),
    'meetbytime/status.json': ('Halifax service dates, trips and minimum stop calls', transit_feed),
    'servicepromise/status.json': ('service and standard file identities, fiscal years and coverage limits', promise),
    'rinkweather/data/status.json': ('rink date range and weather station handoff', rinks),
    'winterroadcalendar/data/reference-status.json': ('winter season, GNWT source edition and date of issue', road_reference),
    'orbitalcensus/data/index.json': ('orbital catalogue snapshots, file IDs and selected records',
        lambda d: d['schema']=='coolcode.orbitalcensus.v1' and rolling(d)),
    'chargegaps/data/index.json': ('charging station snapshots, source commits and file dates',
        lambda d: d['schema']=='coolcode.chargegaps.index.v1' and rolling(d)),
    'weatherarchive/uk/data/models.json': ('forecast runs, frame filenames, lead hours and valid times', models),
    'weatherarchive/uk/data/status.json': ('UK weather fields, reporting locations and last observation', uk_hours),
    'weatherarchive/climate/month.json': ('station IDs, calendar days and high and low temperatures', climate),
    'weatherarchive/climate/layers.json': ('continuous monthly climate layers', layers),
    'recallradar/car-seats/notices.json': ('seat notices, manufacturing periods and distinct model numbers', seats),
    'recallradar/data-status.json': ('vehicle recall matches, export totals and source edition', recalls),
    'recallradar/us/data/status.json': ('US recall and warning exports, added headlines and latest notice date', us_notices),
    'waternotice/data/isc.json': ('water system advisory IDs, long-term dates and lifting status', water),
    'waternotice/data/quebec.json': ('Québec water reporting regions, editions and local counts', regions),
    'lmiatrail/data/compliance.json': ('employer decision dates and retained compliance rows', compliance),
    'budgetmirror/data/status.json': ('budget and income table identities and reference years', budgets),
}
