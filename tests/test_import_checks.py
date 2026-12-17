from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
from import_checks import CHECKS, REGIONS, SUPPORTED, check_import


def inspect(path, doc):
    return check_import(path.split('/')[0], 'https://coolcode.ca/' + path, doc)


class ImportChecks(unittest.TestCase):
    def test_hourly_pay_pairs_and_suppressed_months(self):
        from import_checks import WAGE_SERIES
        path='priceatlas/work-time/hourly.json'
        rates={f'{year}-{m:02d}':25.0 for year in range(2020,2026) for m in range(1,13)}
        areas={k:{name:dict(vector=v, rates=rates.copy())
                  for name,v in zip(('average','median'),pair)} for k,pair in WAGE_SERIES.items()}
        data=dict(checked='2026-01-12',areas=areas)
        del areas['ON']['median']['rates']['2024-10']
        self.assertFalse(inspect(path,data))
        areas['ON'],areas['BC']=areas['BC'],areas['ON']
        self.assertTrue(inspect(path,data))
        areas['ON'],areas['BC']=areas['BC'],areas['ON']
        for value in (0, -1, True, float('nan'), None):
            areas['AB']['average']['rates']['2025-04']=value
            self.assertTrue(inspect(path,data))
        areas['AB']['average']['rates']['2025-04']=27
        self.assertTrue(inspect(path,dict(data,checked='2026-06-12')))
        del areas['MB']
        self.assertTrue(inspect(path,data))

    def test_market_counts_must_balance_and_not_duplicate(self):
        path='priceatlas/grocery-watch/data.json'
        day='2026-12-10'
        basket=dict(date=day,month='2026-12',through=day,slug='montreal',city='Montréal, QC',
                    chain='Example',cents=12345,observed=48,estimated=2,low=False,result='not_compared')
        week=dict(accessed=day,fallback=False,rows=[basket],source='https://grocerypulse.ca/free-data/basket-totals.csv')
        month=dict(week,source='https://grocerypulse.ca/free-data/basket-totals-monthly.csv')
        row=dict(date=day,value=100.2,change='+0.2%',items=700,setup=False)
        index=dict(week,source='https://vynn.ai/index/weekly',rows=[row])
        data=dict(schema=1,week=week,month=month,index=index)
        self.assertFalse(inspect(path,data))
        for bad in [[basket,basket],[dict(basket,estimated=1)],[dict(basket,observed=True)],
                    [dict(basket,through='2027-01-01')]]:
            self.assertTrue(inspect(path,dict(data,month=dict(month,rows=bad))))
        self.assertTrue(inspect(path,dict(data,week=month)))
        self.assertTrue(inspect(path,dict(data,index=dict(index,rows=[row,row]))))

    def test_device_ledger_splits_rows_by_identifier_state(self):
        key = 'deviceledger/data/status.json'
        url = 'https://health-products.canada.ca/api/medical-devices/'
        sources = [dict(state=state, latest='2026-12-01', licences=4, links=8,
                        identifier_rows=12, matched_rows=10, repeated_rows=2, blank_rows=1,
                        unmatched_rows=1, url=url + f'licence/?state={state}&type=json&lang=en',
                        identifiers=url + f'deviceidentifier/?state={state}&type={fmt}')
                   for state, fmt in [('active', 'json'), ('archived', 'xml')]]
        d = dict(checked_at='2026-12-03T00:00:00Z', sources=sources, verified_shards=256, links=16)
        self.assertFalse(inspect(key, d))
        for changed in [dict(links=17), dict(verified_shards=255), dict(sources=sources[:1] * 2)]:
            self.assertTrue(inspect(key, dict(d, **changed)))
        for changed in [dict(url=sources[1]['url']), dict(repeated_rows=1), dict(blank_rows=True),
                        dict(matched_rows=9), dict(unmatched_rows=2), dict(identifier_rows=13)]:
            self.assertTrue(inspect(key, dict(d, sources=[dict(sources[0], **changed), sources[1]])))

    def test_exact_routes_only_and_incomplete_manifests(self):
        self.assertEqual(SUPPORTED, {k.split('/')[0] for k in CHECKS})
        for key in CHECKS:
            with self.subTest(key=key):
                for value in (None, {}, 'token', []):
                    self.assertTrue(inspect(key, value)[0].startswith('Check '))
        self.assertEqual(inspect('carecompass/data/unrelated.json', {}), [])
        self.assertEqual(check_import('other', '/carecompass/data/status.json', {}), [])

    def test_document_errors_are_counted_without_copying_the_message(self):
        key = 'documenttrail/data/status.json'
        doc = dict(documents={'a': {}, 'b': {}}, errors=[])
        self.assertFalse(inspect(key, doc))
        doc['errors'] = ['sensitive', {'message': '<html>'}]
        self.assertEqual(inspect(key, doc), ['Document refresh errors · 2'])
        doc['errors'] = 'sensitive'
        self.assertEqual(inspect(key, doc), ['Check document refresh status'])

    def test_balanced_counts_do_not_hide_wrong_regional_files(self):
        regions = dict.fromkeys(REGIONS, 1)
        info = dict(csvSha256='b' * 64, regions=regions, extractDate='2026-12-01')
        from data_integrity import SPECTRUM_KINDS
        doc = dict(imports={k: dict(info, regions=regions.copy()) for k in SPECTRUM_KINDS}, shards=[
            dict(kind=k, province=r, file=f'{k}-{r.lower()}.json',
                 extractDate=info['extractDate'], csvSha256=info['csvSha256']) for r in regions
            for k in sorted(SPECTRUM_KINDS)])
        route = 'spectrumatlas/manifest.json'
        self.assertFalse(inspect(route, doc))
        doc['imports']['maritime']['regions']['SK'] = 0
        doc['imports']['satellite']['regions']['PE'] = 0
        self.assertFalse(inspect(route, doc))
        for kind in ('fixed', 'terrestrial'):
            doc['imports'][kind]['regions']['SK'] = 0
            self.assertTrue(inspect(route, doc))
            doc['imports'][kind]['regions']['SK'] = 1
        row = doc['shards'][0]
        for field, value in [('file', 'other'), ('csvSha256', 'a' * 64), ('extractDate', '2026-11-30')]:
            bad = dict(doc, shards=[{**row, field: value}] + doc['shards'][1:])
            self.assertTrue(inspect(route, bad))
        route = 'spectrum-explorer/data/status.json'
        tx = dict(tx_by_region=regions, csv_bytes=123, bands_sha256='c' * 64)
        self.assertFalse(inspect(route, tx))
        regions['XX'] = regions.pop('BC')
        self.assertTrue(inspect(route, tx))

    def test_child_care_retained_sources_and_review_dates(self):
        key = 'carecompass/data/status.json'
        oldest = '2026-10-19T13:00:00Z'
        retained = '2026-11-02T22:00:00-07:00'
        latest = '2026-12-06T10:00:00Z'
        rows = [dict(id=region.lower(), checked_at=latest, record_count=10, check_status='verified')
                for region in sorted(REGIONS - {'MB', 'PE'})]
        rows += [dict(id='mb', checked_at=retained, record_count=5, check_status='retained'),
                 dict(id='pe', checked_at=oldest, record_count=5, check_status='reviewed')]
        d = dict(sources=rows, record_count=120, retained_sources=['mb'], checked_at=oldest,
                 reviewed_sources={'pe': oldest}, automated_checked_at='2026-11-03T05:00:00Z')
        self.assertFalse(inspect(key, d))
        for change in (dict(retained_sources=[]), dict(checked_at=latest), dict(automated_checked_at=oldest),
                       dict(reviewed_sources={}), dict(record_count=121), dict(sources=rows[1:], record_count=110),
                       dict(sources=[rows[1], *rows[1:]])):
            self.assertTrue(inspect(key, dict(d, **change)))

    def test_rejected_regional_lists_prompt_review_even_if_public_counts_are_unchanged(self):
        key = 'carecompass/data/status.json'
        date = '2026-12-13T19:00:00-08:00'
        rows = {region.lower(): dict(id=region.lower(), checked_at=date, record_count=1,
                                     check_status='verified') for region in sorted(REGIONS)}
        rows['mb'].update(record_count=1239, check_status='retained', check_failed_at='short_inventory',
                          check_error='sensitive message')
        rows['sk'].update(record_count=408, check_status='retained', check_failed_at='interactive_registry')
        rows['nu'].update(check_status='retained', check_failed_at='permission_page')
        doc = dict(sources=list(rows.values()), record_count=1658, retained_sources=['sk','mb','nu'],
                   checked_at=date, automated_checked_at=date, reviewed_sources={})
        self.assertEqual(inspect(key, doc), [
            'Manitoba returned too few listings. Kept 1,239 listings verified 2026-12-14 UTC.',
            'Saskatchewan changed its registry. Kept 408 listings verified 2026-12-14 UTC.'])
        rows['mb']['finder_comparison'] = dict(reported=644, open=643, matched=640)
        self.assertIn('599 earlier IDs were absent', inspect(key, doc)[0])
        rows['mb']['finder_comparison']['matched'] = 644
        self.assertTrue(inspect(key, doc)[0].startswith('Check '))
        del rows['mb']['finder_comparison']
        # A later successful import clears the warning, even at equal totals.
        for code in ('mb','sk'):
            rows[code]['check_status'] = 'verified'
            doc['retained_sources'].remove(code)
        self.assertFalse(inspect(key, doc))
        self.assertTrue(inspect(key, dict(doc,record_count=1659))[0].startswith('Check '))

    def test_ontario_phone_check_is_separate_from_main_inventory(self):
        key = 'carecompass/data/ontario-phone-status.json'
        d = dict(phone_checked_at='2026-12-06T10:00:00Z', phone_failed_at=None, phone_matches=10)
        self.assertFalse(inspect(key, d))
        self.assertTrue(inspect(key, dict(d, phone_failed_at='2026-12-16T10:00:00Z')))
        self.assertTrue(inspect(key, dict(d, phone_matches=False)))

    def test_sparse_product_editions_and_year_alignment(self):
        key = 'importtrail/data/status.json'
        d = dict(trade_years=[2018, 2024], latest_year=2024, checked_at='2026-12-01T00:00:00Z',
                 product_count=12, product_year_count=19)
        self.assertFalse(inspect(key, d))
        d['products_by_year'] = {'2018': 8, '2024': 11}
        self.assertFalse(inspect(key, d))
        for change in (dict(trade_years=[2024, 2024]), dict(trade_years=[2024, 2018]),
                       dict(latest_year=2018), dict(product_year_count=11), dict(product_year_count=25),
                       dict(products_by_year={'2019': 8, '2024': 11}), dict(products_by_year={'2018': 6, '2024': 13}),
                       dict(products_by_year=None)):
            self.assertTrue(inspect(key, dict(d, **change)))

        d['list_counts'] = {year: dict(codes=13, labels=9, national=21, origins=36) for year in ('2018', '2024')}
        self.assertFalse(inspect(key, d))
        d['list_counts']['2024']['codes'] = 10
        self.assertTrue(inspect(key, d))

    def test_business_profiles_need_canada_and_balance_regional_totals(self):
        key = 'businessbench/data/status.json'
        d = dict(year=2024, checked_at='2026-12-03T11:00:01+00:00', industry_count=5, regional_cohorts=8)
        self.assertFalse(inspect(key, d))
        self.assertTrue(inspect(key, dict(d, year=2027)))
        self.assertTrue(inspect(key, dict(d, regional_cohorts=4)))
        self.assertFalse(inspect(key, dict(d, cohorts_by_area={'00': 5, '10': 3})))
        for areas in ({'00': 3, '10': 5}, {'00': 5, 'AB': 3}, {'00': 5, '10': 2}, {'00': 5, '10': None}):
            self.assertTrue(inspect(key, dict(d, cohorts_by_area=areas)))

    def test_ircc_issued_before_observation_and_different_program_dates(self):
        key = 'processinghistory/data/index.json'
        programs = {'visitor-outside-canada': 'Visit', 'study': 'Study', 'work': 'Work', 'supervisa': 'Super'}
        d = dict(programs=programs, seriesCount=20, captureCount=3, latestHash='b'*64,
                 latestSourceDate='2026-12-03', latestObservedAt='2026-12-04T11:30:00Z',
                 checkedAt='2026-12-16T10:00:00Z')
        self.assertFalse(inspect(key, d))
        stats = {k: dict(issued='2026-12-03', rows=5, numbered=3, unavailable=2) for k in programs}
        stats['work']['issued'] = '2026-11-24'
        d['programStats'] = stats
        self.assertFalse(inspect(key, d))
        for change in (dict(checkedAt='2026-12-02T20:00:00Z'), dict(latestSourceDate='2026-12-06'),
                       dict(seriesCount=21), dict(latestHash='abc'), dict(programStats={'work': stats['work']})):
            self.assertTrue(inspect(key, dict(d, **change)))
        stats['work']['unavailable'] = 1
        self.assertTrue(inspect(key, d))

    def test_drawer_history_can_be_sparse_or_include_future_predictions(self):
        key = 'datadrawer/data/status.json'
        now = '2026-11-11T00:00:00Z'
        row = dict(id='moons', periods=4, rows=8, first='1900-02', last='2050-01',
                   checked=now, attempted=now, errors=[])
        d = dict(drawers={'moons': row}, attempted=now, checked_at=now, errors=[])
        self.assertFalse(inspect(key, d))
        row['newly_blank'] = 1
        self.assertEqual(inspect(key, d), ['Previously numeric readings now blank (1) · moons'])
        del row['newly_blank']
        for change in (dict(newly_blank=True), dict(newly_blank=9), dict(first='2050-01'), dict(first='2024-17'), dict(first='2049-12'),
                       dict(rows=3), dict(periods=True), dict(id='other'), dict(checked=None),
                       dict(complete_history=True, minimum_periods=10), dict(errors=['unreported failure'])):
            self.assertTrue(inspect(key, dict(d, drawers={'moons': dict(row, **change)})))
        row['errors'] = ['sensitive text']
        d['errors'] = ['moons · sensitive text']
        self.assertEqual(inspect(key, d), ['Data Drawer collection errors · 1'])

    def test_price_atlas_late_entry_missing_values_and_suppressed_vectors(self):
        key = 'priceatlas/snapshot.json'
        months = ['2025-12', '2026-01', '2026-02']
        codes = sorted(REGIONS | {'CA'})
        vectors = {code: f'v{i}' for i, code in enumerate(codes) if code != 'NU'}
        regions = {code: [None, 1.25, 1.75] for code in codes}
        regions['NT'] = [None] * 3  # Vector exists but every observation is suppressed.
        regions['NU'] = [None] * 3  # No vector for this region.
        row = dict(id=vectors['CA'], name='Eggs', vectors=vectors, regions=regions)
        coverage = {k: dict(products=1, first='2026-01', last='2026-02', status='published') for k in codes}
        for code in ['NT', 'NU']:
            coverage[code] = dict(products=0, first=None, last=None, status='unavailable')
        d = dict(months=months, groups={k: k for k in codes}, coverage=coverage, products=[row])
        self.assertFalse(inspect(key, d))
        stats = dict(csvSha256='a'*64, sourceRows=27, observedRows=24, unavailableRows=3,
                     seriesCount=13, latestMonth='2026-02')
        d['integrity'] = stats
        self.assertFalse(inspect(key, d))
        for change in (dict(observedRows=23), dict(unavailableRows=2), dict(latestMonth='2026-01'),
                       dict(seriesCount=14), dict(csvSha256='bad'), dict(sourceRows=24, unavailableRows=0)):
            self.assertTrue(inspect(key, dict(d, integrity=dict(stats, **change))))
        self.assertTrue(inspect(key, dict(d, months=['2025-12', '2025-12', '2026-02'])))
        for change in (dict(id='v9999'), dict(vectors=dict(vectors, BC=vectors['CA'])),
                       dict(regions=dict(regions, AB=[None, 1.25])), dict(regions=dict(regions, AB=[True]*3)),
                       dict(regions=dict(regions, NU=[1, 2, 3])), dict(regions=dict(regions, AB=[float('nan')]*3))):
            self.assertTrue(inspect(key, dict(d, products=[dict(row, **change)])))
        coverage['BC']['first'] = '2025-12'
        self.assertTrue(inspect(key, d))

    def test_contributions_cannot_move_across_versions(self):
        key = 'donationradar/data/current.json'
        rows, shards = [], []
        for version, fingerprint in [('submitted', 'a' * 64), ('reviewed', 'b' * 64)]:
            shards.append(dict(version=version, province='AB', sha256=fingerprint, file=version, count=2))
            rows.append(dict(version=version, province='AB', shard_sha256=fingerprint, rows=2,
                             id=version, amount_cents=600, monetary_cents=300, nonmonetary_cents=300,
                             distribution={'a': 2}))
        doc = dict(records=rows, source_shards=shards, total_records=4)
        self.assertFalse(inspect(key, doc))
        for field, value in [('version', 'reviewed'), ('shard_sha256', 'b'*64),
                             ('amount_cents', 601), ('distribution', {'a': 1})]:
            self.assertTrue(inspect(key, dict(doc, records=[{**rows[0], field: value}, rows[1]])))

    def test_duplicate_files_and_counts_disguised_as_booleans(self):
        key = 'atip/data/manifest.json'
        doc = dict(total=2, countsByMonth={'2026-12': 2},
                   shards=[dict(file='a', records=1), dict(file='b', records=1)])
        self.assertFalse(inspect(key, doc))
        self.assertTrue(inspect(key, dict(doc, countsByMonth={'2026-12': 1})))
        doc['shards'][1]['file'] = 'a'
        self.assertTrue(inspect(key, doc))
        doc['shards'][1] = dict(file='b', records=True)
        self.assertTrue(inspect(key, doc))

    def test_same_station_count_cannot_hide_duplicate_ids(self):
        key = 'chargegaps/data/afdc.json'
        d = dict(recordCount=2, excludedCoordinates=1, sourceRecords=3, records=[{'id': 5}, {'id': 7}])
        self.assertFalse(inspect(key, d))
        d['records'][1]['id'] = 5
        self.assertTrue(inspect(key, d))

    def test_unmatched_inspections_are_not_assigned_to_directory(self):
        key = 'inspectiontrail/data/surrey-status.json'
        d = dict(record_count=14, report_ids=7, matched_ids=5, unassigned_rows=4,
                 directory_ids=5, directory_rows=6)
        self.assertFalse(inspect(key, d))
        self.assertTrue(inspect(key, dict(d, matched_ids=6)))
        self.assertTrue(inspect(key, dict(d, unassigned_rows=1)))

    def test_contract_capture_balance_and_change_identity(self):
        key = 'contractpatterns/data/history.json'
        first = dict(captured_at='2026-12-03T01:00:00Z', records_sha256='a'*64, sha256='b'*64,
                     file='archive/2026-12/20261203T010000Z-aaaaaaaaaaaa.json.gz',
                     initial=True, count=1, added=1, removed=0, changed=0,
                     examples=[dict(id='p|1', kind='added')])
        second = dict(first, captured_at='2026-12-09T01:00:00Z', records_sha256='c'*64,
                      file='archive/2026-12/20261209T010000Z-cccccccccccc.json.gz',
                      initial=False, added=0, examples=[])
        self.assertFalse(inspect(key, [first, second]))
        for bad in (dict(count=2), dict(changed=1), dict(records_sha256='d'*64),
                    dict(added=1, removed=1, changed=1), dict(initial=True)):
            self.assertTrue(inspect(key, [first, dict(second, **bad)]))
        self.assertTrue(inspect(key, [first, first]))

    def test_inventory_requires_each_city_even_when_sum_balances(self):
        key = 'canopycensus/data/index.json'
        cities = {k: dict(source=k, count=10, checked_at='2026-12-17')
                  for k in ('halifax', 'vancouver', 'montreal', 'edmonton')}
        d = dict(count=40, checked_at='2026-12-17', cities=cities)
        self.assertFalse(inspect(key, d))
        self.assertTrue(inspect(key, dict(d, count=39)))
        self.assertTrue(inspect(key, dict(d, checked_at='2026-12-18')))
        cities.pop('halifax')
        self.assertTrue(inspect(key, dict(d, count=30)))

    def test_crossing_wait_types_and_key_even_with_a_recomputed_digest(self):
        import hashlib
        import json
        key = 'borderpulse/data/current.json'
        row = dict(crossing='coutts', reported_at='2026-12-16T00:00:00Z',
                   id='Current report:coutts:2026-12-16T00:00:00Z', status='censored',
                   lower=0, upper=5, commercial=dict(status='missing', lower=None, upper=None))

        def report(rows):
            raw = json.dumps(rows, sort_keys=True, separators=(',', ':')).encode()
            return dict(records=rows, missing_current=[], records_sha256=hashlib.sha256(raw).hexdigest())

        valid = report([row])
        self.assertFalse(inspect(key, valid))
        self.assertTrue(inspect(key, dict(valid, records_sha256='c'*64)))
        self.assertTrue(inspect(key, dict(valid, missing_current=['coutts'])))
        for bad in ([row, row], [dict(row, crossing='other')], [dict(row, upper=0)],
                    [dict(row, commercial=dict(status='missing', lower=0, upper=0))]):
            self.assertTrue(inspect(key, report(bad)))
