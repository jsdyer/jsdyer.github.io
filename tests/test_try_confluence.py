"""Confluence evidence, outlet rules and the static edition."""
import json
from pathlib import Path
import unittest

from facts.miners.try_confluence import PAIRS, REV, pair, trace
from scripts.try_confluence import render


ROOT = Path(__file__).resolve().parents[1]


class Confluence(unittest.TestCase):
    def test_edition_and_named_starts(self):
        data = json.loads((ROOT / 'facts/experiences/confluence.json').read_text())
        self.assertEqual([(r['region'], r['a']['id'], r['b']['id']) for r in data['pairs']], PAIRS)
        self.assertEqual({r['region'] for r in data['pairs']}, {'bc', 'ns', 'nb'})
        self.assertTrue(all(REV in url for url in data['inputs'].values()))
        self.assertEqual({bool(r['common']) for r in data['pairs']}, {False, True})
        for record in data['pairs']:
            first, second = record['a'], record['b']
            if record['common']:
                self.assertEqual(first['finish'], record['common']['start'])
                self.assertEqual(second['finish'], first['finish'])
            else:
                self.assertNotEqual(first['finish'], second['finish'])
            self.assertGreater(record['gap'], 0)
        langley = data['pairs'][0]
        self.assertEqual((langley['a']['km'], langley['b']['km']), (8.12, 39.40))
        self.assertEqual(langley['common']['name'], 'Fraser River')
        self.assertEqual(langley['common']['km'], 45.73)

    def test_reach_identity_controls_junction(self):
        network = {'starts': ['a', 'b'], 'legs': {
            'a': ['A', 'unit', 100, 'c', [0, 0, 40000, 10000], 1],
            'b': ['B', 'unit', 200, 'c', [0, 80000, 40000, 10000], 1],
            'c': ['C', 'unit', 400, 'outlet', [40000, 10000, 50000, 50000], 1],
        }}
        self.assertEqual(pair(network, 'test', 'a', 'b')['common']['km'], .4)
        network['legs']['a'][3] = 'end'
        with self.assertRaisesRegex(ValueError, 'confirmed'):
            pair(network, 'test', 'a', 'b')
        network['legs']['a'][3] = 'outlet'
        # A ends where C begins but never follows that downstream edge.
        self.assertIsNone(pair(network, 'test', 'a', 'b')['common'])
        network['legs']['b'][3] = 'outlet'
        with self.assertRaisesRegex(ValueError, 'distinct'):
            pair(network, 'test', 'a', 'b')

    def test_unresolved_branch_and_cycle(self):
        for stop in ('fork', 'a', 'unrecognized'):
            with self.assertRaises(ValueError):
                trace({'a': ['A', 'unit', 53, stop, [1, 2, 3, 4], 1]}, 'a')

    def test_offline_example_and_links(self):
        page = render(ROOT)
        self.assertIn('They share 45.73 km.', page)
        for region, a, b in PAIRS:
            self.assertIn(f'/watershedjourney/#area={region}&amp;a={a}&amp;b={b}', page)
        self.assertIn('open.canada.ca/data/', page)
        self.assertIn('catalogue.data.gov.bc.ca/dataset/', page)
