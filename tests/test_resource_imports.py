"""Published-data checks. Simulate damage without relying on saved production files."""
from pathlib import Path
from datetime import date, timedelta
import hashlib
import json
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
from resource_imports import CHECKS, COMPANIONS, phac_weeks


STAMP = '2026-12-15T09:00:00Z'
HASH = 'a' * 64


class ResourceImports(unittest.TestCase):
    def check(self, tool, status, expected=True, table=None):
        paths = COMPANIONS if table is not None else CHECKS
        fn, = (spec[-1] for path, spec in paths.items() if path.split('/')[0] == tool)
        try:
            actual = fn(status) if table is None else fn(status, table)
        except (AttributeError, IndexError, KeyError, TypeError, ValueError, OverflowError):
            actual = False
        self.assertEqual(actual, expected, tool)

    def test_missing_history_and_repeated_file(self):
        cases = {
            'ballothistory': [f'BC {y}' for y in [2005, 2009, 2013, 2017, 2020, 2024]]
                             + [f'Federal {y}' for y in [2015, 2019, 2021, 2025]] + ['Ontario 2025'],
            'billclock': [f'{p}-{q}' for p, last in enumerate([3, 1, 2, 3, 2, 1, 2, 1, 1], 37)
                          for q in range(1, last + 1)],
            'saraatlas': ['Endangered', 'Extirpated', 'Special Concern', 'Threatened'],
        }
        for tool, labels in cases.items():
            groups = [dict(label=name, file=f'group-{i}.json', count=i) for i, name in enumerate(labels, 1)]
            d = dict(groups=groups, count=sum(r['count'] for r in groups))
            self.check(tool, d)
            self.check(tool, dict(d, count=d['count'] - 1), False)
            groups[-1]['file'] = groups[0]['file']
            self.check(tool, d, False)
            self.check(tool, dict(groups=groups[:-1], count=d['count'] - groups[-1]['count']), False)

    def test_shortage_report_column_shift_and_last_block(self):
        fields = ('kind id din brand ingredient strength form maker status reported updated '
                  'anticipated start estimate end planned stopped tier3').split()
        d = dict(checked_at=STAMP, edition='2026-12-01', sha256=HASH, fields=fields, count=3201,
                 source='https://sorc.ca/data/snapshots/2026-12-01-aaaaaaaaaaaa.json.gz',
                 parts=['reports-' + c * 16 + '.json.gz' for c in 'ab'])
        self.check('shortagediary', d)
        self.check('shortagediary', dict(d, parts=d['parts'][:1]), False)
        self.check('shortagediary', dict(d, parts=d['parts'][:1] * 2), False)
        fields[1:3] = ['din', 'id']
        self.check('shortagediary', d, False)

    def test_seasons_distinguish_completed_from_provisional_and_replay_changes(self):
        viruses = dict(flu='Flu', rsv='RSV', sarscov2='COVID-19')
        def season(label, weeks, released):
            values = {area: {v: [[1, 2] for _ in weeks] for v in viruses} for area in ['Canada', 'Alberta']}
            return dict(label=label, weeks=weeks, released=released, values=values, partial=released is None)
        full = season('2025-26', phac_weeks(2025), '2026-10-02')
        full['values']['Alberta']['flu'][0] = None
        full['values']['Alberta']['rsv'][0] = [None, 2]
        now = season('2026-27', [[35, '2026-09-05']], None)
        first = [['2026-09-05', a, v, [1, 2]] for a in now['values'] for v in viruses]
        first[0][-1] = [0, 2]
        revised = ['2026-09-05', 'Canada', 'flu', [1, 2]]
        entries = [dict(checked='2026-09-10T00:00:00Z', through='2026-09-05', rows=first),
                   dict(checked=STAMP, through='2026-09-05', rows=[revised])]
        d = dict(count=53, areas=['Canada', 'Alberta'], viruses=viruses, source_edition=full['released'],
                 checked_at=STAMP, seasons=[full], current=now, revisions={'2026-27': entries})
        names = ['Influenza A', 'Influenza B', 'RSV', 'COVID-19']
        weeks = {(date(2024, 8, 10) + timedelta(weeks=i)).isoformat(): dict.fromkeys(names, 0.0)
                 for i in range(122)}
        fingerprint = hashlib.sha256(json.dumps(weeks, sort_keys=True, separators=(',', ':')).encode()).hexdigest()
        h = d['hospital'] = dict(through='2026-12-05', checked=STAMP, released='2026-12-11',
                                 sites=dict.fromkeys(names, 60), count=122, weeks=weeks, digest=fingerprint,
                                 page='https://health-infobase.canada.ca/cnisp/viral-respiratory-infections.html',
                                 url='https://health-infobase.canada.ca/api/cnisp-vri/query?q=fixture')
        self.check('respiratoryseasons', d)
        for damage in [dict(count=121), dict(stale=True), dict(through='2026-12-06'),
                       dict(released='2026-12-04'), dict(digest='b' * 64), dict(sites={})]:
            self.check('respiratoryseasons', dict(d, hospital={**h, **damage}), False)
        weeks['2026-12-05']['RSV'] = None
        self.check('respiratoryseasons', d, False)
        weeks['2026-12-05']['RSV'] = 0.0
        self.check('respiratoryseasons', dict(d, count=54), False)
        self.check('respiratoryseasons', dict(d, current=None), True)
        revised[-1] = [0, 2]
        self.check('respiratoryseasons', d, False)
        revised[-1] = [1, 2]
        full['values']['Alberta']['rsv'][0] = [3, 2]
        self.check('respiratoryseasons', d, False)
        full['values']['Alberta']['rsv'][0] = [0, 2]
        full['weeks'][3][1] = full['weeks'][2][1]
        self.check('respiratoryseasons', d, False)

    def test_area_time_panels(self):
        month = dict(areas=3, periods=2, count=6, label='September 2026', latest='2026-09')
        quarter = dict(areas=2, periods=2, count=4, label='2026 Q3', latest='2026-07')
        d = dict(count=10, groups=dict(monthly=month, quarterly=quarter))
        self.check('vacancywindow', d)
        quarter['latest'] = '2026-08'
        self.check('vacancywindow', d, False)
        quarter['latest'] = '2026-07'
        quarter['areas'] = 1
        self.check('vacancywindow', d, False)
        history = dict(month, latest='2026-09-06')
        d = dict(count=9, groups=dict(history=history, characteristics=dict(history, periods=1, count=3)))
        self.check('eidesk', d)
        history['latest'] = '2026-08-02'
        self.check('eidesk', d, False)

    def test_vote_capacity(self):
        d = dict(checked_at=STAMP, sessions=['45-1'], latest_vote_date='2026-12-01', vote_count=2,
                 participant_entries=5, unique_members=3)
        self.check('voterecord', d)
        for n in [2, 7]:
            self.check('voterecord', dict(d, participant_entries=n), False)

    def test_directory_only_and_closed_locations(self):
        ns = dict(directory_rows=3, explicitly_closed=1, closed_source_ids=['11'], mobile_listings=1)
        city = dict(gis_rows=3, both_sources=2, directory_only=['D', 'E'], gis_only=['C'])
        d = dict(location_count=9, source_counts={'calgary': 4, 'manitoba': 3, 'nova-scotia': 2},
                 coverage={'calgary': city, 'manitoba': dict(active_rows=3), 'nova-scotia': ns},
                 manual={'bc': dict(location_count=2)}, searchable_count=11)
        self.check('depotfinder', d)
        self.check('depotfinder', dict(d, searchable_count=12), False)
        city['directory_only'] = ['D', 'D']
        self.check('depotfinder', d, False)
        city['directory_only'] = ['D', 'E']
        ns['closed_source_ids'] = []
        self.check('depotfinder', d, False)

    def test_program_edition_swapped_files(self):
        rows = [dict(id=x, file=f'programs-{x}.json', count=6, organizations=3, sha256=HASH)
                for x in ['2025-07', '2023-11']]
        d = dict(latest='2025-07', editions=rows, program_count=6)
        self.check('programshelf', d)
        self.check('programshelf', dict(d, latest='2023-11'), False)
        rows[1]['file'] = rows[0]['file']
        self.check('programshelf', d, False)

    def test_tender_file_refreshed_without_new_content(self):
        d = dict(csv_sha256=HASH, notice_count=2, checked_at=STAMP, previous_source_modified_at=None,
                 source_modified_at=STAMP, edition_modified_at='2026-12-12T00:00:00Z',
                 changes_observed_at='2026-12-13T00:00:00Z')
        self.check('bidwindow', d)
        self.check('bidwindow', dict(d, previous_source_modified_at=STAMP), False)

    def test_building_address_scope(self):
        d = {k: dict(source_rows=3, buildings=1, source_updated_at=STAMP, checked_at=STAMP)
             for k in ('vancouver', 'halifax', 'montreal', 'toronto')}
        d['vancouver']['buildings'] = 3
        self.check('buildingreport', d)
        d['halifax']['buildings'] = 4
        self.check('buildingreport', d, False)

    def test_pipeline_id_binds_row_counts_and_source_scope(self):
        rows = [dict(id='k', url='a', sha256=HASH, rowCount=6, firstMonth='2024-06', lastMonth='2024-08')]
        key = hashlib.sha256(json.dumps(rows, sort_keys=True).encode()).hexdigest()[:24]
        c = dict(id=key, capturedAt=STAMP, file=f'captures/{key}.json.gz', sources=rows, rowCount=6)
        d = dict(checkedAt=STAMP, captures=[c])
        self.check('pipepulse', d)
        self.check('pipepulse', dict(d, captures=[c, c]), False)
        rows[0]['firstMonth'] = '2023-06'
        self.check('pipepulse', d, False)

    def test_fsa_across_two_provinces(self):
        d = dict(latest_reference_tax_year=2024, latest_benefit_year='2025–2026', edition_count=2,
                 latest_fsa_count=3, latest_province_fsa_rows=4, latest_pdf_checked_at=STAMP, checked_at=STAMP)
        self.check('fsaprofile', d)
        self.check('fsaprofile', dict(d, latest_reference_tax_year=2025), False)

    def test_five_year_window_crosses_feb_29(self):
        d = dict(start='2019-02-28', end='2024-02-29', checked_at='2024-02-29T00:00:00Z', id='20240229T000000Z',
                 workbook_first_date='2019-02-27', workbook_last_date='2023-05-01', workbook_rows=4,
                 records=3, records_sha256=HASH, workbook_sha256=HASH, file='records-' + HASH + '.json')
        self.check('enforcementledger', d)
        self.check('enforcementledger', dict(d, records=4), False)
        self.check('enforcementledger', dict(d, start='2019-03-01'), False)

    def test_tariff_chapter_row_and_url_ownership(self):
        chapters = {f'{n:02}': dict(url=f'https://example.test/ch{n:02}-eng.html', row_count=10)
                    for n in range(1, 100) if n != 77}
        d = dict(chapters=chapters, chapter_count=98, row_count=980, item_count=400, suffix_count=430,
                 verified_examples=['6401.10.11.00'], workbook_sha256=HASH, treatments=['MFN'])
        self.check('dutycheck', d)
        self.check('dutycheck', dict(d, row_count=979), False)
        chapters['01']['url'] = chapters['02']['url']
        self.check('dutycheck', d, False)

    def test_herring_catalogue_year(self):
        d = dict(source='https://example.test/Pacific_herring_spawn_index_data_2026_EN.csv', edition=2026,
                 first_season=1951, last_season=2026, locations=3, records=17, sha256=HASH)
        self.check('herringshore', d)
        self.check('herringshore', dict(d, last_season=2025), False)

    def test_grain_sparse_station_year_and_duplicate_crop_slot(self):
        d = dict(provinces=['AB', 'MB'], stations=2, first_year='2023-2024', last_year='2024-2025',
                 edition='2024-2025', years=2, records=3, crops=2, sha256=HASH)
        pairs = [0, 250, 1, 0]
        table = dict(years=['2023-2024', '2024-2025'], crops=['Barley', 'Peas'],
                     stations=[dict(name='Town', province='AB', years=[pairs, None]),
                               dict(name='Town', province='MB', years=[None, [1, 234]])])
        self.check('prairiegrain', d, table=table)
        pairs[2] = 0
        self.check('prairiegrain', d, False, table)
        pairs[2] = 2
        self.check('prairiegrain', d, False, table)
        pairs[2] = 1
        pairs.pop()
        self.check('prairiegrain', d, False, table)

    def test_pet_rank_rules_change_in_2020(self):
        d = dict(checked_at=STAMP, source_refresh='2026-01-02', count=12)
        t = {f'{y}-{animal}': dict(kind='historical' if y < 2020 else 'published',
                                  rows=[['MAX', 5, 1], ['TY', 5, 1 if y < 2020 else 2], ['JAY', 2, 3]])
             for y in [2019, 2020] for animal in ['cat', 'dog']}
        self.check('petnamewaves', d, table=t)
        t['2019-cat']['rows'][1][2] = 2
        self.check('petnamewaves', d, False, t)
        t['2019-cat']['rows'][1][2] = 1
        t['2020-dog']['rows'][1][2] = 1
        self.check('petnamewaves', d, False, t)

    def test_trawl_dictionary_can_include_unused_species(self):
        d = dict(start='2022-01-10', through='2023-02-12', retrieved='2025-01-01', years=2,
                 records=4, catches=5, observed_taxa=2, sha256=HASH)
        table = dict(years=[2022, 2023], taxa={'10': ['Cod', None], '11': ['Haddock', None], '12': ['Eel', None]},
                     defaultCode=10, observed=['10', '11'], shortcuts={'10': 'Cod'})
        self.check('trawldeck', d, table=table)
        self.check('trawldeck', d, False, dict(table, observed=['10', '20']))
        self.check('trawldeck', d, False, dict(table, years=[2021, 2023]))

    def test_food_banks_share_a_locality_but_never_an_id(self):
        d = dict(count=2, localities=1, checked_at=STAMP, oldest_record_date='2025-01-01',
                 latest_record_date='2026-01-01')
        table = dict(checked_at=STAMP, records=[dict(city='City', name='A', id='2', updated='2025-01-01'),
                                               dict(city='City', name='B', id='3', updated='2026-01-01')])
        self.check('foodaccessatlas', d, table=table)
        self.check('foodaccessatlas', dict(d, localities=2), False, table)
        table['records'][1]['id'] = '2'
        self.check('foodaccessatlas', d, False, table)

    def test_dose_suppression_and_station_join(self):
        d = dict(count=2, first='2025-01', last='2025-02', stations=1)
        station = dict(name='Jardin Est', system='Québec', months={
            '2025-01': ['x', '-', None, 0], '2025-02': [5, 11, 3, None]})
        table = dict(sources={'2025': dict(sha256=HASH, url='a')}, stations={'quebec-jardin-est': station})
        self.check('backgrounddose', d, table=table)
        self.check('backgrounddose', d, False, dict(table, stations={'jardin-est': station}))
        station['months']['2025-02'][0] = False
        self.check('backgrounddose', d, False, table)
        station['months']['2025-02'] = [1, 2, 3]
        self.check('backgrounddose', d, False, table)

    def test_member_credits_and_fiscal_boundary(self):
        d = dict(count=3, quarters=2, latest_period_end='2025-06-30')
        member = ['Name', 'North', 'A', 0, 1, -1, 3]
        table = dict(categories=['Salaries', 'Travel', 'Hospitality', 'Contracts'], reports=[
            dict(id='2025-q4', start='2025-01-01', end='2025-03-31', rows=[member]),
            dict(id='2026-q1', start='2025-04-01', end='2025-06-30',
                 rows=[member, ['Name', 'South', 'B', 1, 2, 3, 4]])])
        self.check('memberledger', d, table=table)
        table['reports'][1]['id'] = '2025-q1'
        self.check('memberledger', d, False, table)
        table['reports'][1]['id'] = '2026-q1'
        table['reports'][1]['rows'][1][1] = 'North'
        self.check('memberledger', d, False, table)

    def test_burst_component_counts_do_not_equal_event_counts(self):
        d = dict(source_release='20251231', bursts=3)
        table = dict(version='20251231', counts=dict(rows=7, bursts=3, repeat_rows=5, repeating_sources=1),
                     events=[dict(id='A', components=2, source='R'), dict(id='B', components=3, source='R'),
                             dict(id='C', components=2, source=None)])
        self.check('burstboard', d, table=table)
        table['counts']['repeat_rows'] = 2
        self.check('burstboard', d, False, table)
        table['counts']['repeat_rows'] = 5
        table['events'][2]['id'] = 'B'
        self.check('burstboard', d, False, table)

    def test_view_geometry_requires_closed_distinct_points_inside_the_city(self):
        d = dict(retrieved='2026-12-08')
        ring = [[-75, 45], [-74, 45], [-75, 46], [-75, 45]]
        cities = {k: dict(default='A', bounds=[-76, 44, -73, 47], records=[dict(id='A', rings=[ring])])
                  for k in ['vancouver', 'ottawa', 'halifax']}
        table = dict(d, cities=cities)
        self.check('sightlines', d, table=table)
        ring[1] = [45, -74]
        self.check('sightlines', d, False, table)
        ring[1] = ring[0]
        self.check('sightlines', d, False, table)
