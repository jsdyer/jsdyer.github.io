"""Keep the Explorer's named examples traceable to the displayed records."""
from hashlib import sha256
import json
import sys
from pathlib import Path
import re
import unittest

ROOT = Path(__file__).resolve().parents[1]


sys.path.insert(0, str(ROOT / 'scripts'))
from import_preview_gifts import periods_for


class ExplorerRecords(unittest.TestCase):
    def test_donor_choices_have_dated_filings_and_reconcile(self):
        page = (ROOT / 'templates/v2-gifts.html').read_text()
        donors = json.loads(re.search(r'id="gf-data">(.*?)</script>', page)[1])
        options = re.search(r'id="gf-donor"[^>]*>(.*?)</select>', page)[1]
        self.assertCountEqual(re.findall(r'<option value="([^"]+)"', options), donors)
        self.assertIn(f'· {len(donors)} charities', page)
        self.assertRegex(page, r'Data last updated <!-- gf:built --><time datetime="\d{4}-\d{2}-\d{2}">')
        self.assertEqual(sum('periods' in d for d in donors.values()), 1)
        for bn, donor in donors.items():
            if 'version' in donor:
                blob = (ROOT / f'v2/assets/records/gifts/{bn}.json').read_bytes()
                self.assertEqual(sha256(blob).hexdigest()[:12], donor['version'])
                periods = json.loads(blob)
            else:
                periods = donor['periods']
            self.assertTrue(periods)
            self.assertEqual(len({r['filing'] for r in periods}), len(periods))
            for row in periods:
                self.assertTrue(row['csv'].startswith(row['source'] + '/resource/'))
                self.assertGreater(row['total'], 0)
                self.assertTrue(row['entries'])
                self.assertTrue(row['filing'].startswith(row['day'] + '_'))
                values = [entry[2] for entry in row['entries']]
                self.assertEqual(values, sorted(values, reverse=True))
                self.assertEqual(len(values), min(40, row['count']))
                self.assertLessEqual(sum(values), row['total'])
                if row['count'] <= 40:
                    self.assertEqual(sum(values), row['total'])

    def test_omitted_returns_keep_real_filing_keys_and_original_csv_names(self):
        source = 'https://open.canada.ca/data/dataset/example'
        url = source + '/resource/old/download/donee_updated.csv'
        manifest = dict(sources={'2003':source}, giftSources={'2003':url, '2011':None}, grantLimit=40)
        key = ['2003-03-31', 2003, None, None, None, None]
        rows = [['2011-03-31', 2011, None, None, None, None, None, None, []],
                [*key, 0, 0, []], [*key, 1, 100, [['BN','Name',100]]]]
        periods = periods_for('donor', rows, manifest, {'BN'})
        self.assertEqual(len(periods), 1)
        self.assertEqual(periods[0]['filing'], '2003-03-31_2003_1')
        self.assertEqual(periods[0]['csv'], url)
        self.assertTrue(periods[0]['entries'][0][3])
        manifest['giftSources']['2003'] = None
        with self.assertRaisesRegex(ValueError, 'gift file'):
            periods_for('donor', rows, manifest, {'BN'})

    def test_dutch_example_explains_the_last_bar(self):
        data = json.loads((ROOT / 'data/v2-register-dates.json').read_text())['ksa']
        example = data['lastExample']
        self.assertEqual(example['end_date'][:4], max(data['years']))
        self.assertTrue(example['url'].startswith(data['source'] + '/'))
        self.assertTrue(example['entity'] and example['licence_id'])
        self.assertLessEqual(sum(data['years'].values()), data['total'])
