"""Counterexamples for the network, publication and registry checks."""
from copy import deepcopy
import hashlib
import json
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
from network_imports import CHECKS, announcement_days, exchange_days


class NetworkImports(unittest.TestCase):
    def verify(self, path, good, *bad):
        check = CHECKS[path][1]
        self.assertTrue(check(good), path)
        for i, altered in enumerate(bad):
            with self.subTest(path=path, change=i):
                try:
                    valid = check(altered)
                except (AttributeError, IndexError, KeyError, TypeError, ValueError, OverflowError):
                    valid = False
                self.assertFalse(valid)

    def test_dated_network_counts(self):
        day, prior = '2026-12-16', '2026-12-15'
        doc = dict(schema=1, retrieved=day, latest=day, count=2, min_peers=10)
        rows = [dict(date=d, retrieved=d, registry=prior, registered=100, announced=91) for d in (prior, day)]
        h = dict(doc, rows=rows)
        s = dict(retrieved=day, v4=day, v6=day, registry=prior, count=100, routed=92, min_peers=10)
        self.assertTrue(announcement_days(h, s))
        self.assertFalse(announcement_days(dict(h, min_peers=1), s))
        self.assertFalse(announcement_days(h, dict(s, count=99)))
        self.assertFalse(announcement_days(h, dict(s, routed=90)))
        rows[0]['announced'] = 120
        self.assertFalse(announcement_days(h, s))
        rows = [dict(date=d, distinct_asns=9, exchanges=3, memberships=15) for d in (prior, day)]
        x = dict(doc, rows=rows)
        status = dict(dates=[prior, day], retrieved=day, exchanges=3, memberships=15)
        self.assertTrue(exchange_days(x, status))
        self.assertFalse(exchange_days(x, dict(status, memberships=16)))
        self.assertFalse(exchange_days(x, dict(status, dates=[day])))
        rows[0]['distinct_asns'] = 20
        self.assertFalse(exchange_days(x, status))

    def test_coverage_flag_and_row_digest_are_independent(self):
        path = 'atipdecisions/data/current.json'
        rows = [dict(id='oic-12', listing_date='2025-02-03', decision_date='2024-12-31',
                     year='2025', date='2025-02-03', date_basis='listing date')]
        body = json.dumps(rows, sort_keys=True, separators=(',', ':')).encode()
        doc = dict(captured_at='2025-02-04T00:00:00Z', checked_at='2025-02-05T00:00:00Z', records=rows,
                   records_sha256=hashlib.sha256(body).hexdigest(), source_reported_count=2, coverage_complete=False)
        self.verify(path, doc, dict(doc, coverage_complete=True), dict(doc, records=rows * 2),
                    dict(doc, records=[dict(rows[0], decision_date='2024-11-30')]))
        self.verify(path, dict(doc, coverage_complete=True, source_reported_count=1))

    def test_permit_returns_after_absence(self):
        path = 'langleychanges/data/permits.json'
        a, b, c, d = [f'2025-05-0{i}T00:00:00Z' for i in range(1, 5)]
        closed = dict(first_seen=a, last_seen=b, first_absent=c)
        current = dict(first_seen=d, last_seen=d)
        rows = [dict(id='BP1', periods=[closed, current]), dict(id='BP2', periods=[closed])]
        doc = dict(baseline_at=a, checked_at=d, listed_folders=1, source_rows=3, records=rows)
        self.verify(path, doc, dict(doc, listed_folders=2), dict(doc, records=rows[:1] * 2),
                    dict(doc, records=[dict(rows[0], periods=[closed, dict(current, first_seen=b)])]),
                    dict(doc, records=[dict(rows[0], periods=[dict(first_seen=a, last_seen=b)])]))

    def test_application_history_must_replay_to_present_state(self):
        path = 'langleychanges/data/applications.json'
        first, last = '2026-01-01', '2026-01-03'
        base = dict(baseline=True, first_seen=first, last_changed='', history=[], missing_since='')
        city = dict(base, jurisdiction='City', id='city:x')
        town = dict(base, jurisdiction='Township', id='township:y')
        history = [dict(date=last, changes={'status': dict(before='a', after='b')}),
                   dict(date=last, changes={'status': dict(before='b', after='c')}),
                   dict(date=last, changes={'listed': dict(before=True, after=False)})]
        missing = dict(city, id='city:z', history=history, status='c', last_changed=last, missing_since=last)
        doc = dict(tracking_started=first, retrieved_at=last + 'T05:00:00Z', records=[city, town, missing])
        broken = deepcopy(history)
        broken[1]['changes']['status']['before'] = 'x'
        self.verify(path, doc, *(dict(doc, records=[city, town, dict(missing, **edit)])
                                for edit in [dict(history=broken), dict(status='a'), dict(missing_since='')]))

    def test_reused_city_panel_after_temporary_generic_title(self):
        def doc(title):
            day = '2026-02-01'
            base = dict(baseline=True, first_seen=day, last_changed='', history=[], missing_since='')
            changes = [dict(date=day, changes={'title': dict(before=a, after=b)})
                       for a, b in [('DP 7-24 / RZ 06-24', 'Pending'), ('Pending', title)]]
            city = dict(base, jurisdiction='City', id='city:panel', title=title, history=changes, last_changed=day)
            town = dict(base, jurisdiction='Township', id='township:other')
            return dict(tracking_started=day, retrieved_at=day + 'T12:00:00Z', records=[city, town])
        self.verify('langleychanges/data/applications.json', doc('DP 07–24'), doc('DP 07-25'))

    def test_census_blank_flags_are_not_missing_observations(self):
        path = 'census-lens/data/status.json'
        receipt = dict(method='statcan-sdmx', geographies=4, indicators=3, observations=12,
                       blank_immigrant_flag_differences=2, bulk_snapshot_sha256='1'*64)
        doc = dict(count=4, verification=receipt)
        self.verify(path, doc, dict(doc, verification=dict(receipt, observations=10)), dict(doc, count=5))
        self.verify(path, dict(count=4, bulk_method='download', verification={'method': 'statcan-bulk-download'}))

    def test_age_partition_and_year_gaps(self):
        path = 'census-lens/data/age-estimates.json'
        row = dict(children=7, seniors=9, total=20)
        def example(years):
            return dict(start='2020', end='2021', checked='2022-01-01', count=1,
                        places={'2021S0503001': dict(years=years)})
        self.verify(path, example({'2020': row, '2021': row}), example({'2020': row, '2022': row}),
                    example({'2020': row, '2021': dict(row, seniors=14)}))

    def test_complaint_percentages_consistent_with_one_annual_total(self):
        path = 'ccts-ledger/data/index.json'
        rows = [dict(brand=str(n), accepted=n, closed=n+1, share=n / 10, resolution=80, escalation=5)
                for n in range(100, 90, -1)]
        year = dict(year=2024, start='2023-08-01', end='2024-07-31', brands=rows)
        doc = dict(first=year['start'], latest=year['end'], retrieved='2025-01-01', count=10, editions=[year])
        self.verify(path, doc, dict(doc, editions=[dict(year, year=2023)]),
                    dict(doc, editions=[dict(year, brands=[dict(rows[0], share=11.2)] + rows[1:])]))

    def test_last_mile_crosses_new_year_without_switching_direction(self):
        path = 'lastmilepercentile/data/status.json'
        def month(first, last):
            sources = {k: dict(sha256='1'*64, url=f'/{first}01T000000Z/{last}01T000000Z/{k}s_by_country_city_asn/data.parquet')
                       for k in ['download', 'upload']}
            return dict(month=first[:4] + '-' + first[4:], sources=sources, counts=dict(download=5, upload=3))
        months = [month('202601', '202602'), month('202512', '202601'), month('202511', '202512')]
        doc = dict(months=months, start='2025-11', end='2026-01', percentiles=[1,5,10,25,50,75,90,95,99],
                   min_count=100, cohorts=24)
        wrong = deepcopy(doc)
        wrong['months'][0]['sources']['upload'] = months[0]['sources']['download']
        self.verify(path, doc, wrong, dict(doc, cohorts=23), dict(doc, months=months[::-1]))

    def test_provider_retention_distinct_from_a_new_capture(self):
        path = 'rangeledger/data/index.json'
        now, old = '2026-01-04T10:00:00Z', '2026-01-03T10:00:00Z'
        providers = {'a': dict(status='ok', retrieved=now, v4=4, v6=1),
                     'b': dict(status='stale: download', retrieved=old, v4=1, v6=0),
                     'c': dict(status='unavailable: download', v4=0, v6=0)}
        doc = dict(latest=now[:10], prefixes=6, snapshots=[dict(id=now[:10], retrieved=now, providers=providers)])
        wrong = deepcopy(doc)
        wrong['snapshots'][0]['providers']['b']['status'] = 'ok'
        self.verify(path, doc, wrong, dict(doc, prefixes=5), dict(doc, snapshots=doc['snapshots'] * 2))

    def test_exchange_edition_dates(self):
        days = ['2020-03-09', '2024-11-02', '2024-11-09']
        doc = dict(dates=days, start=days[0], end=days[-1], retrieved='2025-01-01')
        self.verify('ix-ledger/data/status.json', doc, dict(doc, dates=[days[0], days[0], days[-1]]),
                    dict(doc, end=days[1]))

    def test_torix_peaks_do_not_repeat(self):
        a, b = ['2004-03-07', 1], ['2018-02-01', 22]
        doc = dict(checked='2024-03-31', records=[a,b])
        self.verify('ix-ledger/data/torix.json', doc, dict(doc, records=[a,[b[0],1]]),
                    dict(doc, records=[a,[a[0],22]]))

    def test_reused_finding_number_is_not_the_document_identifier(self):
        a, b = [dict(id='2019-003', title='Report', published='2020-01-01',
                     url='https://www.priv.gc.ca/en/' + key) for key in ('first', 'second')]
        doc = dict(count=2, records=[a,b], latest=a['published'], earliest=a['published'], retrieved='2021-04-05')
        self.verify('pipeda-findings/data/index.json', doc, dict(doc, records=[a,a]), dict(doc, latest='2021-01-01'))

    def test_fraud_tables_and_coverage(self):
        fields = dict(recordCount=100, coverageStart='2023-01-01', coverageEnd='2023-12-31', sha256='f'*64)
        cafc = dict(fields, id='cafc', canadaRecordCount=80, recordDateStart='2023-01-02', recordDateEnd='2023-12-30')
        ids = ('police-annual police-quarterly police-offences business-incidents business-reporting '
               'business-prevention-cost business-recovery-cost business-measures business-impacts').split()
        tables = '35100002 35100153 35100001 22100076 22100078 22100131 22100132 22100001 22100133'.split()
        rows = [dict(fields, id=k, table=t, url='?pid='+t+'01', downloadUrl='/'+t+'-eng.zip') for k,t in zip(ids,tables)]
        wrong = dict(rows[0], downloadUrl=rows[1]['downloadUrl'])
        self.verify('fraudpulse/data/manifest.json', dict(sources=[cafc,*rows]),
                    dict(sources=[dict(cafc, recordDateStart='2022-12-30'), *rows]),
                    dict(sources=[cafc, wrong, *rows[1:]]))

    def test_contract_fiscal_fourth_quarter_ends_in_following_year(self):
        doc = dict(firstPeriod='2024-2025-Q4', latestPeriod='2025-2026-Q1', periodStart='2025-01-01',
                   periodEnd='2025-06-30', count=3, scanned=15, sourceMD5='b'*32)
        self.verify('cloud-ledger/data/status.json', doc, dict(doc, periodStart='2024-01-01'),
                    dict(doc, latestPeriod='2025-2027-Q1'), dict(doc, scanned=2))


    def test_west_kelowna_repeats_anonymous_rows_and_withdrawals(self):
        from index_checks import history, rule
        root = 'https://coolcode.ca/langleychanges/data/'
        url, _, valid = rule('langleychanges', root+'west-kelowna-status.json')
        self.assertEqual(url, root+'west-kelowna.json')
        start, now = '2026-12-08T08:00:00Z', '2026-12-10T08:00:00Z'
        status = dict(checked_at=now, feature_count=3, permit_count=1, unidentified_rows=1,
                      source='https://gis.westkelownacity.ca/arcgis/rest/services/Public/BuildingPermits/FeatureServer/0')
        row = ['Issued', 'Residential', 'New', '2026-11-27', None, None, 2]
        entry = [start, ['Issued']]
        data = dict(files={'A':[row]}, history={'A':[entry], 'B':[deepcopy(entry), [now, []]]})
        self.assertTrue(valid(status, data))
        self.assertFalse(valid(dict(status, unidentified_rows=0), data))
        self.assertFalse(valid(status, dict(data, files={'A':[]})))
        wrong = deepcopy(data)
        wrong['files']['A'][0][0] = 'Closed'
        self.assertFalse(valid(status, wrong))
        wrong = deepcopy(data)
        wrong['history']['B'].pop()
        self.assertFalse(valid(status, wrong))
        prior = set(history('langleychanges', True, data))
        self.assertEqual(len(prior), 3)
        edited = deepcopy(data)
        edited['history']['B'][0][0] = '2026-12-09T08:00:00Z'
        self.assertTrue(valid(status, edited))
        self.assertEqual(len(prior.difference(history('langleychanges', True, edited))), 1)
        data['history']['B'].append(['2026-12-11T08:00:00Z', ['Issued']])
        self.assertFalse(valid(status, data))
