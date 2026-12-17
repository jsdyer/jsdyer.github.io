"""Synthetic editions include withheld amounts, legitimate gaps and repeated names."""
from copy import deepcopy
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import import_checks
from regional_imports import CHECKS, COMPANIONS


class RegionalChecks(unittest.TestCase):
    def check(self, path, good, *bad):
        label, validate = CHECKS[path]
        self.assertTrue(validate(good))
        slug, url = path.split('/')[0], 'https://coolcode.ca/' + path
        self.assertEqual(import_checks.check_import(slug, url, good), [])
        for i, change in enumerate(bad):
            with self.subTest(path=path, change=i):
                self.assertEqual(import_checks.check_import(slug, url, change), ['Check ' + label])

    def test_events_use_toronto_midnight_and_oldest_city_check(self):
        stamp = '2026-12-01T02:05:00Z'
        d = dict(first='2026-11-30', last='2026-12-29', count=4, ambiguous_rows=1,
                 checked_at=stamp, source_modified=None)
        self.check('eventradar/data/library-status.json', d, dict(d, first='2026-12-01'),
                   dict(d, last='2026-12-30'), dict(d, source_modified='2026-12-01T02:06:00Z'))
        later = '2026-12-01T02:06:00Z'
        cities = {'whitehorse-civic': dict(count=0, checked_at=stamp),
                  'edmonton-civic': dict(count=4, checked_at=later)}
        status = dict(checked_at=stamp, sources=cities)
        self.check('eventradar/data/municipal-status.json', status,
                   dict(status, checked_at=later), dict(status, sources={'whitehorse-civic': cities['whitehorse-civic']}))

    def test_radio_schedule_can_span_midnight_and_sunday(self):
        slot = dict(start='23:00', end='01:00', days=[0, 2])
        show = dict(id='music', station='a', slots=[slot])
        doc = dict(stations={'a': {}}, shows=[show], unconfirmedShows=[dict(show, id='other')])
        self.check('atlanticdial/schedule.json', doc, dict(doc, unconfirmedShows=[show]),
                   dict(doc, shows=[dict(show, station='b')]),
                   dict(doc, shows=[dict(show, slots=[slot, dict(slot, days=[2])])]),
                   dict(doc, shows=[dict(show, slots=[dict(slot, days=[7])])]))

    def test_radio_episode_links_and_full_feed_coverage(self):
        a = dict(feed='FM', url='https://example.org/show', published='2026-02-03T00:00:00Z')
        b = dict(a, feed='AM', published='2026-02-02T00:00:00Z')
        d = dict(feeds={'FM': {}, 'AM': {}}, retrieved='2026-02-04', episodes=[a, b])
        self.check('atlanticdial/episodes.json', d, dict(d, episodes=[b, a]), dict(d, episodes=[a, a, b]),
                   dict(d, episodes=[a, dict(b, feed='FM', url=b['url'] + '2')]), dict(d, retrieved='2026-02-02'))

    def test_radio_recording_links_bind_cue_to_reel(self):
        row = dict(reel=5001, number=5, cue='00:02:03', url='https://archive.ca/item/?Search=5001&t=00:02:03')
        doc = dict(source='https://archive.ca/reels/', recordings=[row])
        self.check('atlanticdial/recordings.json', doc, dict(doc, recordings=[dict(row, reel=5002)]),
                   dict(doc, recordings=[dict(row, cue='00:02:04')]), dict(doc, recordings=[row, row]))

    def test_landings_rounding_and_withheld_provincial_cell(self):
        rows = [dict(year=2024, region=p, kg=10, cad=7) for p in
                ('New Brunswick', 'Newfoundland and Labrador', 'Nova Scotia', 'Prince Edward Island',
                 'Quebec', 'British Columbia', 'Atlantic', 'Canada')]
        rows[-2].update(kg=50, cad=34)
        rows[-1].update(kg=60, cad=42)
        rows[0].update(cad=None, cadStatus='withheld')
        d = dict(rows=rows, firstYear='2024', lastYear='2024')
        self.check('clamground/data/records.json', d, dict(d, rows=[*rows[:-1], dict(rows[-1], cad=45)]),
                   dict(d, rows=[dict(rows[0], kg=12), *rows[1:]]),
                   dict(d, rows=[dict(rows[0], cad=0), *rows[1:]]),
                   dict(d, rows=[rows[1], *rows[1:]]), dict(d, firstYear='2023'))

    def test_ferries_exclude_the_most_recent_partial_month(self):
        routes = dict.fromkeys(('FerryDH', 'FerryHD', 'FerryWH', 'FerryHW'))
        d = dict(routes=routes, records=30, missing=1, boardings=1000, sourceLatest='2024-03-10',
                 start='2023-03-01', end='2024-02-29', retrieved='2024-03-12')
        self.check('ferrycountss/data/status.json', d, dict(d, end='2024-02-28'),
                   dict(d, start='2023-03-02'), dict(d, sourceLatest='2024-02-29'))

    def test_snow_station_counts_and_observation_dates(self):
        d = dict(count=20, manual=15, automated=5, readings=160, latest='2024-12-31', retrieved='2025-01-01')
        self.check('snowcourses/status.json', d, dict(d, manual=20), dict(d, latest='2025-01-02'))

    def test_spill_identity_includes_province_and_location(self):
        claim = dict(page=63, submission=['-'], decision=['-'])
        row = dict(key='lac-2020-04-03-riviere-quebec', place='Rivière', description=['Rivière', 'Ship'],
                   province='Quebec', name='Lac', date='2020-04-03', page=63, claims=[claim, dict(claim, page=64)])
        doc = dict(end=2024, records=[row], count=1)
        self.check('spillledger/data/edition.json', doc, dict(doc, records=[dict(row, province='Ontario')]),
                   dict(doc, records=[dict(row, page=64)]), dict(doc, records=[dict(row, description=['Other'])]))

    def test_pantry_prices_count_observed_cells_and_bind_archive_to_table(self):
        periods = ['2024-01', '2024-02']
        region = dict(periods=periods, values={'eggs': [7, None], 'milk': [3, 4]},
                      vectors={'eggs': 'v101', 'milk': 'v102'})
        late = dict(periods=periods[1:], values={'eggs': [None], 'milk': [4]}, vectors={'milk': 'v103'})
        scanner = dict(id='18100245', frequency='monthly', start=periods[0], end=periods[-1],
                       count=4, packages={'eggs': {}, 'milk': {}}, regions={'Canada': region, 'North': late},
                       archive='https://example.org/18100245-eng.zip', source='https://example.org/?pid=1810024501',
                       archiveSha256='a' * 64)
        book = dict(frequency='annual', start='1935', end='2008', count=2, packages={'eggs': {}},
                    regions={'Canada': dict(periods=['1935', '2008'], values={'eggs': [2, 5]})},
                    references={'1935': {'eggs': {}}, '2008': {'eggs': {}}})
        d = dict(start=1914, end=2024, years=[1914], count=7, items={'eggs': dict(prices={'1914': 1})},
                 tables={'scanner': scanner, 'yearbook': book}, recentStart=periods[0], recentEnd=periods[-1])

        def changed(**fields):
            return dict(d, tables=dict(d['tables'], scanner=dict(scanner, **fields)))

        blank = deepcopy(d)
        blank['tables']['scanner']['regions']['North']['values']['milk'][0] = None
        duplicate = deepcopy(d)
        duplicate['tables']['scanner']['regions']['North']['vectors']['milk'] = 'v102'
        self.check('pantryprices/data/edition.json', d, blank, duplicate,
                   changed(archive='https://example.org/18100002-eng.zip'), dict(d, count=6),
                   changed(regions={'Canada': dict(region, periods=periods[::-1]), 'North': late}),
                   dict(d, tables=dict(d['tables'], yearbook=dict(book, references={'1935': {'eggs': {}}}))))

    def test_coffee_uses_same_month_exchange_rate_and_keeps_local_suppression(self):
        a = dict(month='2024-12', usd=3, fx=1.5, cad=4.5, bc=5)
        b = dict(month='2025-01', usd=4, fx=1.25, cad=5, bc=None)
        last = dict(usd='2025-02', fx='2025-01', bc='2024-12')
        d = dict(regions=[dict(key='bc', vector='v101')], rows=[a, b], start=a['month'], end=b['month'],
                 latestBySource=last, sources=[dict(url='https://example.org/' + s, sha256=s*64) for s in 'abc'])
        self.check('pantryprices/data/coffee.json', d, dict(d, rows=[a, dict(b, cad=6)]),
                   dict(d, rows=[a, dict(b, bc=7)]), dict(d, rows=[a, dict(b, month='2025-02')]),
                   dict(d, latestBySource=dict(last, bc='2025-01')))

    def test_international_prices_allow_missing_cells_and_check_uk_series_break(self):
        eggs = dict(usCode='APU0000708111', ukCode='J428', ukBefore='CZNU', change='2022-02',
                    us=[None, 2], uk=[50, 55], usSize=12, ukSize=12, caSize=12)
        d = dict(start='2022-01', end='2022-02', months=['2022-01', '2022-02'], products=dict(eggs=eggs),
                 sources={k: dict(sha256='a'*64) for k in ('bls-food', 'bls-series', 'mm23.csv')})
        self.check('pantryprices/data/international.json', d, dict(d, products=dict(eggs=dict(eggs, uk=[55]))),
                   dict(d, products=dict(eggs=dict(eggs, change='2022-01'))),
                   dict(d, products=dict(eggs=eggs, other=eggs)))

    def test_shops_can_share_a_page_but_the_scan_must_match_the_edition(self):
        row = dict(city='Halifax', edition='1899', name='Smith', address='123 Main', trade='Baker',
                   source='https://example.org/book.pdf#page=11', page='PDF page 11')
        other = dict(row, name='Charles')
        d = dict(rows=[row, other], count=2)
        self.check('shopfrontdiary/data/edition.json', d, dict(d, rows=[row, dict(other, page='PDF page 12')]),
                   dict(d, rows=[row, dict(other, edition='1901')]), dict(d, rows=[row, row]))

    def test_dispatch_reconciles_district_rows_separately_from_printed_rates(self):
        values = {k: {'Calls': [i, i+1]} for i, k in enumerate(('Combined', 'HRP', 'RCMP'))}
        districts = {k: {'North': [4, 5, 1, 10]} for k in ('HRP', 'RCMP')}
        rates = {k: {'North': dict(count=9, population=2000, rate='4.5')} for k in districts}
        r = dict(id='2026-H1', values=values, districts=districts, rates={'rows': rates},
                 detail_pages={k: {'Service': 4} for k in values})
        d = dict(reports=[r], groups={'Service': ['Calls']}, calls=values, districts=districts, count=2)
        broken = deepcopy(d)
        broken['reports'][0]['rates']['rows']['HRP']['North']['rate'] = '5.0'
        wrong_total = deepcopy(d)
        wrong_total['reports'][0]['districts']['HRP']['North'][3] = 11
        self.check('dispatchledger/data/edition.json', d, broken, wrong_total, dict(d, count=3),
                   dict(d, calls=dict(values, HRP={'Calls': [1, 4]})), dict(d, reports=[r, r]))

    def test_partial_post_office_dates_preserve_unknown_first_name(self):
        office = dict(id='post', closed='1937', names=[{'name': 'A', 'from': None},
                      {'name': 'B', 'from': '1937-06-05'}, {'name': 'C', 'from': '1937-06'}])
        doc = dict(offices=[office], count=1)
        self.check('postmarkplaces/data/edition.json', doc, dict(doc, offices=[dict(office, closed='1937-05')]),
                   dict(doc, offices=[dict(office, closed='1937-02-29')]), dict(doc, offices=[office, office], count=2))

    def test_solar_data_require_all_baseline_months_and_station_column_pairs(self):
        rows = [[f'{year}-{m:02d}', 2.4, 3.5] for year in range(2001, 2021) for m in range(1, 13)]
        url = ('https://example.org/?parameters=ALLSKY_SFC_SW_DWN,CLRSKY_SFC_SW_DWN'
               '&latitude=45&longitude=-63&start=2001&end=2021')
        site = dict(slug='a', latitude=45, longitude=-63, url=url)
        d = dict(rows=rows, sources={'A': site}, count=240, columns=['month', 'a_all', 'a_clear'],
                 start='2001-01-01', end='2020-12-31', retrieved='2021-01-05')
        self.check('sunledger/data/solar.json', d, dict(d, sources={'A': dict(site, longitude=63)}),
                   dict(d, columns=['month', 'a_clear', 'a_all']), dict(d, rows=[rows[1], *rows[1:]]),
                   dict(d, rows=rows[1:], start='2001-02-01', count=239))

    def test_planets_require_two_papers_each(self):
        d = dict(latest_row_update='2026-12-01', retrieved='2026-12-05', planets=5, count=10, source_rows=11)
        self.check('planetpapers/data/index.json', d, dict(d, planets=6), dict(d, count=12))

    def test_flyby_survey_counts_encounters_instead_of_unique_objects(self):
        a = dict(name='A', spkid='1', low=0.0001, high=0.0003, distance=0.0002, speed=1,
                 passTime='2026-12-05T00:01', cad='https://example.org/?body=Earth&des=A'
                 '&date-min=2026-12-05&date-max=2026-12-07', orbit='https://example.org/?sstr=A')
        b = dict(a, passTime='2026-12-06T00:01', distance=0.0003)
        d = dict(survey='https://example.org/?date-min=2000-01-01&date-max=2026-12-07T23:59:59&body=Earth&dist-max=0.0002',
                 limitAU=0.0002, through='2026-12-07', retrieved='2026-12-08', rows=[a, b], count=2, surveyCount=1)
        self.check('flybyfiles/data/edition.json', d, dict(d, surveyCount=2), dict(d, rows=[a, a]),
                   dict(d, rows=[dict(a, high=0.0001), b]), dict(d, rows=[a, dict(b, name='B')]))

    def test_payment_keys_keep_leading_zeros_and_allow_the_same_label(self):
        d = dict(start='2025-12', through='2026-01', months=['2025-12', '2026-01'], row_count=3,
                 programs={'001-0000001234': 'Pension', '002-0000001234': 'Pension'}, program_count=2,
                 source_sha256='f'*64)
        self.check('paperchequetrail/data/index.json', d, dict(d, months=['2025-12', '2026-02']),
                   dict(d, programs={'1-0000001234': 'Pension', '002-0000001234': 'Pension'}), dict(d, row_count=5))

    def test_flight_completion_window_does_not_limit_departure_date(self):
        d = dict(start='2024-01-01', end='2026-01-01', latestCompletion='2025-12-30', latestFlight='2023-11-11',
                 retrieved='2026-02-01', decisions=2, orders=5, multiple=2, groups=3, sha256='a'*64)
        self.check('sameflight/status.json', d, dict(d, multiple=3), dict(d, latestFlight='2025-12-31'),
                   dict(d, decisions=6))

    def test_ancillary_boundary_date_cannot_replace_an_inventory_date(self):
        d = dict(count=7, fountains=4, washrooms=3, unknown=2, latest='2026-11-15', retrieved='2026-11-20',
                 dates=dict(boundary='2026-11-20', fountains='2025-01-01', washrooms='2026-11-15'))
        self.check('lastrefill/status.json', d, dict(d, unknown=5), dict(d, latest=d['dates']['boundary']),
                   dict(d, count=9))

    def test_meter_zones_and_drive_model_quarter_bounds(self):
        m = dict(zones=3, count=5, sourceCount=7, latest='2026-11-01', retrieved='2026-11-03')
        self.check('metermath/status.json', m, dict(m, zones=6), dict(m, sourceCount=4))
        d = dict(start='2025-10-01', end='2026-03-31', retrieved='2026-08-01', models=5, quarters=2, rows=9)
        self.check('drivecohort/data/status.json', d, dict(d, end='2026-03-30'), dict(d, quarters=3), dict(d, rows=11))

    def test_fossil_companion_matches_reference_ids_and_geological_ages(self):
        verify = COMPANIONS['fossilneighbours/data/index.json'][2]
        status = dict(collections=2, count=2, papers=2)
        focal = dict(id=12, ref=5, old=300, young=290, env='a', formation='Joggins',
                     peers=dict(age=[13], environment=[13]))
        peer = dict(id=13, ref=6, old=301, young=295, env='a', formation='Other')
        row = dict(id=101, col=12, ref=5)
        other = dict(id=102, col=13, ref=6)
        doc = dict(collections=[focal, peer], occurrences=[row, other], presets={'Joggins': [12]},
                   references={'5': {}, '6': {}})
        self.assertTrue(verify(status, doc))
        self.assertFalse(verify(status, dict(doc, references={'5': {}, '7': {}})))
        self.assertFalse(verify(status, dict(doc, occurrences=[row, dict(other, col=14)])))
        self.assertFalse(verify(status, dict(doc, collections=[focal, dict(peer, env='b')])))
        self.assertFalse(verify(status, dict(doc, collections=[focal, dict(peer, young=300)])))
        with self.assertRaises(ValueError):
            verify(status, dict(doc, occurrences=[row, row]))

    def test_drive_companion_calculates_failure_rate_and_allows_repeat_models_across_quarters(self):
        verify = COMPANIONS['drivecohort/data/status.json'][2]
        status = dict(start='2025-10-01', end='2026-03-31', retrieved='2026-06-01', rows=2, models=1, quarters=2)
        row = dict(model='M', days=3650, failures=1, drives=45, afr=10.0, tb=16)
        a = dict(id='2025-Q4', start=status['start'], end='2025-12-31', rows=[row])
        b = dict(id='2026-Q1', start='2026-01-01', end=status['end'], rows=[row])
        doc = dict(quarters=[a, b], status=status)
        self.assertTrue(verify(status, doc))
        for wrong in [dict(b, id='2026-Q2'), dict(b, rows=[dict(row, model='Other')]),
                      dict(b, rows=[dict(row, afr=9.98)]), dict(b, rows=[dict(row, failures=0)])]:
            self.assertFalse(verify(status, dict(doc, quarters=[a, wrong])))
        self.assertFalse(verify(dict(status, retrieved='2026-06-02'), doc))

    def test_ferry_companion_reconstructs_boardings_and_possible_days_in_leap_february(self):
        verify = COMPANIONS['ferrycountss/data/status.json'][2]
        routes = dict.fromkeys(('FerryDH', 'FerryHD', 'FerryWH', 'FerryHW'))
        status = dict(routes=routes, records=30, missing=1, boardings=1000, sourceLatest='2024-03-10',
                      start='2023-03-01', end='2024-02-29', retrieved='2024-03-12')
        rows = [[route, '2024-02', 3, 7, 250, 5] for route in routes]
        self.assertTrue(verify(status, rows))
        for index, wrong in [(1, '2024-03'), (2, 4), (3, 24), (4, 249), (5, 6)]:
            broken = deepcopy(rows)
            broken[0][index] = wrong
            self.assertFalse(verify(status, broken))
        with self.assertRaises(ValueError):
            verify(status, [rows[0], *rows[:-1]])
