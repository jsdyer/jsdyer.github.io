"""Regression checks for the six archived pairs, independent of an upstream checkout."""
from copy import deepcopy
import importlib.util
import json
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]


def load(path):
    spec = importlib.util.spec_from_file_location('drill', ROOT / path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


miner = load('facts/miners/try_drill.py')
story = load('scripts/try_drill.py')


class DrillTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = json.loads((ROOT / "facts/experiences/drill.json").read_text())

    def test_half_open_and_two_distinct_red_layers(self):
        self.assertEqual(miner.matches([[0, 1, 'a'], [1, 4, 'b']], [[0, 5, 'c']], 'b', 'c'), [1, 2, 3])
        self.assertEqual([c['start'] for c in self.data['cards'] if c['tags'] == ['123889', '170608']], [30, 21])

    def test_every_stop_has_one_description_and_all_solutions_match(self):
        for card in self.data['cards']:
            wells = [self.data['wells'][key] for key in card['tags']]
            self.assertEqual([w['province'] for w in wells], ['BC', 'NS'])
            for n in range(self.data['limit']):
                readings = []
                for well in wells:
                    entry, = [x for a, b, x in well['layers'] if a <= n < b]
                    readings.append(entry)
                self.assertEqual(readings == card['targets'], card['start'] <= n < card['end'])

    def test_bad_log_never_creates_a_card(self):
        logs = [dict(id=k, **deepcopy(w)) for k, w in self.data['wells'].items()]
        self.assertEqual(miner.extract(logs, self.data['captured']), self.data)
        logs[0]['layers'][1][0] += 1
        with self.assertRaises(ValueError):
            miner.extract(logs, self.data['captured'])

    def test_paper_examples_link_both_well_tags_and_layer_start(self):
        html = story.render(ROOT)
        for card in self.data['cards']:
            self.assertIn(story.record(card), html)
        self.assertIn('left=BC-123889&amp;right=NS-170608&amp;units=ft&amp;depth=30', html)
        self.assertIn(self.data['source'], html)
        self.assertIn('Open Government Licence – British Columbia', html)
