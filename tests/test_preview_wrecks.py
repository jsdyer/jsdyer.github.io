import json
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'scripts'))
from import_preview_wrecks import extract


class ShipwreckDays(unittest.TestCase):
    def test_saved_example(self):
        saved = json.loads((ROOT / 'data/v2-wrecks.json').read_text())
        rows = saved['days']['1873-08-24']
        self.assertEqual(len(rows), 54)
        self.assertEqual(sum(isinstance(r['xy'], list) for r in rows), 45)
        self.assertEqual(rows[0]['name'], 'Napier')
        self.assertEqual(rows[0]['details']['Cargo'], 'Coal')

    def test_new_day_excludes_other_regions_and_retains_missing_points(self):
        sample = dict(region='NS', date='1820-02-10', name='Sample', point=None, details={},
                      place='', event='', id='1234567890abcdef')
        rows = [sample, dict(sample,region='ON')]
        land = [[[[-64,44],[-63,45],[-63,44],[-64,44]]]]
        meta = dict(checked='2026-12-01', sourceUpdated='2024-07-05', csvSha256='example')
        saved = extract(dict(rows=rows,meta=meta), land, [sample['date']])
        self.assertEqual(len(saved['days'][sample['date']]), 1)
        self.assertIsNone(saved['days'][sample['date']][0]['xy'])
        with self.assertRaises(ValueError):
            extract(dict(rows=rows,meta=meta), land, ['1820-02-11'])
