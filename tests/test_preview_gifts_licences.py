"""Keep the Explorer's named examples traceable to the displayed records."""
import json
from pathlib import Path
import re
import unittest

ROOT = Path(__file__).resolve().parents[1]


class ExplorerRecords(unittest.TestCase):
    def test_donor_choices_have_dated_filings_and_reconcile(self):
        page = (ROOT / 'templates/v2-gifts.html').read_text()
        donors = json.loads(re.search(r'id="gf-data">(.*?)</script>', page)[1])
        options = re.search(r'id="gf-donor"[^>]*>(.*?)</select>', page)[1]
        self.assertCountEqual(re.findall(r'<option value="([^"]+)"', options), donors)
        self.assertIn(f'· {len(donors)} charities', page)
        for donor in donors.values():
            periods = donor['periods']
            self.assertTrue(periods)
            self.assertEqual(len({r['filing'] for r in periods}), len(periods))
            for row in periods:
                self.assertTrue(row['filing'].startswith(row['day'] + '_'))
                values = [entry[2] for entry in row['entries']]
                self.assertEqual(values, sorted(values, reverse=True))
                self.assertEqual(len(values), min(40, row['count']))
                self.assertLessEqual(sum(values), row['total'])
                if row['count'] <= 40:
                    self.assertEqual(sum(values), row['total'])

    def test_dutch_example_explains_the_last_bar(self):
        data = json.loads((ROOT / 'data/v2-register-dates.json').read_text())['ksa']
        example = data['lastExample']
        self.assertEqual(example['end_date'][:4], max(data['years']))
        self.assertTrue(example['url'].startswith(data['source'] + '/'))
        self.assertTrue(example['entity'] and example['licence_id'])
        self.assertLessEqual(sum(data['years'].values()), data['total'])
