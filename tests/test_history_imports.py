"""Small synthetic examples, including damaging changes that preserve headline totals."""
from copy import deepcopy
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
from history_imports import CHECKS
from import_checks import REGIONS, check_import


class HistoryChecks(unittest.TestCase):
    def check(self, path, good, *bad):
        url = 'https://coolcode.ca/' + path
        slug = path.split('/')[0]
        self.assertEqual(check_import(slug, url, good), [])
        for i, doc in enumerate(bad):
            with self.subTest(path=path, change=i):
                self.assertEqual(check_import(slug, url, doc), ['Check ' + CHECKS[path][0]])

    def test_reports_keep_subject_and_institution_references_distinct(self):
        row = [12, 'Organization', 7, ['Old name'], [0, 1], [0]]
        doc = {'from': '2015-09-01', 'to': '2016-10-12', 'sourceDate': '2017-01-01',
               'reports': 7, 'institutions': ['Dept', 'Agency'], 'subjects': ['Arts'], 'entries': [row]}
        self.check('lobbytrail/index.json', doc, dict(doc, reports=6),
                   dict(doc, entries=[row[:5] + [[1]]]),
                   dict(doc, entries=[row, row], reports=14),
                   dict(doc, entries=[row[:4] + [[0, 0], []]]))

    def test_group_files_follow_location_sort_order(self):
        a, b = [dict(label=name, file=f'group-{i}.json', count=i)
                for i, name in enumerate(['Alberta', 'Quebec'], 1)]
        doc = dict(groups=[a, b], count=3)
        self.check('researchgrants/data/index.json', doc, dict(doc, count=4),
                   dict(doc, groups=[b, a]), dict(doc, groups=[a, dict(b, file=a['file'])]))

    def test_canadian_projects_include_supplement_and_zero_participation_releases(self):
        def release(name, n):
            return dict(edition='2026-01-31', canada=n,
                        url=f'https://cordis.europa.eu/data/cordis-{name}projects-csv.zip')
        releases = dict(HORIZON=release('HORIZON', 4), FP3=release('fp3', 0))
        doc = dict(releases=releases, additional=2, projects=6, checked='2026-02-01')
        self.check('researchgrants/cordis/canada-status.json', doc, dict(doc, projects=4),
                   dict(doc, releases=dict(releases, FP3=release('fp4', 0))),
                   dict(doc, checked='2026-01-30'))

    def test_rain_coverage_is_per_forecast_hour_and_allows_multiple_local_places(self):
        hours = list(range(3, 55, 3))
        places = [[0, f'Place {i}', 53, -2, 'GB', 'England', [0] * len(hours)] for i in range(10)]
        places[0][-1][0] = None
        doc = dict(run='2026-04-01T00:00:00Z', checked='2026-04-01T08:00:00Z', hours=hours, places=places)
        below = deepcopy(doc)
        below['places'][1][-1][0] = None
        shifted = deepcopy(doc)
        shifted['places'][1][-1].pop()
        self.check('weatherarchive/uk/data/rain.json', doc, below, shifted,
                   dict(doc, hours=hours[::-1]), dict(doc, places=places[:-1] + [places[1]]))

    def test_beach_series_are_keyed_by_site_and_day(self):
        readings = [['2025-07-02', 0], ['2025-07-03', 13.4]]
        a = dict(slug='cove', tag='tag-a', rows=readings)
        b = dict(slug='bay', tag='tag-b', rows=readings)
        self.check('beachsheet/data/metro-vancouver.json', dict(sites=[a, b]),
                   dict(sites=[a, dict(b, tag=a['tag'])]),
                   dict(sites=[dict(a, rows=[readings[0], readings[0]])]),
                   dict(sites=[dict(a, rows=[['2025-07-02', None]])]))
        site = dict(name='Beach', slug='beach', rows=[readings[0], ['2025-07-03', None]])
        doc = dict(sheet='2014-2025', sites=[site])
        self.check('beachsheet/data/ottawa.json', doc, dict(doc, sheet='2014-2024'),
                   dict(doc, sites=[dict(site, rows=[site['rows'][1]])]),
                   dict(doc, sites=[dict(site, rows=[['2025-07-03', -2]])]))

    def test_charge_bins_are_sparse_but_separate(self):
        doc = dict(bins=[[200, 8, 1], [350, 0, 5]], totals=[8, 6], count=14, sha256='8' * 64)
        self.check('masspeaks/data/edition.json', doc, dict(doc, totals=[6, 8]),
                   dict(doc, bins=[[200, 8, 1], [200, 0, 5]]), dict(doc, count=15))

    def test_annual_reports_reconcile_with_the_correct_source_despite_missing_year(self):
        sources = [dict(package='water-taking' if year else 'permit-to-take-water',
                        year=year, resource=str(i), sha256=str(i) * 64, count=n)
                   for i, (year, n) in enumerate([(None, 10), (2020, 3), (2022, 2)])]
        first, last = {'matched': 2, 'partial-year': 1}, {'matched': 1, 'no-permit-source': 1}
        edition = dict(id='a', sources=sources, permitCount=10, annualCount=5, matches={'2020': first, '2022': last})
        self.check('waterrights/data/index.json', dict(editions=[edition]),
                   dict(editions=[dict(edition, matches={'2022': first, '2020': last})]),
                   dict(editions=[dict(edition, permitCount=5)]),
                   dict(editions=[dict(edition, annualCount=3)]),
                   dict(editions=[dict(edition, sources=[*sources, sources[-1]])]))

    def test_orbit_omissions_not_counted_and_future_epoch_permitted(self):
        row = ['?', 'UNK', 0, 87.8, 10]
        doc = dict(checkedAt='2026-03-01T01:00:00Z', earliestEpoch='2026-02-25T01:00:00Z',
                   latestEpoch='2026-03-02T00:50:00Z', fields=['owner', 'type', 'launchYear', 'periodMinutes', 'count'],
                   rows=[row, ['CA', 'PAY', 2024, 100.5, 10]], objects=20, omitted=1)
        self.check('orbitalcensus/data/periods.json', doc, dict(doc, objects=21),
                   dict(doc, rows=[row, row]), dict(doc, latestEpoch='2026-03-02T04:00:00Z'))

    def test_electricity_balances_across_classes_and_regions_where_published(self):
        def readings(total, utility, industry):
            return {'2026-03': [[total, ''], [utility, ''], [industry, '']]}
        history = {r.lower(): readings(10, 8, 2) for r in REGIONS}
        history['ca'] = readings(130, 104, 26)
        history['pe'] = readings(10, 8, None)
        doc = dict(columns=['Total all classes of electricity producer', 'Electricity producers, electric utilities',
                            'Electricity producers, industries'], history=history)
        self.check('gridpulse/monthly-generation/producers.json', doc,
                   dict(doc, history=dict(history, ca=readings(131, 104, 27))),
                   dict(doc, history=dict(history, ca=readings(130, 105, 25))),
                   dict(doc, history=dict(history, bc=readings(10, 8, 3))),
                   dict(doc, history=dict(history, pe={})), dict(doc, columns=doc['columns'][::-1]))

    def test_winnipeg_time_bands_reconcile_with_calendar_and_missing_rows(self):
        # February 2024 began on Thursday. Day three is a Saturday.
        days = [[0, 0, 0] for _ in range(29)]
        days[0], days[2] = [4, 47, 0], [0, 0, 2]
        cells = [0] * 30
        cells[3:6], cells[15:18] = days[0], days[2]
        def snapshot(counts, omitted=1, rate=85.3):
            w = dict(rows=54, omitted=omitted, days=days, routes={'1': ['Bus', counts]})
            return dict(rows=[dict(month='2024-01', edmonton=84.2),
                              dict(month='2024-02', edmonton=rate, winnipeg=w)])
        self.check('transitreceipt/data/world/performance.json', snapshot(cells),
                   snapshot(cells[15:] + cells[:15]), snapshot(cells[::-1]),
                   snapshot(cells, omitted=0), snapshot(cells, rate=True), snapshot(cells, rate=101))

    def test_forecast_receipts_bind_the_station_and_provider_to_the_capture_window(self):
        first = dict(capture='2026-10-01T03:03:01Z', station='toronto', provider='noaa-gfs', count=40,
                     path='receipts/2026-10/20261001T00-toronto-noaa-gfs.json')
        second = dict(capture='2026-10-01T06:01:23Z', station='halifax', provider='metoffice-global-spot', count=8,
                      path='receipts/2026-10/20261001T06-halifax-metoffice-global-spot.json')
        doc = dict(stations={'halifax': {}, 'toronto': {}}, providers={'noaa-gfs': 'GFS', 'metoffice-global-spot': 'UK'},
                   checked='2026-10-01T06:03:00Z', first_capture=first['capture'], last_capture=second['capture'],
                   forecast_points=48, receipts=[second, first])
        self.check('forecastreceipt/data/index.json', doc, dict(doc, forecast_points=40),
                   dict(doc, receipts=[first, dict(second, station='toronto')]),
                   dict(doc, receipts=[first, dict(second, path=second['path'].replace('T06', 'T00'))]),
                   dict(doc, receipts=[dict(first, count=39), dict(second, count=9)]),
                   dict(doc, last_capture=first['capture']))

    def test_quarter_sequence_crosses_year_boundary_and_keeps_the_right_workbook(self):
        def entry(q, key):
            return dict(quarter=q, url='https://open.canada.ca/download/tfwp_' + q.lower() + '_pos_en.xlsx',
                        sha256=key * 64, records_sha256=('f' if key == '1' else 'e') * 64, row_count=8)
        a, b = entry('2025Q4', '1'), entry('2026Q1', '2')
        doc = dict(quarters=[a, b], row_count=16)
        self.check('lmiatrail/data/index.json', doc, dict(doc, quarters=[a, entry('2026Q2', '2')]),
                   dict(doc, quarters=[a, dict(b, records_sha256=a['records_sha256'])]),
                   dict(doc, quarters=[dict(a, url=b['url']), dict(b, url=a['url'])]), dict(doc, row_count=8))

    def test_partial_cpi_years_must_not_be_published_as_annual_results(self):
        row = dict(index=101.5, months=12)
        doc = dict(regions=['Canada'], annual={'Canada': {'2025': row}},
                   latest_month={'Canada': dict(date='2026-03', index=105, vector='v1')},
                   coverage={'Canada': dict(first_month='2024-12', last_month='2026-03',
                                             first_complete_year='2025', last_complete_year='2025', complete_years=1)})
        partial = deepcopy(doc)
        partial['annual']['Canada'] = {'2026': row}
        partial['coverage']['Canada'].update(first_complete_year='2026', last_complete_year='2026')
        self.check('inflation-basket/data/dollars.json', doc, partial,
                   dict(doc, annual={'Canada': {'2025': dict(row, months=11)}}),
                   dict(doc, annual={'Canada': {'2025': dict(row, index=float('nan'))}}),
                   dict(doc, regions=['Canada', 'Manitoba']))

    def test_incident_months_can_predate_recent_refresh_but_not_the_archive(self):
        a, b = ['Tools', '2025-06', 5], ['Tools', '2025-07', 5]
        doc = {'from': '2025-06-01', 'refreshedFrom': '2025-07-01', 'checked': '2025-07-08T00:00:00Z',
               'counts': [a, b], 'reports': 10}
        self.check('recallradar/us/data/reports.json', doc, dict(doc, counts=[b, b]),
                   dict(doc, counts=[['Tools', '2025-05', 5], b]), dict(doc, reports=11))

    def test_ip_report_uses_only_the_latest_edition(self):
        base = 'https://ftp.arin.net/pub/stats/arin/'
        a = dict(file='20201118.json.gz', date='2020-11-18', ipv4=12, ipv6=3,
                 source=base + 'archive/2020/delegated-arin-extended-20201118.gz')
        b = dict(file='latest.json.gz', date='2026-01-01', ipv4=17, ipv6=8,
                 source=base + 'delegated-arin-extended-latest')
        doc = dict(latest=b['date'], count=25, editions=[a, b])
        self.check('prefixdiary/ip/status.json', doc, dict(doc, count=40),
                   dict(doc, editions=[dict(a, date='2020-11-17'), b]),
                   dict(doc, editions=[a, dict(b, source=a['source'])]))
