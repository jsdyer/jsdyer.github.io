"""Reconcile registry and public report data in the monitor's existing responses."""
from calendar import monthrange
from datetime import date, timedelta
import hashlib
import json
import math
import re


def decisions(d):
    from import_checks import count, instant, unique
    rows = d['records']
    ids = unique(r['id'] for r in rows)
    # A single report URL may be shared by several decisions. The source's
    # node ID identifies a listing. The listing and decision dates can differ.
    if (not ids or any(not re.fullmatch(r'oic-[0-9]+', key) for key in ids)
            or instant(d['captured_at']) > instant(d['checked_at'])):
        return False
    for r in rows:
        day = date.fromisoformat(r['listing_date'])
        if (r['date'] != day.isoformat() or r['year'] != str(day.year)
                or r['date_basis'] != 'listing date'):
            return False
    payload = json.dumps(rows, sort_keys=True, ensure_ascii=False, separators=(',', ':'), allow_nan=False)
    expected = count(d['source_reported_count'])
    # An accurately flagged gap gets its own Admin message. A false "complete"
    # claim or a content change after hashing is a separate integrity error.
    return (expected > 0 and d['coverage_complete'] is (len(ids) == expected)
            and hashlib.sha256(payload.encode()).hexdigest() == d['records_sha256'])


def permits(d):
    from import_checks import count, instant, unique
    baseline, checked = instant(d['baseline_at']), instant(d['checked_at'])
    rows = d['records']
    unique(row['id'] for row in rows)
    listed = 0
    for row in rows:
        periods = row['periods']
        if not periods:
            return False
        previous_absence = None
        for i, period in enumerate(periods):
            first, last = instant(period['first_seen']), instant(period['last_seen'])
            if not baseline <= first <= last <= checked or (i and first <= previous_absence):
                return False
            if 'first_absent' in period:
                previous_absence = instant(period['first_absent'])
                if not last < previous_absence <= checked:
                    return False
            elif i != len(periods) - 1 or last != checked:
                return False
            else:
                listed += 1
    # Only still-listed folders must reconcile to this capture. Multiple
    # source rows can belong to one folder and old folders remain searchable.
    return 0 < listed == count(d['listed_folders']) <= count(d['source_rows'])


def city_files(title):
    # One City accordion panel can identify more than one planning file.
    codes = re.findall(r'\b(DVP|DP|RZ|OCP|SD)\s*([0-9]{1,3})\s*[-–—]\s*([0-9]{2})\b', title, re.I)
    return {(kind.upper(), int(number), year) for kind, number, year in codes}


def applications(d):
    from import_checks import instant, unique
    start, checked = date.fromisoformat(d['tracking_started']), instant(d['retrieved_at']).date()
    unique(row['id'] for row in d['records'])
    active = set()
    for row in d['records']:
        first = date.fromisoformat(row['first_seen'])
        if (not start <= first <= checked or type(row['baseline']) is not bool
                or (row['baseline'] and first != start)
                or not row['id'].startswith(row['jurisdiction'].lower() + ':')):
            return False
        # Replay the field transitions. Several edits can share one calendar
        # date. A disappearance is a listing change, not a project outcome.
        last = '' if row['baseline'] else row['first_seen']
        previous = first
        values = {'listed': True}
        missing = ''
        files = set()
        for event in row['history']:
            current = date.fromisoformat(event['date'])
            if not previous <= current <= checked or not event['changes']:
                return False
            previous, last = current, event['date']
            for key, change in event['changes'].items():
                before, after = change['before'], change['after']
                if before == after or (key in values and before != values[key]):
                    return False
                if key == 'listed':
                    if type(before) is not bool or type(after) is not bool:
                        return False
                    missing = '' if after else last
                elif key == 'title' and row['jurisdiction'] == 'City':
                    # A reused portal panel must not silently graft another
                    # application's history onto the current file. Preserve
                    # evidence across an intermediate title with no numbers.
                    old = city_files(before or '') or files
                    new = city_files(after or '')
                    if old and new and old.isdisjoint(new):
                        return False
                    files = new or old
                values[key] = after
        if (row['last_changed'] != last or row['missing_since'] != missing
                or any(row[k] != v for k, v in values.items() if k != 'listed')):
            return False
        if values['listed']:
            active.add(row['jurisdiction'])
    return {'City', 'Township'} <= active


def census_receipt(d):
    from import_checks import count, digest
    v = d['verification']
    # A fresh bulk publication precedes the independent SDMX comparison.
    # The intermediate receipt deliberately has no joint observation count.
    if v['method'] in ('statcan-bulk-download', 'local-bulk-import'):
        method = 'download' if v['method'] == 'statcan-bulk-download' else 'local-import'
        return d['bulk_method'] == method and set(v) == {'method'} and count(d['count']) > 0
    # The two published formats differ in blank symbols for some immigrant
    # counts. They must nevertheless cover the same geography/indicator grid.
    return (v['method'] == 'statcan-sdmx' and digest(v['bulk_snapshot_sha256'])
            and 0 < count(v['geographies']) == count(d['count']) and count(v['indicators']) > 0
            and count(v['observations']) == v['geographies'] * v['indicators']
            and count(v['blank_immigrant_flag_differences']) <= v['geographies'])


def age_estimates(d):
    from import_checks import count
    start, end = int(d['start']), int(d['end'])
    if not 0 < start <= end <= date.fromisoformat(d['checked']).year:
        return False
    years = {str(y) for y in range(start, end + 1)}
    for code, place in d['places'].items():
        if not re.fullmatch('[0-9]{4}S050[34][0-9]{3}', code) or place['years'].keys() != years:
            return False
        for r in place['years'].values():
            if count(r['children']) + count(r['seniors']) > count(r['total']):
                return False
    return 0 < len(d['places']) == count(d['count'])


def complaints(d):
    from import_checks import count, unique
    editions = d['editions']
    prior = None
    total = 0
    for e in editions:
        year = count(e['year'])
        if (e['start'] != date(year - 1, 8, 1).isoformat() or e['end'] != date(year, 7, 31).isoformat()
                or (prior is not None and prior + 1 != year)):
            return False
        prior = year
        rows = e['brands']
        if len(unique(r['brand'].strip().casefold() for r in rows)) != 10:
            return False
        # Leading brands omit smaller providers. Their reported shares need
        # not sum to 100%, but each share rounded to 0.1% must be consistent
        # with the same integer total of accepted complaints for this year.
        accepted = [count(r['accepted']) for r in rows]
        lower, upper = sum(accepted), math.inf
        for r in rows:
            if not all(type(r[k]) in (int, float) and 0 <= r[k] <= 100
                       for k in ('share', 'resolution', 'escalation')):
                return False
            count(r['closed'])  # Can exceed acceptances due to older complaints.
            share = r['share']
            lower = max(lower, math.ceil(100 * r['accepted'] / (share + 0.05) - 1e-8))
            if share > 0.05:
                upper = min(upper, math.floor(100 * r['accepted'] / (share - 0.05) + 1e-8))
        if lower > upper or accepted != sorted(accepted, reverse=True):
            return False
        total += len(rows)
    return (total == count(d['count']) > 0 and d['first'] == editions[0]['start']
            and d['latest'] == editions[-1]['end'] <= d['retrieved'])


def last_mile(d):
    from import_checks import count, digest, unique
    # The collector chooses the three newest complete pairs. A missing month
    # can create a gap, but a later or earlier file cannot stand in for a pair.
    rows = d['months']
    if (len(rows) != 3 or [r['month'] for r in rows] != sorted(unique(r['month'] for r in rows), reverse=True)
            or rows[0]['month'] != d['end'] or rows[-1]['month'] != d['start']
            or d['percentiles'] != [1, 5, 10, 25, 50, 75, 90, 95, 99] or count(d['min_count']) < 100):
        return False
    total = 0
    for month in rows:
        start = date.fromisoformat(month['month'] + '-01')
        end = (start + timedelta(days=31)).replace(day=1)
        if month['sources'].keys() != {'download', 'upload'} or month['counts'].keys() != month['sources'].keys():
            return False
        for direction, source in month['sources'].items():
            expected = f'/{start:%Y%m%d}T000000Z/{end:%Y%m%d}T000000Z/{direction}s_by_country_city_asn/data.parquet'
            if not source['url'].endswith(expected) or not digest(source['sha256']):
                return False
            total += count(month['counts'][direction])
    return 0 < count(d['cohorts']) == total


def ip_ranges(d):
    from import_checks import count, instant, unique
    snapshots = d['snapshots']
    days = [s['id'] for s in snapshots]
    if not days or days != sorted(unique(days), reverse=True) or days[0] != d['latest']:
        return False
    for snapshot in snapshots:
        captured = instant(snapshot['retrieved'])
        if captured.date().isoformat() != snapshot['id'] or not snapshot['providers']:
            return False
        for provider in snapshot['providers'].values():
            size = count(provider['v4']) + count(provider['v6'])
            if provider['status'].startswith('unavailable:'):
                if size or provider.get('retrieved'):
                    return False
                continue
            stamp = instant(provider['retrieved'])
            # Retained providers keep the original retrieval date. The public
            # snapshot total includes both IPv4 and IPv6, even when IPv6 is zero.
            if stamp > captured or (provider['status'] == 'ok' and stamp != captured):
                return False
            if not size or (provider['status'] != 'ok' and not provider['status'].startswith('stale:')):
                return False
    return sum(v['v4'] + v['v6'] for v in snapshots[0]['providers'].values()) == count(d['prefixes']) > 0


def ix_editions(d):
    from import_checks import unique
    days = d['dates']
    return (bool(days) and days == sorted(unique(days))
            and days[0] == d['start'] and days[-1] == d['end']
            and all(date.fromisoformat(day) <= date.fromisoformat(d['retrieved']) for day in days))


def torix(d):
    from import_checks import count
    # This table records new traffic peaks, not regularly sampled traffic.
    # Days can be years apart, but a later record must exceed the prior peak.
    previous, peak = date.min, 0
    for day, value in d['records']:
        measured = date.fromisoformat(day)
        if measured <= previous or count(value) <= peak:
            return False
        previous, peak = measured, value
    return peak > 0 and previous <= date.fromisoformat(d['checked'])


def privacy_findings(d):
    from import_checks import count, unique
    rows = d['records']
    # Report numbers can be absent or repeated. The published document URL
    # identifies the record. Filter and bound the archive by publication date.
    if not 0 < len(unique(r['url'] for r in rows)) == count(d['count']):
        return False
    dates = [date.fromisoformat(r['published']) for r in rows]
    return (dates == sorted(dates, reverse=True) and dates[0].isoformat() == d['latest']
            and dates[-1].isoformat() == d['earliest'] and dates[0] <= date.fromisoformat(d['retrieved'])
            and all(r['title'].strip() and r['url'].startswith('https://www.priv.gc.ca/') for r in rows))


def fraud_sources(d):
    from import_checks import count, digest, unique
    sources = d['sources']
    unique(s['id'] for s in sources)
    by_id = {s['id']: s for s in sources}
    # Distinct StatCan tables have similar shapes. Check that each download,
    # catalogue link and measure still point to the same specific table.
    tables = {
        'police-annual': '35100002', 'police-quarterly': '35100153', 'police-offences': '35100001',
        'business-incidents': '22100076', 'business-reporting': '22100078',
        'business-prevention-cost': '22100131', 'business-recovery-cost': '22100132',
        'business-measures': '22100001', 'business-impacts': '22100133',
    }
    for key, table in tables.items():
        r = by_id[key]
        if (r['table'] != table or not r['downloadUrl'].endswith('/' + table + '-eng.zip')
                or not r['url'].endswith('pid=' + table + '01')):
            return False
    for r in sources:
        if (not digest(r['sha256']) or not count(r['recordCount'])
                or date.fromisoformat(r['coverageStart']) > date.fromisoformat(r['coverageEnd'])):
            return False
    # A lagging extract can still be valid. Summary figures and case records
    # cover different populations and reporting periods, so do not add them.
    r = by_id['cafc']
    return (count(r['canadaRecordCount']) <= r['recordCount']
            and date.fromisoformat(r['coverageStart']) <= date.fromisoformat(r['recordDateStart'])
            <= date.fromisoformat(r['recordDateEnd']) <= date.fromisoformat(r['coverageEnd']))


def cloud_periods(d):
    from import_checks import count

    def start(period):
        first, last, quarter = map(int, re.fullmatch(r'([0-9]{4})-([0-9]{4})-Q([1-4])', period).groups())
        if first + 1 != last:
            raise ValueError('invalid fiscal year')
        # Federal fiscal quarters begin in April. Q4 crosses into the
        # following calendar year and can still be in progress at retrieval.
        return date(last, 1, 1) if quarter == 4 else date(first, quarter * 3 + 1, 1)

    first, last = start(d['firstPeriod']), start(d['latestPeriod'])
    end = date(last.year, last.month + 2, monthrange(last.year, last.month + 2)[1])
    return (first <= last and first.isoformat() == d['periodStart'] and end.isoformat() == d['periodEnd']
            and 0 < count(d['count']) <= count(d['scanned']) and bool(re.fullmatch('[a-f0-9]{32}', d['sourceMD5'])))


CHECKS = {
    'atipdecisions/data/current.json': ('decision identifiers, listing dates and record checksum', decisions),
    'langleychanges/data/permits.json': ('permit listing periods and active folder count', permits),
    'langleychanges/data/applications.json': ('development application history and current listings', applications),
    'census-lens/data/status.json': ('census geography and indicator verification grid', census_receipt),
    'census-lens/data/age-estimates.json': ('census age totals and years by geography', age_estimates),
    'ccts-ledger/data/index.json': ('complaint shares by provider and reporting year', complaints),
    'lastmilepercentile/data/status.json': ('download and upload cohorts against monthly files', last_mile),
    'rangeledger/data/index.json': ('provider capture times and current IP prefix totals', ip_ranges),
    'ix-ledger/data/status.json': ('exchange archive dates and coverage', ix_editions),
    'ix-ledger/data/torix.json': ('dates and progression of TorIX traffic records', torix),
    'pipeda-findings/data/index.json': ('privacy finding links and publication dates', privacy_findings),
    'fraudpulse/data/manifest.json': ('fraud source table identities and extract coverage', fraud_sources),
    'cloud-ledger/data/status.json': ('contract reporting quarters against fiscal dates', cloud_periods),
}


def network_days(doc):
    from import_checks import count, unique
    rows = doc['rows']
    days = [r['date'] for r in rows]
    if (doc['schema'] != 1 or not rows or len(rows) != count(doc['count'])
            or days != sorted(unique(days)) or days[-1] != doc['latest']
            or any(date.fromisoformat(d) > date.fromisoformat(doc['retrieved']) for d in days)):
        raise ValueError('Invalid public history coverage')
    return days


def exchange_days(doc, status):
    from import_checks import count
    rows = doc['rows']
    return (network_days(doc) == status['dates'] and doc['retrieved'] == status['retrieved']
            and all(0 < count(r['distinct_asns']) <= count(r['memberships'])
                    and count(r['exchanges']) > 0 for r in rows)
            and all(rows[-1][k] == status[k] for k in ('memberships', 'exchanges')))


def announcement_days(doc, status):
    from import_checks import count
    # A partial address-family update cannot add a point. Keep the
    # preceding matched day until both families have caught up.
    network_days(doc)
    if doc['min_peers'] != 10 or status['min_peers'] != 10:
        return False
    last = {}
    for row in doc['rows']:
        if (max(date.fromisoformat(row[k]) for k in ('date', 'registry')) > date.fromisoformat(row['retrieved'])
                or any(row[k] < last.get(k, '') for k in ('registry', 'retrieved'))
                or not 0 < count(row['announced']) <= count(row['registered'])):
            return False
        last = row
    if not last['retrieved'] == doc['retrieved'] <= status['retrieved']:
        return False
    if status['v4'] != status['v6']:
        return last['date'] <= max(status['v4'], status['v6'])
    return (last['date'] == status['v4'] and last['registry'] == status['registry']
            and last['registered'] == status['count'] and last['announced'] <= status['routed'])


def west_kelowna(status, archive):
    """Check grouped permit variants against source rows and the final state in the history."""
    from import_checks import count, instant, unique
    files, history = archive['files'], archive['history']
    checked = instant(status['checked_at'])
    if (status['source'] != 'https://gis.westkelownacity.ca/arcgis/rest/services/Public/BuildingPermits/FeatureServer/0'
            or not files or len(files) != count(status['permit_count']) or not files.keys() <= history.keys()):
        return False
    rows = count(status['unidentified_rows'])
    for key, events in history.items():
        if not key.strip() or not events:
            return False
        statuses = set()
        variants = files.get(key, [])
        if key in files and not variants:
            return False
        unique(tuple(row[:-1]) for row in variants)
        for row in variants:
            if len(row) != 7 or not count(row[-1]):
                return False
            rows += row[-1]
            statuses.add(row[0] or 'Status unavailable')
            for value in row[3:6]:
                if value is not None and date.fromisoformat(value).isoformat() != value:
                    return False
        previous = stamp = None
        for recorded, values in events:
            current = instant(recorded)
            if (not isinstance(values, list) or values != sorted(unique(values))
                    or current > checked or (stamp and current <= stamp)
                    or previous == values or (stamp is None and not values)):
                return False
            previous, stamp = values, current
        # A permit leaving the current list must still have an archived entry.
        if previous != sorted(statuses):
            return False
    return rows == count(status['feature_count'])


HISTORY_COMPANIONS = {
    'langleychanges/data/west-kelowna-status.json': ('langleychanges/data/west-kelowna.json',
        'permit files, unidentified rows, grouped features and dated status changes', west_kelowna),
    'ix-ledger/data/membership-history.json': ('ix-ledger/data/status.json',
        'distinct networks, memberships and exchange archive coverage', exchange_days),
    'asn-canada/data/history.json': ('asn-canada/data/status.json',
        'matched announcement dates, threshold and registration totals', announcement_days),
}
