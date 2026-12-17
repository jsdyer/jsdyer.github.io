from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
from import_checks import CHECKS, REGIONS, SUPPORTED, check_import


def inspect(path, doc):
    return check_import(path.split('/')[0], 'https://coolcode.ca/' + path, doc)


class ImportChecks(unittest.TestCase):
    def test_exact_routes_only_and_incomplete_manifests(self):
        self.assertEqual(SUPPORTED, {k.split('/')[0] for k in CHECKS})
        for key in CHECKS:
            with self.subTest(key=key):
                for value in (None, {}, 'token', []):
                    self.assertTrue(inspect(key, value)[0].startswith('Check '))
        self.assertEqual(inspect('carecompass/data/ontario-phone-status.json', {}), [])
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
        doc = dict(imports=dict(fixed=info, terrestrial=info), shards=[
            dict(kind=k, province=r, file=f'{k}-{r.lower()}.json',
                 extractDate=info['extractDate'], csvSha256=info['csvSha256']) for r in regions
            for k in ('fixed', 'terrestrial')])
        route = 'spectrumatlas/manifest.json'
        self.assertFalse(inspect(route, doc))
        row = doc['shards'][0]
        for field, value in [('file', 'other'), ('csvSha256', 'a' * 64), ('extractDate', '2026-11-30')]:
            bad = dict(doc, shards=[{**row, field: value}] + doc['shards'][1:])
            self.assertTrue(inspect(route, bad))
        route = 'spectrum-explorer/data/status.json'
        tx = dict(tx_by_region=regions, csv_bytes=123, bands_sha256='c' * 64)
        self.assertFalse(inspect(route, tx))
        regions['XX'] = regions.pop('BC')
        self.assertTrue(inspect(route, tx))

    def test_retained_and_duplicate_source_ids(self):
        key = 'carecompass/data/status.json'
        src = [dict(id='nb', record_count=5, check_status='verified'),
               dict(id='bc', record_count=5, check_status='retained')]
        doc = dict(sources=src, retained_sources=['bc'], record_count=10)
        self.assertFalse(inspect(key, doc))
        self.assertTrue(inspect(key, dict(doc, retained_sources=[])))
        src[0]['id'] = 'bc'
        self.assertTrue(inspect(key, doc))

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
