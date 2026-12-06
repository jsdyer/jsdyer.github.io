import json
from pathlib import Path
import runpy
import unittest
from urllib.parse import parse_qs, urlsplit


class FlybyFacts(unittest.TestCase):
    def setUp(self):
        self.miner = runpy.run_path(str(Path(__file__).resolve().parents[1] / 'facts/miners/flybys.py'))
        self.data = json.loads(self.miner['INPUT'].read_text())

    def test_rebuild_answers_and_pass_links(self):
        rows = self.miner['mine'](self.data)
        self.assertEqual(rows, json.loads(self.miner['OUTPUT'].read_text()))
        self.assertEqual([row['answer'] for row in rows],
                         ['13 days', 'About 6 hours after', '228 km', '2', 'South Pacific', '1,253 km'])
        for row in rows:
            url = urlsplit(row['record'])
            self.assertEqual((url.path, url.fragment), ('/flybyfiles/', 'pass'))
            self.assertIn(parse_qs(url.query)['pass'][0], self.data['passes'])
        self.assertNotEqual(rows[3]['evidence'][0]['url'], rows[3]['evidence'][1]['url'])

    def test_new_closest_pass_requires_editorial_review(self):
        self.data['passes']['Example@2026-11-01'] = {'distanceAU': 0.000043}
        with self.assertRaisesRegex(ValueError, 'closest pass'):
            self.miner['mine'](self.data)
