"""Check the source boundaries and local times on the dated Field Note additions."""
import csv
from pathlib import Path
import unittest

NOTES = Path(__file__).resolve().parents[1] / 'field-notes'


class SourceUpdates(unittest.TestCase):
    def test_ontario_rows(self):
        folder = NOTES / 'quebec-electricity-montreal-eclipse'
        with (folder / 'ontario.csv').open(encoding='utf8') as f:
            rows = list(csv.DictReader(f))
        page = (folder / 'index.html').read_text()
        self.assertEqual([r['hour_ending_est'] for r in rows], ['14', '15', '16'])
        self.assertEqual(rows[1]['end_toronto'], '2024-04-08T16:00-04:00')
        for key, expected in [('ontario_demand_mw', [14986, 15930, 15219]),
                              ('grid_solar_hourly_mean_mw', [243, 80, 231])]:
            self.assertEqual([int(r[key]) for r in rows], expected)
            for value in expected:
                self.assertIn(f'>{value:,}<', page)
        self.assertIn('944 MW', page)
        self.assertIn('163 MW', page)
        self.assertIn('ontario.csv', page)

    def test_source_notes(self):
        for slug, anchor, phrase in [
            ('quebec-electricity-montreal-eclipse', 'ontario', 'local solar output'),
            ('counterfeit-toonies-29-coins', 'submissions', 'no seizure submissions'),
            ('halifax-fungi-and-rain', 'snapshot', 'December 21, 2026'),
            ('toronto-warming-centres-83', 'missing-inputs', 'activation history')
        ]:
            with self.subTest(slug=slug):
                text = (NOTES / slug / 'index.html').read_text()
                self.assertEqual(text.count(f'id="{anchor}"'), 1)
                self.assertIn(phrase, text)
                self.assertIn('"dateModified": "2027-01-01', text)
                self.assertNotIn('mail.google.com', text)
