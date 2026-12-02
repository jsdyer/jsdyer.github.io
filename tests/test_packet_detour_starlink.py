import bz2
import json
from pathlib import Path
import sys
import unittest
from unittest.mock import patch
from urllib.parse import parse_qs, urlparse
from datetime import date, datetime, timezone

ROOT = Path(__file__).resolve().parents[1] / 'packet-detour' / 'canadian-starlink-routes'
sys.path.insert(0, str(ROOT))
import import_snapshot as sample
import render_sample as article


def hop(n, *replies):
    return {'hop': n, 'result': list(replies)}


def answer(address, rtt=4, **attributes):
    return {'from': address, 'rtt': rtt, **attributes}


class StarlinkRoutes(unittest.TestCase):
    def test_only_single_unambiguous_hops_establish_consecutive_change(self):
        origins = {'a': sample.ASN, 'b': 25152, 'c': 25152, 'd': 1273}
        for middle, expected in [([hop(2, answer('c'), {'x': '*'})], ('adjacent', 25152)),
                                 ([hop(2, answer('b'), answer('unknown')), hop(3, answer('c'))], ('gap', 25152)),
                                 ([hop(2, answer('d'), answer('b')), hop(3, answer('c'))], ('gap', 25152)),
                                 ([hop(2, {'x': '*'}), hop(3, answer('c'))], ('gap', 25152)),
                                 ([hop(3, answer('b'), answer('c'))], ('gap', 25152))]:
            with self.subTest(expected=expected, middle=middle):
                self.assertEqual(sample.inspect_trace({'result': [hop(1, answer('a')), *middle]}, origins)[:2], expected)
        self.assertEqual(sample.inspect_trace({'result': [hop(1, answer('b'))]}, origins)[:2], ('outside_only', 25152))
        self.assertEqual(sample.inspect_trace({'result': [hop(1, answer('a'))]}, origins)[:2], ('unseen', None))

    def test_censored_replies_keep_gaps_and_timing_uses_destination_only(self):
        route = {'result': [hop(1, answer('local'), answer('unknown')), hop(2, answer(sample.TARGET, 999, late=1)),
                            hop(3, answer(sample.TARGET, 8), answer(sample.TARGET, 2), answer('other', 80))]}
        evidence, asn, timing, hops = sample.inspect_trace(route, {sample.TARGET: 25152, 'other': 25152})
        self.assertEqual((evidence, asn, timing), ('outside_only', 25152, 5))
        self.assertEqual(hops, {'unresolved': 1, 'silent': 1, 'mapped': 1})
        self.assertEqual(sample.stats([(1, None), (1, 0), (3, 8)]),
                         {'traces': 3, 'probes': 2, 'timed_destinations': 2, 'median_rtt_ms': 4})

    def test_collector_restricts_membership_time_and_source_addresses(self):
        day = date(2026, 11, 16)
        since = int(datetime(2026, 11, 16, 8, tzinfo=timezone.utc).timestamp())
        probe = {'id': 123, 'country_code': 'CA', 'is_public': True, 'status': 1, 'asn_v4': sample.ASN, 'address_v4': '8.8.8.8'}
        probes = [probe, dict(probe, id=234, is_public=False), dict(probe, id=345, country_code='US'),
                  dict(probe, id=456, status=2), dict(probe, id=567, asn_v4=3333)]
        route = {'prb_id': 123, 'timestamp': since, 'msm_id': 5001, 'dst_addr': sample.TARGET, 'af': 4,
                 'from': '4.2.2.1', 'src_addr': '4.2.2.2', 'result': [hop(1, answer('8.8.8.8')), hop(2, answer('4.2.2.1')),
                       hop(3, answer('4.2.2.2')), hop(4, answer('10.0.0.1')), hop(5, answer(sample.TARGET))]}
        rows = [route, route, dict(route, prb_id=234), dict(route, timestamp=since + 14400), dict(route, af=6), dict(route, msm_id=10)]

        def fixture(url):
            if url == sample.probe_archive(day):
                return bz2.compress(json.dumps({'objects': probes}).encode())
            self.assertEqual(parse_qs(urlparse(url).query)['probe_ids'], ['123'])
            return json.dumps(rows).encode()

        with patch.object(sample, 'get', side_effect=fixture), patch.object(sample, 'origin_lookup', return_value=25152) as lookup:
            result = sample.collect(day)
        lookup.assert_called_once_with(sample.TARGET, rib_time='2026-11-16T08:00:00')
        self.assertEqual((result['traces'], result['probes'], result['eligible_probes']), (1, 1, 1))
        self.assertEqual(result['hops'], {'mapped': 1, 'silent': 0, 'unresolved': 4})
        for item in ['prb_id', 'coordinate', 'address_v4', '8.8.8.8', '4.2.2.1']:
            self.assertNotIn(item, json.dumps(result))

    def test_historical_ris_requires_matching_prefix_time_and_unique_origin(self):
        rib = '2026-11-16T08:00:00'
        data = {'query_time': rib, 'origins': [{'origin': 25152}], 'resource': '193.0.14.0/24'}
        for extra, expected in [({}, 25152), ({'origins': []}, None), ({'origins': [{'origin': 1}, {'origin': 2}]}, None),
                                ({'resource': '193.0.15.0/24'}, None)]:
            with patch.object(sample, 'get', return_value=json.dumps({'status': 'ok', 'data': {**data, **extra}})):
                self.assertEqual(sample.origin_lookup(sample.TARGET, rib), expected)
        with patch.object(sample, 'get', return_value=json.dumps({'status': 'ok', 'data': {**data, 'query_time': '2026-11-15T00:00:00'}})):
            with self.assertRaisesRegex(ValueError, 'different RIB time'):
                sample.origin_lookup(sample.TARGET, rib)

    def test_static_results_match_aggregate_and_new_dates_render_without_new_markup(self):
        snapshot = json.loads((ROOT / 'sample.json').read_text())
        page = (ROOT / 'index.html').read_text()
        self.assertEqual(article.render(snapshot, page), page)
        self.assertEqual(snapshot['measurement_id'], 5001)
        for w in snapshot['windows']:
            self.assertEqual(sum(row['traces'] for row in w['groups']), w['traces'])
            self.assertEqual(sum(row['timed_destinations'] for row in w['groups']), w['timed_destinations'])
            self.assertLessEqual(w['probes'], w['eligible_probes'])
            self.assertEqual(w['median_rtt_ms'] is None, w['timed_destinations'] == 0)
            self.assertEqual(set(w), {'day', 'start_utc', 'end_utc', 'rib_time', 'eligible_probes', 'probes', 'traces', 'timed_destinations', 'median_rtt_ms', 'groups', 'hops'})
            for row in w['groups']:
                self.assertEqual(set(row), {'evidence', 'outside_asn', 'traces', 'probes', 'timed_destinations', 'median_rtt_ms'})
        snapshot['windows'].append(dict(snapshot['windows'][0], day='2026-11-16'))
        expanded = article.render(snapshot, page)
        self.assertIn('data-day="2026-11-16"', expanded)
        self.assertIn('>2026-11-16</th>', expanded)


if __name__ == '__main__':
    unittest.main()
