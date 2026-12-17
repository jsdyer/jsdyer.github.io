from copy import deepcopy
from http.client import IncompleteRead
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
from static_checks import REGIONS, SUPPORTED, snapshot


class ReferenceChecks(unittest.TestCase):
    def test_only_expected_public_files_and_no_dates(self):
        self.assertEqual(SUPPORTED, {'watershedjourney', 'radonregions'})
        self.assertEqual(snapshot('other', self.fail), [])
        for slug, count in [('watershedjourney', 3), ('radonregions', 1)]:
            for payload in (None, [], {}, 'bad', {'records': False, 'starts': 1}):
                results = snapshot(slug, lambda url: payload)
                self.assertEqual(len(results), count)
                for result in results:
                    self.assertEqual(set(result), {'label', 'url', 'unit', 'count', 'issues'})
                    self.assertIsNone(result['count'])
                    self.assertTrue(result['issues'])
                    self.assertTrue(result['url'].startswith(f'https://coolcode.ca/{slug}/'))

    def test_measurement_denominators_are_independent(self):
        row = dict(code='1202', province='NS', tested=106, csv_n=107, censored=3,
                   below=92.5, mid=6.5, high=0.9, above=7.5)
        records = [row, dict(row, code='1301', province='NB', tested=107)]
        weighted = dict.fromkeys(REGIONS.values(), 20) | {'Canada': 5}
        with patch('static_checks.RADON', (2, 213, 214, 6, 1)):
            def check(rows):
                result, = snapshot('radonregions', lambda _: dict(records=rows, people_above_200_pct=weighted))
                self.assertEqual(result['count'], 2)
                return result['issues']
            self.assertFalse(check(records))
            for edit in (dict(code='1301'), dict(province='BC'), dict(code=''), dict(tested=107),
                         dict(csv_n=106), dict(mid=15.5), dict(high=float('nan')),
                         dict(above=False), dict(censored=108)):
                with self.subTest(edit=edit):
                    self.assertTrue(check([row | edit, records[1]]))
            del weighted['Canada']
            self.assertTrue(check(records))

    def setUp(self):
        self.network = dict(source='CHN', starts=['a', 'b'], legs={
            'a': ['One', 'x', 3.8, 'c', [-1, 2, -1, 3], 1],
            'b': ['Two', 'x', 1.2, 'c', [-2, 2, -1, 3], 1],
            'c': ['', 'x', 4, 'outlet', [-1, 3, -1, 2], 1],
        })

    @patch('static_checks.NETWORKS', {'ns': ('CHN', 2, 3)})
    def test_merging_routes_reach_the_outlet_and_invalid_graphs_are_flagged(self):
        def check(doc):
            result, = snapshot('watershedjourney', lambda _: doc)
            self.assertEqual(result['count'], len(doc['starts']))
            return result['issues']
        self.assertFalse(check(self.network))
        for start in [['a', 'a'], ['a', 'missing'], ['a'], ['a', 'c']]:
            with self.subTest(start=start):
                self.assertTrue(check(self.network | {'starts': start}))
        for field, value in [(3, 'missing'), (3, 'a'), (3, 'fork'), (2, float('inf')),
                             (4, [-1, 9, -1, 3]), (4, [-1, 3, -1]), (4, [])]:
            doc = deepcopy(self.network)
            doc['legs']['c'][field] = value
            with self.subTest(field=field, value=value):
                self.assertTrue(check(doc))
        doc = deepcopy(self.network)
        doc['legs']['d'] = doc['legs']['c']
        self.assertIn('Unreachable', check(doc)[0])

    @patch('static_checks.NETWORKS', dict.fromkeys(('bc', 'nb', 'ns'), ('CHN', 2, 3)))
    def test_mixed_transport_outcomes_preserve_all_results(self):
        def fetch(url):
            if url.endswith('/bc.json'):
                raise TimeoutError('sensitive response')
            if url.endswith('/nb.json'):
                raise IncompleteRead(b'bad')
            return self.network
        results = snapshot('watershedjourney', fetch)
        self.assertEqual([r['count'] for r in results], [None, None, 2])
        self.assertEqual([bool(r['issues']) for r in results], [True, True, False])
        self.assertNotIn('sensitive response', str(results))
