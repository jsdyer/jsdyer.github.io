"""The worked comparison and the facts must describe the same reviewed edition."""
import json
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]


class Copies(unittest.TestCase):
    def test_dates_and_source_links(self):
        data = json.loads((ROOT / 'data/v2-copies.json').read_text())
        template = (ROOT / 'templates/v2-copies.html').read_text()
        self.assertIn(data['source'], template)
        self.assertEqual(data['months'], sorted(set(data['months'])))
        self.assertEqual([data['months'][0],data['months'][-1]], ['2019-09','2026-09'])
        self.assertNotIn('2019-10', data['months'])
        self.assertEqual(data['sourceUpdated'], '2026-10-07')
        for row in data['examples']:
            self.assertTrue(row['source'].endswith('/'+row['id']))
            self.assertTrue(set(row['counts']) <= set(data['months']))
        tree, visa = data['examples']
        self.assertEqual(tree['counts'], {'2025-02':999, '2025-07':1})
        self.assertEqual((sum(visa['counts'].values()),len(visa['counts'])), (44,26))
