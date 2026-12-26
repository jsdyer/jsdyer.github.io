"""Adversarial changes that can leave the headline counts plausible."""
from datetime import datetime
from pathlib import Path
import sys
import unittest
from unittest.mock import patch
from zoneinfo import ZoneInfo

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import expansion_imports
import import_checks
import index_checks
import integrity_monitor
import verification_imports as v

ROOT = 'https://coolcode.ca/'
NOW = '2026-12-18T17:00:00Z'
STAMP = int(datetime.fromisoformat(NOW.replace('Z', '+00:00')).timestamp())


def book(agency):
    name, source = v.NETWORKS[agency]
    midnight = datetime(2026, 12, 18, tzinfo=ZoneInfo(name))
    start = int(midnight.timestamp())
    row = dict(agency=agency, timezone=name, source=source, sha256='f'*64,
               version='fall', checked=NOW, days=['2026-12-18'], bounds=[start, start+86400],
               routes={'1':'Downtown'}, stops={'A':['01', 'Depot', ['1']]}, snapshot=NOW,
               examples={'gps':['1', '0', 'A']}, coverage=dict(start=STAMP, end=STAMP, eligible=2, matched=1))
    if agency == 'halifax':
        row.update(sources=dict(trips='https://gtfs.halifax.ca/realtime/TripUpdate/TripUpdates.pb',
                                vehicles='https://gtfs.halifax.ca/realtime/Vehicle/VehiclePositions.pb'))
    if agency == 'laval':
        row['sources'] = {kind: dict(url='https://apps.stl.laval.qc.ca/googlefeedtempsreel/v2/' + name + '.pb',
                                     issued=NOW, captured=NOW, sha256='a'*64)
                          for kind, name in [('alerts', 'ServiceAlerts'), ('vehicles', 'VehiculePositions'),
                                             ('trips', 'TripUpdates')]}
    return row


class VerificationImports(unittest.TestCase):
    def test_registered_once_and_only_for_its_own_tool(self):
        for path, (target, title, verify) in v.COMPANIONS.items():
            tool = path.split('/')[0]
            self.assertEqual(index_checks.rule(tool, ROOT+path), (ROOT+target, title, verify))
            self.assertIsNone(index_checks.rule('elsewhere', ROOT+path))
        for path, check in v.CHECKS.items():
            self.assertEqual(import_checks.import_rule(path.split('/')[0], ROOT+path), check)

    def test_same_counts_but_changed_payloads_require_a_new_review(self):
        for path, pin, payload, change in (
            ('cardchronicle/data/sets.json', 'CARD_EDITION',
             dict(count=1, sets=[dict(code='ARN', baseSetSize=78)]),
             dict(sets=[dict(code='ARN', baseSetSize=92)])),
            ('priceatlas/mealreceipt/backup.json', 'MEAL_BACKUP',
             dict(count=1, prices=[4.18]), dict(prices=[4.81])),
        ):
            slug = path.split('/')[0]
            with patch.object(v, pin, v.fingerprint(payload)):
                reordered = dict(reversed(list(payload.items())))
                self.assertEqual(import_checks.check_import(slug, ROOT+path, reordered), [])
                self.assertTrue(import_checks.check_import(slug, ROOT+path, dict(payload, **change)))

    def test_camping_bins_reconcile_with_park_gear_and_days(self):
        tents = [10, 0, 0, 0, 10, 0, 0, 0, 0]
        rv = [5, 1, 1, 1, 0, 5, 0, 0, 0]
        total = [15, 0, 0, 1, 10, 5, 0, 0, 0]
        d = {'One': {'Tent/weekday': tents, 'Tent/all': tents, 'RV/weekend': rv, 'RV/all': rv,
                     'all/weekday': tents, 'all/weekend': rv, 'all/all': total}}
        status = dict(parks=['One'], count=15, sourceRows=16, years=[2023], quality=dict(
            includedByEquipment={'Tent':10, 'RV':5}, multiTentMarkedRV=1, excludedByReason=dict(
                notCampsite=1, unclassifiedEquipment=0, badDateOrNights=0, missingPark=0,
                createdAfterArrival=0, noOvernightStay=0)))
        self.assertTrue(v.camping(status, d))
        self.assertFalse(v.camping(dict(status, sourceRows=15), d))
        self.assertFalse(v.camping(dict(status, quality=dict(status['quality'], includedByEquipment={'Tent':5,'RV':10})), d))
        for key, bad in [('all/all', [15,0,0,0,10,5,0,0,0]), ('all/weekend',[5,0,1,1,1,4,0,0,0])]:
            self.assertFalse(v.camping(status, {'One': {**d['One'], key:bad}}))
        del d['One']['all/weekday']
        self.assertFalse(v.camping(status, d))

    def test_alberta_dictionary_order_and_complete_chunk_set(self):
        codes = ['Unspecified', 'Granite', 'Clay']
        files = {f'{i}.json.gz': f'{i:064x}' for i in range(45)}
        files['index.json.gz'] = 'a'*64
        d = dict(retrieved='2026-12-18', materials=codes, chunk=10000, sha256=files,
                 counts=dict(wells=450000, reports=450100, with_layers=420000, with_depth=400000,
                             published_rows=2599998, material_rows=2600000, invalid_bottoms=2))
        with patch.object(v, 'MATERIAL_CODES', v.fingerprint(codes)):
            self.assertTrue(v.alberta_wells(d))
            self.assertFalse(v.alberta_wells(dict(d, materials=list(reversed(codes)))))
            self.assertFalse(v.alberta_wells(dict(d, counts=dict(d['counts'], invalid_bottoms=0))))
            files['45.json.gz'] = files.pop('1.json.gz')
            self.assertFalse(v.alberta_wells(d))

    def test_same_well_number_is_valid_across_provinces_but_township_must_match(self):
        rows = [dict(province=p, place='A', id='007', layers=[[1, 3, 'Clay']]) for p in ('BC', 'NS', 'ON')]
        status = dict(count=3, intervals=3)
        on = dict(coverage=[dict(township='A', selected_ids=['007'])])
        self.assertTrue(v.well_logs(status, rows))
        self.assertTrue(v.ontario_logs(on, rows[::-1]))
        rows[-1]['place'] = 'B'
        self.assertFalse(v.ontario_logs(on, rows))
        rows[-1]['layers'][0][1] = 1
        self.assertFalse(v.well_logs(status, rows))

    def test_ns_fixed_comparison_preserves_nulls_and_distinct_counts(self):
        evidence = dict(traffic=101, operational=98, vehicles=None)
        with patch.object(v, 'NS_CROSSINGS', v.fingerprint(evidence)):
            data = dict(evidence, retrieved='2026-12-18')
            self.assertTrue(v.ns_crossings({}, data))
            self.assertFalse(v.ns_crossings({}, dict(data, vehicles=0)))
            self.assertFalse(v.ns_crossings({}, dict(data, operational=101)))

    def test_stop_route_and_flagged_gps_example_need_the_same_coverage(self):
        d = book('halifax')
        self.assertTrue(v.network(d, 'halifax'))
        self.assertFalse(v.network(dict(d, routes={'2':'Downtown'}), 'halifax'))
        self.assertFalse(v.network(dict(d, snapshot='2026-12-20T00:00:00Z'), 'halifax'))
        self.assertFalse(v.network(dict(d, examples={}), 'halifax'))
        self.assertFalse(v.network(dict(d, coverage=dict(d['coverage'], matched=3)), 'halifax'))
        self.assertFalse(v.network(dict(d, coverage=dict(d['coverage'], end=STAMP+60)), 'halifax'))
        # Quiet periods can have zero matches without a malformed observation.
        d['coverage']['matched'] = 0
        self.assertTrue(v.network(dict(d, examples={}), 'halifax'))

    def test_board_and_schedule_dates_must_match_the_public_indexes(self):
        a, b = book('translink'), book('laval')
        self.assertTrue(v.translink(dict(translink=NOW), a))
        self.assertFalse(v.translink(dict(translink='2026-12-19T17:00:00Z'), a))
        self.assertTrue(v.laval(dict(checked=NOW), b))
        self.assertFalse(v.laval(dict(checked='2026-12-19T17:00:00Z'), b))
        b['sources']['vehicles']['issued'] = '2026-12-18T16:00:00Z'
        self.assertFalse(v.laval(dict(checked=NOW), b))

    def test_old_visits_are_valid_after_a_quiet_sample_but_window_must_match(self):
        window = dict(start=STAMP, end=STAMP, eligible=0, matched=0)
        providers = [dict(name='TransLink · Metro Vancouver', gps=window), dict(name='Halifax', sample={})]
        status = dict(collection=dict(checked_at=NOW, providers=providers))
        index = dict(coverage=window.copy(), checked='2026-12-18T13:30:00Z', first=STAMP-20000,
                     stops=3, routes={'R2': 12})
        self.assertTrue(v.positions(status, index))
        index['coverage']['eligible'] = 1
        self.assertFalse(v.positions(status, index))

    def test_digitalnz_year_keys_mean_decades_and_require_valid_boundaries(self):
        meta = dict(name='Images', default='images', publisher='DigitalNZ', url='https://digitalnz.org/',
                    unit='catalogue records')
        drawer = dict(meta, id='nzdecades', period='year', interval_months=120, periods=17,
                      rows=34, first='1850-01', last='2010-01', adapter='historical',
                      categories=dict(images='Images', newspapers='Newspapers'),
                      feed='https://api.digitalnz.org/v3/records.json')
        ref = dict(file='1850s.json', same=1, changed=1)
        entry = dict(meta, rate='decade', periods={'1850-01': ref})
        def check(record):
            return expansion_imports.drawer_coverage(dict(checked=NOW, drawers=dict(nzdecades=record)),
                                                     dict(attempted=NOW, drawers=dict(nzdecades=drawer)))
        with patch.object(expansion_imports, 'drawer_grids', return_value=True):
            self.assertTrue(check(entry))
            self.assertFalse(check(dict(entry, rate='year')))
            self.assertFalse(check(dict(entry, periods={'1851-01': ref})))
            drawer['interval_months'] = 12
            self.assertFalse(check(entry))

    def test_world_bank_blank_review_is_bound_to_each_verified_edition(self):
        rows = {}
        for key, spec in import_checks.REVIEWED_WDI.items():
            digest, feed, unit, first, last, periods, entries, gaps = spec
            rows[key] = dict(id=key, attempted=NOW, checked=NOW, errors=[], feed=feed, unit=unit, first=first,
                             last=last, periods=periods, rows=entries, newly_blank=gaps, archive_sha256=digest,
                             publisher='World Bank · World Development Indicators')
        self.assertEqual({k:r['newly_blank'] for k,r in rows.items()},
                         {'annualcpi':12,'manufacturing':86,'remittances':4})
        doc = dict(attempted=NOW, checked_at=NOW, errors=[], drawers=rows)
        probe = dict(label='Latest attempt', path=['attempted'], url=ROOT+import_checks.DRAWERS)
        tools = [dict(id='datadrawer', title='Data Drawer', url='/datadrawer/', access='browser',
                      source='https://github.com/jsdyer/datadrawer', data_info=dict(mode='snapshot', probes=[probe]))]
        def observe():
            report = integrity_monitor.run(tools, NOW, fetch=lambda u: tools if u == integrity_monitor.CATALOGUE_URL else doc)
            return report['tools'][0]['checks'][0]
        reading = observe()
        self.assertNotIn('issues', reading)
        self.assertIn('World Bank blanks confirmed', reading['notice'])
        for key in list(rows):
            row = rows[key]
            self.assertIn(key, reading['notice'])
            for change in (dict(newly_blank=1), dict(archive_sha256='f'*64), dict(unit='days'),
                           dict(feed='https://example.org'), dict(rows=row['rows']+1), dict(publisher='Other')):
                rows[key] = dict(row, **change)
                self.assertIn('Previously numeric', observe()['issues'][0])
            rows[key] = row
        rows['other'] = dict(rows['annualcpi'],id='other')
        self.assertIn('Previously numeric', observe()['issues'][0])

    def test_reviewed_availability_change_is_visible_and_never_applies_to_a_new_archive(self):
        row = dict(id='campdays', periods=14, rows=1469, first='2011-01', last='2024-01', errors=[],
                   feed=ROOT+'campcalendar/data/weekends.json', unit='extra days ahead', newly_blank=12,
                   archive_sha256='bf70fc92aa12da835ffd45935da4bb8d65c39854763977cf2a29cb54a95af386',
                   checked=NOW, attempted=NOW)
        doc = dict(attempted=NOW, checked_at=NOW, errors=[], drawers={'campdays':row})
        probe = dict(label='Latest attempt', path=['attempted'], url=ROOT+import_checks.DRAWERS)
        tools = [dict(id='datadrawer', title='Data Drawer', url='/datadrawer/', access='browser',
                      source='https://github.com/jsdyer/datadrawer', data_info=dict(mode='snapshot', probes=[probe]))]
        def observe(old=None):
            report = integrity_monitor.run(tools, NOW, old, lambda u: tools if u == integrity_monitor.CATALOGUE_URL else doc)
            return report, report['tools'][0]['checks'][0]
        old, reading = observe()
        self.assertNotIn('issues', reading)
        self.assertIn('12 historical RV', reading['notice'])
        for change in (dict(newly_blank=13), dict(archive_sha256='a'*64), dict(unit='weeks')):
            doc['drawers']['campdays'] = dict(row, **change)
            _, current = observe(old)
            self.assertIn('Previously numeric', current['issues'][0])
            self.assertEqual(reading['collections'], current['collections'])


if __name__ == '__main__':
    unittest.main()
