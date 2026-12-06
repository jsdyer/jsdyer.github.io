import json
from pathlib import Path
import subprocess
import sys
import unittest
from urllib.parse import parse_qs, urlsplit

ROOT = Path(__file__).resolve().parents[1]


class WeatherEvents(unittest.TestCase):
    def test_reviewed_cells_and_station_links(self):
        subprocess.run([sys.executable, ROOT / 'facts/miners/weather-events.py', '--check'], check=True)
        cards = json.loads((ROOT / 'facts/data/weather-events.json').read_text())
        for card in cards:
            query = parse_qs(urlsplit(card['record']).query)
            self.assertLessEqual(query['from'], query['through'])
            for cell in card['evidence']:
                station = parse_qs(urlsplit(cell['url']).query)['CLIMATE_IDENTIFIER'][0]
                self.assertIn(station, query['a'] + query.get('b', []))
                day = cell['label'].split(' · ')[1]
                self.assertTrue(query['from'][0] <= day <= query['through'][0])
