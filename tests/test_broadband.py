"""Check the source edition, shared survey figures and no-script reading paths."""
import importlib.util
import json
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, ROOT / path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class Broadband(unittest.TestCase):
    def test_reproduce(self):
        miner = load('broadband_miner', 'facts/miners/broadband.py')
        for path, rows in miner.mine().items():
            self.assertEqual(rows, json.loads((ROOT / path).read_text()))

    def test_static_report(self):
        story = load('broadband_story', 'scripts/try_broadband.py').render(ROOT)
        self.assertEqual(story.count('<i></i>'), 100)
        for year, age, share in [(2005, 18, 80), (2007, 16, 88), (2009, 16, 92)]:
            self.assertIn(f'data-year="{year}" data-age="{age}" data-share="{share}"', story)
            self.assertIn(f'<b>{share}%</b>', story)
        self.assertIn('id="bb-reports" open', story)
        self.assertIn('the-daily-2008-06-12.pdf#page=4', story)
        self.assertIn('the-daily-2010-05-10.pdf#page=3', story)
