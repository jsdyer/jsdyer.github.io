import sys
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'scripts'))
from import_preview_oil import render, table


class OilExamples(unittest.TestCase):
    def setUp(self):
        self.data = dict(reviewed='2026-12-04',
                         sources=dict(cer=dict(url='https://www.cer-rec.gc.ca/report/', label='Figure 1 & notes')),
                         shares=[dict(year=year, pipeline=85, marine=13, rail=2, source='cer')
                                 for year in (2024, 2021, 2025)])

    def test_new_report_is_sorted_linked_and_repeatable(self):
        self.data['shares'].append(dict(year=2026, pipeline=90, marine=10, rail=0, source='cer'))
        page = render((ROOT / 'templates/v2-oil.html').read_text(), self.data)
        self.assertIn('2026 · Figure 1 &amp; notes', page)
        self.assertLess(page.index('2021 · Figure'), page.index('2024 · Figure'))
        self.assertIn('<td>90%</td><td>10%</td><td>0%</td>', page)
        self.assertEqual(page, render(page, self.data))

    def test_never_assign_a_rounding_difference_to_one_route(self):
        self.data['shares'][0]['rail'] = 1
        with self.assertRaisesRegex(ValueError, 'rounding'):
            table(self.data)

    def test_ambiguous_year_and_unverified_source_are_rejected(self):
        self.data['shares'][0]['year'] = 2021
        with self.assertRaisesRegex(ValueError, 'distinct'):
            table(self.data)
        self.data['shares'][0]['year'] = 2024
        self.data['sources']['cer']['url'] = 'https://example.org/'
        with self.assertRaisesRegex(ValueError, 'Regulator'):
            table(self.data)
