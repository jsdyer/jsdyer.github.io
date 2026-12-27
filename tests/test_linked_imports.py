"""Small editions with stable totals but corrupted links, clocks or groupings."""
from copy import deepcopy
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
from linked_imports import COMPANIONS


DAY = '2026-12-12'
STAMP = DAY + 'T12:00:00Z'


class LinkedChecks(unittest.TestCase):
    def verify(self, path, status, rows, *broken):
        validate = COMPANIONS[path][2]
        self.assertTrue(validate(status, rows))
        for i, (summary, altered) in enumerate(broken):
            with self.subTest(path=path, change=i):
                try:
                    ok = validate(summary, altered)
                except (KeyError, ValueError, TypeError):
                    ok = False
                self.assertFalse(ok)

    def test_cipo_accepts_reordered_rows_but_not_mixed_workbooks(self):
        book = 'https://ised-isde.canada.ca/Weekly_Pre_Grant_Completed_' + DAY + '.xlsx'
        status = dict(source=book, date=DAY, count=2, retrieved_at=STAMP, sha256='a' * 64)
        row = ['1234567', 'Patent', 'Applicant', 'IPC', DAY, 2, '']
        other = ['1234568', '', '', '', '', 1, '']
        doc = dict(workbook=book, updated=DAY, count=2, retrieved_at=STAMP, sha256='a' * 64,
                   rows=[row, other])
        self.verify('patentattic/manifest.json', status, doc,
                    (dict(status, sha256='b' * 64), doc),
                    (status, dict(doc, rows=[row, [row[0], *other[1:]]])),
                    (status, dict(doc, rows=[row, [*other[:5], 2, '']])))

    def test_light_requires_known_section_and_complete_cycle(self):
        light = dict(id='nl-1', section='nl1', name='Signal', lat=47., lon=-55.,
                     period=5., durations=[1.5, 3.5])
        d = dict(retrieved=DAY, sections={'nl1': {}}, lights=[light])
        s = dict(retrieved=DAY, sections=1, lights=1)
        self.verify('lightkeeper/data-status.json', s, d,
                    (s, dict(d, sections={'nl2': {}})),
                    (s, dict(d, lights=[dict(light, durations=[1.5, 2.5])])),
                    (s, dict(d, lights=[dict(light, lat=-55., lon=47.)])))

    def test_federal_record_can_keep_id_when_original_name_is_reassigned(self):
        row = dict(name='Example', listed_url='https://github.com/gov/old',
                   current_url='https://github.com/gov/new', provider_id=123, archived=False,
                   previous_urls=['https://github.com/gov/old'], status='public',
                   listing_state='different_id', last_public=STAMP)
        rows = [dict(row, department=dep) for dep in ('eccc', 'ssc-spc', 'statcan', 'tbs-sct', 'tc')]
        rows[-1].update(status='unavailable', last_public='2026-12-10T12:00:00Z')
        d = dict(records=rows, checked_at=STAMP)
        s = dict(checked_at=STAMP, count=5)
        self.verify('lostcode/data/federal-status.json', s, d,
                    (s, dict(d, records=rows[:-1] + [rows[0]])),
                    (s, dict(d, records=rows[:-1] + [dict(rows[-1], status='public')])),
                    (s, dict(d, records=rows[:-1] + [dict(rows[-1], provider_id=None)])))

    def test_opening_count_is_reconciled_for_each_area_in_each_county(self):
        site = dict(area='Mill', count=2, types={'shaft': 2}, ratings={'low': 2},
                    commodities={'coal': 1, 'iron': 1})
        s = dict(count=4, checked_at=DAY, edition='Version 10')
        d = dict(s, counties={'A': [site], 'B': [site]})
        # Provincial and county opening totals remain identical after the swap.
        self.verify('coalbelow/data/openings-status.json', s, d,
                    (s, dict(d, counties={'A': [dict(site, ratings={'low': 3})],
                                          'B': [dict(site, ratings={'low': 1})]})),
                    (dict(s, edition='Version 11'), d))

    def test_menu_allows_unknown_close_and_after_midnight(self):
        shop = dict(id='id', name='Name', checked=DAY, menu='https://example.org/menu',
                    prices=dict(entry=900, medium=1190, large=1320), sauces=[],
                    week=[None, [990, None], [960, 1560]] + [None] * 4)
        s = dict(count=1, verified=DAY)
        self.verify('donairafterdark/data/status.json', s, [shop],
                    (s, [dict(shop, prices=dict(shop['prices'], entry=9.99))]),
                    (s, [dict(shop, week=[[960, 120]] + [None] * 6)]),
                    (s, [dict(shop, checked='2026-11-19')]))

    def test_all_crossing_stages_require_matching_source_ids_and_layers(self):
        def source(layer):
            return f'https://delivery.maps.gov.bc.ca/MapServer/{layer}/query?where=STREAM_CROSSING_ID%3D1474'
        stages = {k: dict(date=DAY, source=source(i)) for k, i in
                  [('design', 11), ('assessment', 15), ('habitat', 3), ('completion', 1)]}
        stages['design']['CROSSING_FIX_DESC'] = 'Open bottom'
        stages['assessment']['BARRIER_RESULT_DESCRIPTION'] = 'Barrier'
        stages['completion'].update(REMEDIATION_COST=1500, STREAM_NAME='River')
        stages['habitat']['HABCONF_VERIFIED_HABITAT_LEN'] = 100
        s = dict(crossing_retrieved=DAY)
        d = dict(retrieved=DAY, id=1474, stages=stages)
        mixed = deepcopy(d)
        mixed['stages']['assessment']['source'] = source(15).replace('1474', '1475')
        self.verify('hiddenwater/data/status.json', s, d, (s, mixed),
                    (s, dict(d, stages=dict(stages, design=stages['completion']))))

    def test_seabus_gtfs_actual_calendar_days_and_overnight_sailings(self):
        s = dict(start=DAY, end=DAY, version='edition', retrieved=DAY)
        trips = [[1438, 1450, 'Waterfront'], [1460, 1472, 'Lonsdale Quay']]
        d = dict(s, calendar={DAY: ['1']}, events={'1': trips})
        self.verify('ferrycountss/seabusclock/data/status.json', s, d,
                    (s, dict(d, calendar={DAY: ['2']})),
                    (s, dict(d, calendar={'2026-12-13': ['1']})),
                    (s, dict(d, events={'1': [[1438, 10, 'Waterfront'], trips[1]]})),
                    (s, dict(d, events={'1': [trips[0]]})))

    def test_transfers_follow_label_indices_and_require_valid_directions(self):
        s = dict(start=DAY, end=DAY, version='edition', retrieved=DAY)
        labels = [[hub, '555', 'Destination', 'Bay 1', role]
                  for hub in ('Carvolth', 'Lougheed') for role in ('in', 'out')]
        group = {str(i): [550, 570] for i in range(4)}
        d = dict(s, labels=labels, calendar={DAY: ['1']}, events={'1': group})
        s['routes'] = 1
        self.verify('transferwindow/data/status.json', s, d,
                    (s, dict(d, events={'1': {**group, '4': [535]}})),
                    (s, dict(d, events={'1': {**group, '0': [570, 550]}})),
                    (s, dict(d, labels=labels[:-1] + [labels[0]])))

    def profile(self, source, entries, n):
        s = dict(start='2025', end='2025', edition='2025', retrieved=DAY, records=n)
        d = dict(retrieved=DAY, edition=2025, years=[2025], entries={'2025|Fall|MF': entries},
                 source=f'https://www.translink.ca/tspr2025_{source}_example.csv')
        return s, d

    def test_seabus_null_is_a_reported_hour(self):
        hours = {'Southbound': {'5': 10}, 'Northbound': {'6': None}}
        s, d = self.profile('seabus', hours, 2)
        self.verify('ferrycountss/seabusclock/data/seabus-status.json', s, d, (dict(s, records=1), d),
                    (s, dict(d, entries={'2025|Fall|MF': {'Southbound': {'5': 10, '6': None}}})),
                    (s, dict(d, entries={'2024|Fall|MF': hours})))

    def test_route_mirror_null_slot_is_ambiguous(self):
        s, d = self.profile('bus_peakload', {'555': {'WEST': [None, None], 'EAST': [0, 10]}}, 3)
        d.update(annual={'2025': {'555': [100, None]}},
                 annual_source='https://www.translink.ca/tspr2025_bus_yearline.csv')
        path = 'routemirror/data/loads-status.json'
        self.verify(path, s, d, (dict(s, records=2), d), (dict(s, records=5), d),
                    (s, dict(d, annual={'2024': d['annual']['2025']})))
        self.verify(path, dict(s, records=4), d)
