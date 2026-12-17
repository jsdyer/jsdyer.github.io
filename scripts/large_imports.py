"""Cross-check high-volume publications using only their existing Admin probes."""
from datetime import date, timedelta
import math
import re


def measured(value):
    return type(value) in (int, float) and math.isfinite(value) and value >= 0


def consecutive(items):
    return bool(items) and all(type(v) is int and v > 0 for v in items) and all(
        b == a + 1 for a, b in zip(items, items[1:]))


def bike_cities(d):
    from import_checks import count, unique
    cities = d['cities']
    unique(r['source'] for r in cities.values())
    checked = date.fromisoformat(d['checked_at'])
    for r in cities.values():
        # A disabled city can retain its own older check date and still count.
        captured = date.fromisoformat(r['checked_at'])
        if not (0 < count(r['series']) <= count(r['count'])
                and date.fromisoformat(r['first']) <= date.fromisoformat(r['last']) <= captured <= checked
                and type(r['retained']) is bool and (r['retained'] or checked == captured)):
            return False
    return ({'halifax', 'montreal', 'vancouver'} <= cities.keys()
            and sum(r['count'] for r in cities.values()) == count(d['count']))


def bike_share(d):
    from import_checks import count, instant
    checked = instant(d['checked_at']).date()
    for annual in d['annual'].values():
        if not annual:
            return False
        for year, archive in annual.items():
            total = 0
            for day, hours in archive['days'].items():
                stamp = date.fromisoformat(day)
                if (stamp.isoformat() != day or str(stamp.year) != year or stamp > checked
                        or not isinstance(hours, list) or len(hours) != 24):
                    return False
                total += sum(map(count, hours))
            # The extractor rejects more than 1% out-of-year trips. These
            # trips are counted separately and never added to the hourly bins.
            if not total or count(archive['count']) != total or 100 * count(archive['outside_year']) > total:
                return False
    return {'ba', 'tor'} <= d['annual'].keys()


def bike_weather(d):
    from import_checks import count
    first, last = date.fromisoformat(d['first']), date.fromisoformat(d['last'])
    previous = None
    for day, crossings, rain in d['rows']:
        stamp = date.fromisoformat(day)
        if (not first <= stamp <= last or (previous and stamp <= previous)
                or not measured(crossings) or not measured(rain)):
            return False
        previous = stamp
    assigned = len(d['rows']) + count(d['incomplete']) + count(d['no_weather'])
    return bool(d['rows']) and assigned == count(d['counter_days']) <= (last - first).days + 1


def salaries(d):
    from import_checks import count, unique
    # Alberta may legitimately reuse a single multi-year CSV. The join key
    # is province plus disclosure year, not a URL or an employee name.
    editions = d['editions']
    unique((r['province'], count(r['year'])) for r in editions)
    return ({'AB', 'BC', 'MB', 'ON'} <= {r['province'] for r in editions}
            and count(d['minimum_group']) >= 5
            and all(0 < count(r['count']) and count(r.get('zero_base_rows', 0)) <= r['count']
                    and measured(r['median']) for r in editions)
            and sum(r['count'] for r in editions) == count(d['count']))


def charities(d):
    from import_checks import count, unique
    years = [count(year) for year, n in d['covered']]
    sources, gifts = d['sources'], d['giftSources']
    if (not consecutive(years) or set(map(str, years)) != sources.keys() or gifts.keys() != sources.keys()
            or not unique(sources.values()) or not all(count(n) for _, n in d['covered'])
            or sum(n for _, n in d['covered']) != count(d['filings'])):
        return False
    for year, source in sources.items():
        # The 2011 CRA package has filings but no published gift file.
        if gifts[year] is None:
            if year != '2011':
                return False
        elif not gifts[year].startswith(source + '/resource/'):
            return False
    example = d['example']
    row = example['row']
    key = date.fromisoformat(row[0]).isoformat() + '_' + str(count(row[1]))
    # Multiple filings can share a fiscal date. The preview includes at most
    # five recipients, so never compare their subtotal with all grants.
    return (row[1] in years and gifts[str(row[1])] is not None
            and bool(re.fullmatch(re.escape(key) + r'(_[1-9][0-9]*)?', example['key']))
            and 0 < len(row[8]) == min(5, count(row[6])))


def grouped_files(d, versioned):
    from import_checks import count, digest, unique
    ids = unique(group['id'] for group in d['groups'])
    sources = d['sources']
    unique(s['url'] for s in sources)
    if not sources or not all(digest(s['sha256']) for s in sources):
        return False
    suffix = r'-[0-9a-f]{16}\.json\.gz' if versioned else r'\.json\.gz'
    total = 0
    for group in d['groups']:
        rows = count(group['count'])
        # Both packers split each group into consecutive 30,000-row files.
        if not rows or len(group['shards']) != (rows + 29999) // 30000:
            return False
        for index, name in enumerate(group['shards'], 1):
            prefix = re.escape(group['id']) + f'-{index:03}'
            if not re.fullmatch(prefix + suffix, name):
                return False
        total += rows
    return ids if total == count(d['count']) else set()


def corporations(d):
    from import_checks import count, unique
    ids = grouped_files(d, True)
    if (not {'inactive-or-dissolved-cbca', 'inactive-or-dissolved-non-cbca',
             'active-cbca', 'active-non-cbca'} <= ids
            or unique(s['label'] for s in d['sources']) != unique(g['label'] for g in d['groups'])):
        return False
    numbers = d['business_numbers']
    # Each ambiguous number has at least two matches. It may have many more.
    indexed = count(numbers['count'])
    shared = count(numbers['ambiguous_count'])
    return (0 < len(numbers['shards']) <= indexed and shared <= indexed
            and indexed + shared + count(numbers['missing_count']) <= d['count']
            and count(numbers['prefix_length']) == 3
            and all(re.fullmatch(r'[0-9]{3}', prefix)
                    and re.fullmatch('business-numbers-' + prefix + r'-[0-9a-f]{16}\.json\.gz', name)
                    for prefix, name in numbers['shards'].items()))


def place_names(d):
    from import_checks import REGIONS, unique
    ids = grouped_files(d, False)
    return (ids >= {region.lower() for region in REGIONS} | {'undersea'}
            and unique(s['label'] for s in d['sources']) >= {'Canada CSV', 'Undersea features CSV'})


def coops(d):
    from import_checks import count, unique
    end = date.fromisoformat(d['as_of'])
    return (0 < len(unique(r[0] for r in d['rows'])) == count(d['count'])
            and all(len(r) == 6 and r[0].isdecimal() and r[1].strip()
                    and date.fromisoformat(r[3]) <= end for r in d['rows']))


def name_coverage(d):
    from import_checks import count, instant
    coverage = d['coverage']
    areas = {k.rsplit('/', 1)[0] for k in coverage}
    end = instant(d['checked_at']).year
    # The two series can begin in different years, as they do in Ontario.
    return ({'canada', 'alberta', 'british-columbia', 'nova-scotia', 'ontario', 'quebec'} <= areas
            and coverage.keys() == {f'{a}/{s}' for a in areas for s in 'FM'}
            and all(0 < count(first) <= count(last) <= end for first, last in coverage.values())
            and 0 < count(d['names']) <= count(d['count']))


def rankings(d):
    from import_checks import unique
    for area, size in (('manitoba', 10), ('newfoundland-and-labrador', 100)):
        years = d[area]['years']
        if not consecutive(sorted(int(y) for y in years)):
            return False
        for pair in years.values():
            if pair.keys() != {'F', 'M'} or not all(
                    isinstance(names, list) and len(unique(name.strip().casefold() for name in names)) == size
                    for names in pair.values()):
                return False
    return True


def camping(d):
    from import_checks import count, unique
    # The summary includes only usable overnight campsite bookings. Review
    # missing seasons inside this archive, without assuming parks open all year.
    years, months, parks = d['years'], d['months'], d['parks']
    return (consecutive(years) and years[-1] <= date.fromisoformat(d['retrieved']).year
            and months == sorted(unique(months)) and bool(months)
            and all(1 <= count(m) <= 12 for m in months)
            and parks == sorted(unique(p.strip() for p in parks)) and bool(parks)
            and max(len(years), len(months), len(parks)) <= count(d['count']) <= count(d['sourceRows']))


def salmon(d):
    from import_checks import count, digest
    first, last = map(count, d['years'])
    # Each population/site pair can have at most one observation per year.
    # Method and presence are integer lookups. A single empty label is valid.
    for key in ('methods', 'presence'):
        labels = d[key]
        if (not isinstance(labels, list) or not all(isinstance(v, str) for v in labels)
                or not 0 < len(set(labels)) == len(labels) <= count(d['rows'])):
            return False
    return (d['measures'] == ['NATURAL_ADULT_SPAWNERS', 'NATURAL_SPAWNERS_TOTAL',
                              'TOTAL_RETURN_TO_RIVER', 'UNSPECIFIED_RETURNS']
            and 0 < count(d['populations']) <= count(d['series']) <= d['rows'] <= d['series'] * (last - first + 1)
            and first > 0 and last <= date.fromisoformat(d['edition']).year
            and date.fromisoformat(d['edition']) <= date.fromisoformat(d['retrieved'])
            and digest(d['sha256']))


def carts(d):
    from import_checks import count, digest, unique
    addresses = count(d['address_count'])
    if not (0 < count(d['street_count']) <= addresses == count(d['source']['addresses'])
            and digest(d['file_sha256']) and d['carts'].keys() >= {'Black', 'Blue', 'Green'}):
        return False
    days = set('Monday Tuesday Wednesday Thursday Friday Saturday Sunday Unspecified'.split())
    intervals = {'EVERY', 'EVEN', 'ODD', 'Unspecified'}
    total = multiples = 0
    for cart in d['carts'].values():
        served = count(cart['addresses'])
        single = served - count(cart['multiple'])
        if not 0 < served <= addresses:
            return False
        for season in ('summer', 'winter'):
            for key, labels in ((season, days), (season + '_intervals', intervals)):
                if not cart[key].keys() <= labels or sum(map(count, cart[key].values())) != single:
                    return False
        # Multiple schedules are not in the histograms but each needs at
        # least two source rows. The source can also have duplicate rows.
        total += served
        multiples += cart['multiple']
    ranges = unique(tuple(r) for r in d['date_ranges'])
    return (addresses <= total and total + multiples <= count(d['source']['rows'])
            and bool(ranges) and all(date.fromisoformat(a) <= date.fromisoformat(b)
                                     and date.fromisoformat(c) <= date.fromisoformat(e) for a, b, c, e in ranges)
            and bool(d['examples']) and all(d['examples'].values())
            and all(r[0] in d['carts'] and tuple(r[5:]) in ranges
                    and (r[1] or 'Unspecified') in days and (r[3] or 'Unspecified') in days
                    and (r[2] or 'Unspecified') in intervals and (r[4] or 'Unspecified') in intervals
                    for rows in d['examples'].values() for r in rows))


def hotspots(d):
    from import_checks import count, digest, instant
    end = instant(d['checked']).date()
    days = d['days']
    # FIRMS publishes complete UTC days ending the day before the check.
    return (1 <= len(days) <= 31
            and all(date.fromisoformat(day['date']) == end - timedelta(days=i) and digest(day['sha256'])
                    for i, day in enumerate(reversed(days), 1))
            and sum(count(day['count']) for day in days) == count(d['count']))


def fire_layers(d):
    from import_checks import count, digest
    first, last = count(d['startYear']), count(d['endYear'])
    if not (0 < first <= last <= date.fromisoformat(d['checked']).year and digest(d['inputVersion'])):
        return False
    # Older layers can start before the requested period. Every target year
    # must occur once, with neither an overlap nor a gap at a file boundary.
    spans = []
    for layer in d['layers']:
        match = re.fullmatch(r'NFDB_poly_([0-9]{4})to([0-9]{4})_[0-9]{8}', layer)
        if not match:
            return False
        start, end = map(int, match.groups())
        if end < start:
            return False
        if first <= end and start <= last:
            spans.append((max(start, first), min(end, last)))
    spans.sort()
    return (bool(spans) and spans[0][0] == first and spans[-1][1] == last
            and all(a[1] + 1 == b[0] for a, b in zip(spans, spans[1:])))


def export_months(d):
    from import_checks import REGIONS, month_index, unique
    first, last = month_index(d['start']), month_index(d['end'])
    periods = [month_index(m[:4] + '-' + m[4:]) for m in d['months']]
    source_years = unique(re.fullmatch(r'CIMT-CICM_Dom_Exp_([0-9]{4})\.zip',
                                       url.rsplit('/', 1)[-1]).group(1) for url in d['sources'])
    return (consecutive(periods) and periods[0] == first and periods[-1] == last
            and source_years == {m[:4] for m in d['months']}
            and d['provinces'].keys() == REGIONS and 'all' in d['products']
            and all(name and code and (not key.startswith('hs') or key[2:] == code)
                    for key, (name, code) in d['products'].items()))


def state_trade(d):
    from import_checks import REGIONS, count, digest, month_index, unique
    first, last = month_index(d['start']), month_index(d['end'])
    months = last - first + 1
    # Table 12-10-0099 has a combined NT/NU record until March 1999.
    # Separate exports and imports for both territories begin in April.
    split = month_index('1999-04') - first
    areas = REGIONS | {'CA', 'NTNU'}
    states = set(('US AK AL AR AZ CA CO CT DC DE FL GA HI IA ID IL IN KS KY LA MA MD ME MI MN MO MS MT '
                  'NC ND NE NH NJ NM NV NY OH OK OR PA RI SC SD TN TX UT VA VT WA WI WV WY OT').split())
    flows = ('exports', 'imports')
    if (not 0 < split < months or count(d['months']) != months or d['areas'].keys() != areas
            or d['states'].keys() != states or d['files'].keys() != {f'{a}-{f}.json' for a in areas for f in flows}):
        return False
    unique(r['sha256'] for r in d['files'].values())
    coverage = 0
    for area in areas:
        start = split if area in ('NT', 'NU') else 0
        end = split - 1 if area == 'NTNU' else months - 1
        for flow in flows:
            file = d['files'][f'{area}-{flow}.json']
            if (count(file['first']) != start or count(file['last']) != end or not digest(file['sha256'])):
                return False
            coverage += end - start + 1
    # Suppressed values occupy a cell, but are not observed values.
    return (len(unique(d['products'])) == 22
            and 0 < count(d['count']) and d['count'] + count(d['suppressedOrBlank'])
            == coverage * len(d['states']) * len(d['products']))


def interprovincial(d):
    from import_checks import REGIONS
    totals, years, routes = d['totals'], d['years'], d['routeYears']
    if not (consecutive(years) and consecutive(routes) and set(routes) <= set(years)
            and d['latest'] == years[-1] and d['routeLatest'] == routes[-1]
            and d['places'].keys() == REGIONS | {'CA'}):
        return False
    strings = set(map(str, years))
    for area in d['places']:
        for basis in (('current',) if area == 'CA' else ('current', 'real')):
            series = [totals[f'{area}-{basis}-{i}'] for i in (1, 2, 3)]
            if any(s.keys() != strings or not all(map(measured, s.values())) for s in series):
                return False
            # Only current-dollar goods and services are additive. Allow
            # one displayed unit of rounding in the reported millions.
            if basis == 'current' and any(abs(series[0][y] - series[1][y] - series[2][y]) > 1
                                          for y in strings):
                return False
    return True


def housing_context(d):
    from import_checks import count, unique
    tables = {'rent': '18100004', 'earnings': '14100223', 'completions': '34100126'}
    vectors = d['vectors']
    if (d['geographies'].keys() != vectors.keys() or 'Canada' not in vectors
            or any(d['sources'][key]['table'] != table for key, table in tables.items())):
        return False
    codes = unique(code for fields in vectors.values() for code in fields.values())
    if not all(re.fullmatch('v[0-9]+', code) for code in codes):
        return False
    for area, fields in d['geographies'].items():
        if fields.keys() != tables.keys() or vectors[area].keys() != tables.keys():
            return False
        for key, series in fields.items():
            if not series:
                return False
            for year, r in series.items():
                value = r['value']
                if not re.fullmatch('[0-9]{4}', year) or (value is not None and not measured(value)):
                    return False
                # Annual completions are published directly. Rent and earnings
                # require all twelve monthly observations for an annual value.
                if key != 'completions':
                    months = count(r['months'])
                    if months > 12 or (months == 12) != (value is not None):
                        return False
    return True


def new_homes(d):
    from import_checks import count, month_index, unique
    edition = month_index(d['edition'])
    areas = d['areas']
    # The same benchmark vectors the local importer requires to reach the
    # current edition. Other historic series may legitimately end earlier.
    required = {'v111955442', 'v111955556', 'v111955463', 'v111955499'}
    if not required <= areas.keys() or len(unique(a['name'] for a in areas.values())) != count(d['count']):
        return False
    for code, r in areas.items():
        start = month_index(r['start'])
        values = r['values']
        end = start + len(values) - 1
        if (not re.fullmatch('v[0-9]+', code) or not isinstance(values, list)
                or not values or end > edition or (code in required and end != edition)
                or values[0] is None or values[-1] is None
                or any(v is not None and not measured(v) for v in values)):
            return False
        for label in unique(r['caution']):
            offset = month_index(label) - start
            if not 0 <= offset < len(values) or values[offset] is None:
                return False
    return True


def property_transfers(d):
    from import_checks import month_index, unique, count
    first, last = month_index(d['first_period']), month_index(d['latest_period'])
    files = d['sources']
    years = sorted(unique(count(r['year']) for r in files))
    return (first <= last and consecutive(years) and years[0] == (first - 1) // 12
            and years[-1] == (last - 1) // 12
            and all(r['url'].endswith(f"/municipal_monthly_{r['year']}.csv") for r in files))


def uk_house_prices(d):
    from import_checks import month_index, count
    months = month_index(d['edition']) - month_index(d['first']) + 1
    fields = {'AveragePrice', 'DetachedPrice', 'SemiDetachedPrice', 'TerracedPrice', 'FlatPrice',
              'FTBPrice', 'FOOPrice', 'CashPrice', 'MortgagePrice', 'NewPrice', 'OldPrice',
              'SalesVolume', 'CashSalesVolume', 'MortgageSalesVolume', 'NewSalesVolume', 'OldSalesVolume'}
    areas = count(d['areas'])
    return (d['source'].endswith(f"/UK-HPI-full-file-{d['edition']}.csv")
            and d['fields'].keys() == fields and all(0 < count(v) <= areas for v in d['fields'].values())
            and areas <= count(d['observations']) <= areas * months)


CHECKS = {
    'bikecounts/data/index.json': ('city counter dates and combined observations', bike_cities),
    'bikecounts/data/bike-share.json': ('hourly bike trips against annual archives', bike_share),
    'bikecounts/data/burrard-weather.json': ('matched and excluded Burrard counter days', bike_weather),
    'sunshineledger/data/status.json': ('disclosure totals by province and year', salaries),
    'charityflows/manifest.json': ('filing years, grant sources and example link', charities),
    'corporateghosts/data/manifest.json': ('corporation files and business number index', corporations),
    'corporateghosts/ns-coops.json': ('Nova Scotia co-operative identifiers and dates', coops),
    'namesforget/data/manifest.json': ('place name regions and numbered files', place_names),
    'namewaves/data/index.json': ('birth name series by region and sex', name_coverage),
    'namewaves/rankings.json': ('annual ranked name lists for both provinces', rankings),
    'campcalendar/data/status.json': ('camping seasons and reservation exclusions', camping),
    'salmonlines/data/source.json': ('salmon measure order, methods and site histories', salmon),
    'pickupday/data/status.json': ('cart schedules against address totals by season', carts),
    'firefootprints/data/firms/status.json': ('satellite detection totals by UTC day', hotspots),
    'firefootprints/data/status.json': ('fire history coverage between map layers', fire_layers),
    'exportneighbours/data/edition.json': ('export months, source years and product codes', export_months),
    'exportneighbours/states/edition.json': ('state trade periods, regional files and missing cells', state_trade),
    'exportneighbours/interprovincial/annual.json': ('annual provincial goods and services series', interprovincial),
    'housing-pulse/data/context.json': ('housing vectors and complete annual averages', housing_context),
    'housing-pulse/data/new-homes.json': ('new house index dates and caution flags', new_homes),
    'housing-pulse/data/transfer-status.json': ('BC transfer files by calendar year', property_transfers),
    'housing-pulse/data/uk-status.json': ('UK price fields, edition and area coverage', uk_house_prices),
}
