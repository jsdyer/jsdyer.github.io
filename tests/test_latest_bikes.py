import sys
import unittest
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
from latest_bikes import bikes


def at(hour, minute=0):
    return f'2026-12-04T{hour:02d}:{minute:02d}:00Z'


def capture(hour, bikes, docks, station='A & B'):
    return dict(capturedAt=at(hour, 10), rows=[[station, bikes, docks, at(hour), True, True]])


class BikeHighlights(unittest.TestCase):
    def stories(self, *captures, stale=60):
        files = {
            'dockdiary/config.json': dict(staleMinutes=stale, trackedNetworks=[dict(id='new-city')]),
            'dockdiary/data/new-city.json': dict(
                network=dict(id='new-city', city='Example', timezone='America/Toronto'),
                stations={'A & B': dict(name='Market Square'), 'other': dict(name='Hill')},
                captures=captures)
        }
        return list(bikes(files.__getitem__))

    def test_source_time_local_date_exact_station_and_attribution(self):
        row, = self.stories(capture(4, 0, 17), capture(3, 13, 4))
        self.assertEqual(row['key'], 'new-city-2026-12-03')
        self.assertEqual(row['when'], '2026-12-04T04:00:00+00:00')
        self.assertIn('Market Square', row['title'])
        self.assertIn('13 to 0', row['title'])
        self.assertIn('23:00 EST', row['detail'])
        self.assertIn('17 return spaces', row['detail'])
        self.assertIn('trips', row['detail'])
        url = urlsplit(row['url'])
        self.assertEqual((url.path, url.fragment), ('/dockdiary/', 'station-name'))
        self.assertEqual(parse_qs(url.query), dict(network=['new-city'], station=['A & B']))
        self.assertEqual(row['source'], 'https://api.citybik.es/v2/networks/new-city')
        self.assertIn('CityBikes', row['publisher'])

    def test_largest_per_local_day_including_return_spaces(self):
        rows = self.stories(capture(3, 0, 25), capture(4, 10, 15),
                            capture(5, 25, 0), capture(6, 5, 20))
        self.assertEqual(len(rows), 2)
        self.assertIn('0 to 10', rows[0]['title'])
        self.assertIn('0 to 20 available return spaces', rows[1]['title'])

    def test_invalid_or_missing_middle_snapshot_breaks_pair(self):
        first, last = capture(1, 0, 20), capture(3, 20, 0)
        for replacement in ({4: False}, {5: False}, {4: None}, {1: True}, {2: None},
                            {1: -1}, {3: None}, {3: 'bad'}, {3: at(1)}, {3: at(3)}):
            middle = capture(2, 20, 0)
            for i, value in replacement.items():
                middle['rows'][0][i] = value
            with self.subTest(replacement=replacement):
                self.assertEqual(self.stories(first, middle, last), [])
        self.assertEqual(self.stories(first, capture(2, 10, 10, 'other'), last), [])
        duplicate = capture(2, 20, 0)
        duplicate['rows'] *= 2
        self.assertEqual(self.stories(first, duplicate, last), [])

    def test_no_routine_unpaired_old_or_unlinkable_changes(self):
        first = capture(1, 0, 20)
        for last in (capture(2, 9, 11), capture(2, 20, 20),
                     capture(2, 20, 19), capture(4, 20, 0)):
            self.assertEqual(self.stories(first, last), [])
        self.assertEqual(self.stories(capture(1, 2, 23), capture(2, 22, 3)), [])
        last = capture(2, 20, 0)
        self.assertEqual(self.stories(first, last, stale=9), [])
        self.assertEqual(self.stories(first, last, capture(3, 20, 0, 'other')), [])
        last['rows'][0][3] = at(1, 10)
        first['rows'][0][3] = at(1, 10)
        self.assertEqual(self.stories(first, last), [])


if __name__ == '__main__':
    unittest.main()
