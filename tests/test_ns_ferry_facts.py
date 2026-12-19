"""Keep the two traffic measures, unit checks and budget vintages distinct."""
import json
from decimal import Decimal
from pathlib import Path
import unittest


class NovaScotiaFerryFacts(unittest.TestCase):
    def test_quiz_uses_the_displayed_evidence(self):
        directory = Path(__file__).resolve().parents[1] / 'facts/data'
        cards = json.loads((directory / 'nova-scotia-ferries.json').read_text())
        self.assertEqual([r['id'] for r in cards], ['ns-ferry-gap', 'ns-ferry-rates', 'ns-ferry-plan'])
        gap, rates, budget = cards

        def figures(row):
            return [Decimal(x['value'].replace('$','').replace(',','')) for x in row['evidence']]

        passengers_a, passengers_b, vehicles_a, vehicles_b = figures(gap)
        self.assertEqual(str(passengers_a - passengers_b), gap['answer'])
        self.assertIn(f'{vehicles_b - vehicles_a:,}', gap['fact'])
        net_before, passengers, net_after, vehicles = figures(rates)
        self.assertIn(f'${net_before / passengers:.2f} per passenger', rates['fact'])
        self.assertIn(f'${net_after / vehicles:.2f} per vehicle', rates['fact'])
        self.assertEqual(rates['answer'], 'Vehicles')
        estimate, forecast = figures(budget)
        self.assertEqual(f'${forecast - estimate:,}', budget['answer'])
        self.assertNotEqual(budget['evidence'][0]['url'], budget['evidence'][1]['url'])
        for card in cards:
            self.assertRegex(card['input'], r'/jsdyer/ferryrecord/blob/[a-f0-9]{40}/web/data/ns-')
            self.assertTrue(card['record'].startswith('https://coolcode.ca/ferryrecord/nova-scotia/'))
