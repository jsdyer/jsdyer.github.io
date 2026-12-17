"""Same-count and missing-data failure cases for the in-memory Admin checks."""
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
from import_checks import REGIONS
from large_imports import CHECKS

HASH = 'a' * 64


class LargeImports(unittest.TestCase):
    def accepts(self, path, doc, expected=True):
        # Exercise the same exact route and exception handling as Admin.
        from import_checks import check_import
        label, _ = CHECKS[path]
        actual = check_import(path.split('/')[0], '/' + path, doc)
        self.assertEqual(actual, [] if expected else ['Check ' + label], path)

    def test_counter_retention_is_distinct_from_unmarked_old_data(self):
        path = 'bikecounts/data/index.json'
        cities = {city: dict(source=city, first='2025-01-01', last='2025-01-02',
                            checked_at='2026-01-01', retained=False, series=1, count=4)
                  for city in ['halifax', 'montreal', 'vancouver']}
        doc = dict(checked_at='2026-01-01', cities=cities, count=12)
        cities['vancouver'].update(retained=True, checked_at='2025-12-01')
        self.accepts(path, doc)
        cities['vancouver']['retained'] = False
        self.accepts(path, doc, False)
        cities['vancouver']['retained'] = True
        cities['halifax']['count'] += 1
        self.accepts(path, doc, False)

    def test_annual_bike_trip_file_must_own_all_24_hours_in_year(self):
        path = 'bikecounts/data/bike-share.json'
        annual = {s: {'2024': dict(days={'2024-02-29': [10] * 24}, count=240, outside_year=1)}
                  for s in ('ba', 'tor')}
        doc = dict(annual=annual, checked_at='2025-02-01T00:00:00Z')
        self.accepts(path, doc)
        row = annual['tor']['2024']
        row['outside_year'] = 3
        self.accepts(path, doc, False)
        row['outside_year'] = 1
        row['days'] = {'2025-01-01': [10] * 24}
        self.accepts(path, doc, False)
        row['days'] = {'2024-02-29': [10] * 22 + [20]}
        self.accepts(path, doc, False)
        row['days'] = {'2024-02-29': [10] * 22 + [19, True]}
        self.accepts(path, doc, False)
        row['days'] = {'2024-02-29': [10] * 23 + [0]}
        self.accepts(path, doc, False)

    def test_weather_join_exclusions_and_missing_precipitation(self):
        path = 'bikecounts/data/burrard-weather.json'
        doc = dict(first='2026-01-01', last='2026-01-04', counter_days=4, incomplete=1, no_weather=1,
                   rows=[['2026-01-01', 123.45, 0], ['2026-01-04', 95, 2.5]])
        self.accepts(path, doc)
        self.accepts(path, dict(doc, no_weather=0), False)
        self.accepts(path, dict(doc, rows=doc['rows'][:1] * 2), False)
        doc['rows'][0][2] = None
        self.accepts(path, doc, False)

    def test_reusing_salary_file_is_valid_but_repeating_edition_is_not(self):
        path = 'sunshineledger/data/status.json'
        rows = [dict(province=p, year=2024, count=20, median=123456) for p in ('BC', 'MB', 'ON', 'AB')]
        rows.append(dict(rows[-1], year=2025, zero_base_rows=1))
        doc = dict(minimum_group=5, editions=rows, count=100)
        self.accepts(path, doc)
        self.accepts(path, dict(doc, minimum_group=4), False)
        rows[-1]['year'] = 2024
        self.accepts(path, doc, False)

    def test_charities_missing_2011_gift_file_and_wrong_year_links(self):
        path = 'charityflows/manifest.json'
        row = ['2011-12-31', 2012, 9, 8, 7, 6, 1, 50, [['', 'Recipient', 50]]]
        doc = dict(covered=[[2010, 10], [2011, 6], [2012, 8]], filings=24,
                   sources={'2010': 'a', '2011': 'b', '2012': 'c'},
                   giftSources={'2010': 'a/resource/t', '2011': None, '2012': 'c/resource/u'},
                   example=dict(key='2011-12-31_2012_1', row=row))
        self.accepts(path, doc)
        self.accepts(path, dict(doc, filings=23), False)
        self.accepts(path, dict(doc, example=dict(key='2011-12-31_2011', row=row)), False)
        doc['giftSources']['2012'] = doc['giftSources']['2010']
        self.accepts(path, doc, False)

    def test_corporation_shard_ownership_and_ambiguous_business_numbers(self):
        path = 'corporateghosts/data/manifest.json'
        groups = [dict(id=g, label=g, count=2, shards=[g + '-001-0123456789abcdef.json.gz'])
                  for g in ('active-cbca', 'active-non-cbca', 'inactive-or-dissolved-cbca',
                            'inactive-or-dissolved-non-cbca')]
        sources = [dict(url=g['id'], label=g['label'], sha256=HASH) for g in groups]
        numbers = dict(count=5, missing_count=1, ambiguous_count=1, prefix_length=3,
                       shards={'000': 'business-numbers-000-0123456789abcdef.json.gz'})
        doc = dict(count=8, groups=groups, sources=sources, business_numbers=numbers)
        self.accepts(path, doc)
        self.accepts(path, dict(doc, business_numbers=dict(numbers, ambiguous_count=3)), False)
        wrong = {'001': numbers['shards']['000']}
        self.accepts(path, dict(doc, business_numbers=dict(numbers, shards=wrong)), False)
        groups[0]['shards'], groups[1]['shards'] = groups[1]['shards'], groups[0]['shards']
        self.accepts(path, doc, False)

    def test_coops_keep_independent_records_with_same_name(self):
        path = 'corporateghosts/ns-coops.json'
        rows = [[code, 'Society', 'Town', '2023-01-01', 'Type', 'N'] for code in ('1', '2')]
        doc = dict(as_of='2024-04-04', rows=rows, count=2)
        self.accepts(path, doc)
        self.accepts(path, dict(doc, as_of='2022-01-01'), False)
        rows[0][0] = '2'
        self.accepts(path, doc, False)

    def test_geographic_names_require_every_region_and_final_file(self):
        path = 'namesforget/data/manifest.json'
        groups = [dict(id=g, count=1, shards=[g + '-001.json.gz']) for g in
                  sorted(r.lower() for r in REGIONS) + ['undersea']]
        groups[0]['count'] += 30000
        groups[0]['shards'].append('ab-002.json.gz')
        sources = [dict(url=s, label=s, sha256=HASH) for s in ('Canada CSV', 'Undersea features CSV')]
        doc = dict(count=30000 + len(groups), groups=groups, sources=sources)
        self.accepts(path, doc)
        self.accepts(path, dict(doc, sources=sources[:1]), False)
        groups[0]['shards'].pop()
        self.accepts(path, doc, False)

    def test_birth_names_may_have_different_start_dates(self):
        path = 'namewaves/data/index.json'
        areas = 'canada alberta ontario british-columbia nova-scotia quebec'.split()
        coverage = {a + '/' + sex: [1913 if sex == 'F' else 1917, 2025] for a in areas for sex in 'FM'}
        doc = dict(coverage=coverage, count=2000, names=300, checked_at='2026-01-01T00:00:00Z')
        self.accepts(path, doc)
        del coverage['ontario/F']
        self.accepts(path, doc, False)

    def test_ranking_duplicate_displaces_a_name(self):
        path = 'namewaves/rankings.json'
        doc = {a: {'years': {'2008': {sex: [f'Name{i}' for i in range(n)] for sex in 'FM'}}}
               for a, n in [('manitoba', 10), ('newfoundland-and-labrador', 100)]}
        self.accepts(path, doc)
        doc['manitoba']['years']['2008']['M'][0] = ' NAME1 '
        self.accepts(path, doc, False)

    def test_seasonal_closure_vs_missing_year(self):
        path = 'campcalendar/data/status.json'
        doc = dict(years=[2021, 2022, 2023], months=[5, 6, 8], parks=['One', 'Two'], count=80,
                   sourceRows=100, retrieved='2025-10-31')
        self.accepts(path, doc)
        self.accepts(path, dict(doc, years=[2021, 2023]), False)
        self.accepts(path, dict(doc, count=101), False)

    def test_salmon_column_order_site_year_capacity_and_codebook(self):
        path = 'salmonlines/data/source.json'
        doc = dict(years=[2010, 2011], populations=1, series=2, rows=4, methods=['', 'Walk'],
                   presence=['PRESENT', ''], sha256=HASH, edition='2012-06-01', retrieved='2012-06-02',
                   measures=['NATURAL_ADULT_SPAWNERS', 'NATURAL_SPAWNERS_TOTAL',
                             'TOTAL_RETURN_TO_RIVER', 'UNSPECIFIED_RETURNS'])
        self.accepts(path, doc)
        self.accepts(path, dict(doc, measures=doc['measures'][::-1]), False)
        self.accepts(path, dict(doc, rows=5), False)
        self.accepts(path, dict(doc, methods=['', 'Walk', 'Walk']), False)

    def test_collection_histograms_exclude_multiple_schedules(self):
        path = 'pickupday/data/status.json'
        bins = {k: {'Unspecified': 1, ('EVERY' if k.endswith('intervals') else 'Monday'): 1}
                for k in ('summer', 'winter', 'summer_intervals', 'winter_intervals')}
        carts = {k: dict(bins, addresses=3, multiple=1) for k in ('Green', 'Blue', 'Black')}
        dates = ['2025-04-01', '2025-10-31', '2025-11-01', '2026-03-31']
        doc = dict(carts=carts, address_count=4, street_count=2, file_sha256=HASH,
                   source=dict(rows=14, addresses=4), date_ranges=[dates],
                   examples={'Example': [['Blue', '', '', '', '', *dates]]})
        self.accepts(path, doc)
        self.accepts(path, dict(doc, source=dict(rows=11, addresses=4)), False)
        carts['Green']['summer_intervals'] = {'Monday': 2}
        self.accepts(path, doc, False)
        carts['Green']['summer_intervals'] = {'EVERY': 3}
        self.accepts(path, doc, False)

    def test_utc_hotspot_window_cannot_repeat_a_day(self):
        path = 'firefootprints/data/firms/status.json'
        doc = dict(checked='2024-03-01T01:00:00Z', count=3,
                   days=[dict(date='2024-02-28', count=1, sha256=HASH), dict(date='2024-02-29', count=2, sha256=HASH)])
        self.accepts(path, doc)
        self.accepts(path, dict(doc, count=2), False)
        doc['days'][0]['date'] = '2024-02-29'
        self.accepts(path, doc, False)

    def test_fire_map_layers_cannot_overlap_or_skip_target_years(self):
        path = 'firefootprints/data/status.json'
        layers = ['NFDB_poly_1972to2020_20250630', 'NFDB_poly_2021to2024_20250630']
        doc = dict(startYear=2000, endYear=2024, checked='2025-11-01', layers=layers, inputVersion=HASH)
        self.accepts(path, doc)
        for start in (2020, 2022):
            layers[1] = f'NFDB_poly_{start}to2024_20250630'
            self.accepts(path, doc, False)

    def test_exports_cross_calendar_year_and_keep_leading_zero_hs_codes(self):
        path = 'exportneighbours/data/edition.json'
        doc = dict(start='2025-12', end='2026-02', months=['202512', '202601', '202602'],
                   sources=[f'/zip/CIMT-CICM_Dom_Exp_{y}.zip' for y in (2025, 2026)],
                   provinces=dict.fromkeys(REGIONS, 'Province'), products={'all': ['All', 'All'], 'hs01': ['Animals', '01']})
        self.accepts(path, doc)
        self.accepts(path, dict(doc, months=['202512', '202602']), False)
        self.accepts(path, dict(doc, sources=doc['sources'][:1] * 2), False)
        doc['products']['hs01'][1] = '1'
        self.accepts(path, doc, False)

    def test_state_trade_nt_nu_split_and_suppressed_observations(self):
        path = 'exportneighbours/states/edition.json'
        areas = dict.fromkeys(REGIONS | {'CA', 'NTNU'}, 'Area')
        files = {f'{a}-{f}.json': dict(first=int(a in {'NT', 'NU'}), last=int(a != 'NTNU'))
                 for a in areas for f in ('exports', 'imports')}
        for index, file in enumerate(files.values()):
            file['sha256'] = f'{index:064x}'
        states = ('US AK AL AR AZ CA CO CT DC DE FL GA HI IA ID IL IN KS KY LA MA MD ME MI MN MO MS MT '
                  'NC ND NE NH NJ NM NV NY OH OK OR PA RI SC SD TN TX UT VA VT WA WI WV WY OT').split()
        # 13 geographic units before April 1999, 14 afterwards, in both directions.
        total = (13 + 14) * 2 * 22 * 53
        doc = dict(areas=areas, files=files, count=total - 2, suppressedOrBlank=2, start='1999-03',
                   end='1999-04', months=2, products=list(map(str, range(22))),
                   states=dict.fromkeys(states, 'State'))
        self.accepts(path, doc)
        self.accepts(path, dict(doc, count=total), False)
        duplicate = dict(files)
        duplicate['CA-exports.json'] = duplicate['CA-imports.json']
        self.accepts(path, dict(doc, files=duplicate), False)
        files['NT-exports.json']['first'] = 0
        files['CA-imports.json']['first'] = 1
        self.accepts(path, doc, False)

    def test_interprovincial_trade_only_current_prices_are_additive(self):
        path = 'exportneighbours/interprovincial/annual.json'
        areas = dict.fromkeys(REGIONS | {'CA'}, 'Area')
        totals = {f'{a}-{basis}-{i}': {'2018': n, '2019': n} for a in areas
                  for basis in ('real', 'current') if a != 'CA' or basis != 'real'
                  for i, n in enumerate([200 if basis == 'real' else 100, 70, 30], 1)}
        doc = dict(totals=totals, places=areas, years=[2018, 2019], routeYears=[2018], latest=2019, routeLatest=2018)
        self.accepts(path, doc)
        self.accepts(path, dict(doc, latest=2018), False)
        totals['NS-current-2']['2019'] = 60
        self.accepts(path, doc, False)

    def test_annual_averages_never_use_partial_data_and_vectors_are_unique(self):
        path = 'housing-pulse/data/context.json'
        fields = dict(rent={'2025': dict(months=12, value=125.1)}, earnings={'2025': dict(months=8, value=None)},
                      completions={'2024': dict(value=100)})
        ids = dict(rent='v1', earnings='v2', completions='v3')
        sources = dict(rent=dict(table='18100004'), earnings=dict(table='14100223'), completions=dict(table='34100126'))
        doc = dict(geographies={'Canada': fields}, vectors={'Canada': ids}, sources=sources)
        self.accepts(path, doc)
        fields['earnings']['2025']['value'] = 1000
        self.accepts(path, doc, False)
        fields['earnings']['2025']['months'] = 12
        self.accepts(path, doc)
        ids['rent'] = ids['earnings']
        self.accepts(path, doc, False)

    def test_new_home_caution_must_mark_an_observed_month(self):
        path = 'housing-pulse/data/new-homes.json'
        areas = {v: dict(name=v, start='2025-12', values=[20, None, 21], caution=['2025-12'])
                 for v in ('v111955442', 'v111955556', 'v111955463', 'v111955499')}
        areas['v123'] = dict(name='Historic', start='2020-05', values=[23], caution=[])
        doc = dict(areas=areas, edition='2026-02', count=5)
        self.accepts(path, doc)
        self.accepts(path, dict(doc, edition='2026-03'), False)
        areas['v111955442']['caution'] = ['2026-01']
        self.accepts(path, doc, False)

    def test_bc_transfer_year_to_source(self):
        path = 'housing-pulse/data/transfer-status.json'
        sources = [dict(year=y, url=f'/municipal_monthly_{y}.csv') for y in (2024, 2025)]
        doc = dict(first_period='2024-10', latest_period='2025-03', sources=sources)
        self.accepts(path, doc)
        sources[1]['url'] = sources[0]['url']
        self.accepts(path, doc, False)

    def test_uk_prices_allow_uneven_coverage_but_reject_impossible_area_months(self):
        path = 'housing-pulse/data/uk-status.json'
        keys = ('AveragePrice DetachedPrice SemiDetachedPrice TerracedPrice FlatPrice FTBPrice FOOPrice '
                'CashPrice MortgagePrice NewPrice OldPrice SalesVolume CashSalesVolume MortgageSalesVolume '
                'NewSalesVolume OldSalesVolume').split()
        doc = dict(areas=3, observations=5, first='2025-12', edition='2026-01',
                   source='/UK-HPI-full-file-2026-01.csv', fields=dict.fromkeys(keys, 2))
        self.accepts(path, doc)
        self.accepts(path, dict(doc, observations=7), False)
        self.accepts(path, dict(doc, source='/UK-HPI-full-file-2025-12.csv'), False)
        doc['fields']['FlatPrice'] = 4
        self.accepts(path, doc, False)
