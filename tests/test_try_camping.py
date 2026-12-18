import json
from pathlib import Path
import sys
import unittest
from collections import Counter
from itertools import chain
from math import comb

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/'scripts'))
import curiosity
import try_camping


class CabinetTests(unittest.TestCase):
    def test_rounds(self):
        groups = json.loads((ROOT/'facts/experiences/camping.json').read_text())['groups']
        example = groups['2024-09-02/all']
        self.assertEqual(example['Rissers Beach'], [69, 52])
        self.assertEqual(example['Caribou Munroes'], [93, 147])
        self.assertGreater(sum(comb(len(g), 2) for g in groups.values()), 10000)
        for g in groups.values():
            self.assertGreaterEqual(len(g), 2)
            self.assertNotIn('All parks',g)
            self.assertTrue(all(n>=5 and d>=0 for n,d in g.values()))
        rendered = try_camping.render(ROOT)
        self.assertIn('147 days ahead', rendered)
        self.assertIn('api/v3/views/4zt7-x443/export.csv', rendered)
        self.assertIn('Equipment', rendered)
        self.assertIn('Open Government Licence – Nova Scotia', rendered)

    def test_reviewed_holiday_edition(self):
        import importlib.util
        path = ROOT / 'facts/miners/try_camping.py'
        spec = importlib.util.spec_from_file_location('camping_miner', path)
        miner = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(miner)
        saved = json.loads((ROOT/'facts/experiences/camping.json').read_text())
        self.assertEqual(saved['edition'], miner.REV)
        self.assertEqual(saved['input'], miner.URL)
        # The 2024 combined game can pass even with the old equipment split.
        # Compare the affected group against the corrected holiday sample.
        self.assertNotIn('Boylston', saved['groups']['2017-09-04/RV'])

    def test_cabinet_directory(self):
        self.assertEqual(Counter(chain.from_iterable(curiosity.COLLECTIONS.values())),
                         Counter(curiosity.EXHIBITS.keys()))
        for key, ex in curiosity.EXHIBITS.items():
            tiles = curiosity.cards(key)
            self.assertNotIn(curiosity.href(key), tiles)
            self.assertEqual(tiles.count('class="cab-card '), 3)
            self.assertTrue((ROOT/f'assets/cab-{key}.svg').is_file())
            self.assertTrue((ROOT/f'assets/cab-{key}.png').is_file())
            self.assertIn('/'+ex.tool+'/',__import__('try_'+key).render(ROOT))
