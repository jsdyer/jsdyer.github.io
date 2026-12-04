import json
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'scripts'))
from import_preview_harbour_mail import harbour, mail, minute


class ExhibitImports(unittest.TestCase):
    def test_another_port_and_partial_times(self):
        port = dict(code='NEW', checked_at='2026-01-10', url='https://example.org/',
                    name='Example', season=2026, edition=None, status='ok', count=1)
        call = dict(port='NEW', ship='Example', date='2026-07-14', arrival=None, departure='24:00')
        data = dict(ports=[port], calls=[call])
        self.assertEqual(harbour(data, ['NEW'])['NEW']['days'][call['date']], [['Example',None,1440]])
        self.assertEqual(minute('00:00'), 0)
        with self.assertRaises(ValueError):
            minute('24:01')
        call.update(arrival='18:00', departure='06:00')
        with self.assertRaises(ValueError):
            harbour(data, ['NEW'])

    def test_distinct_clues_and_way_offices(self):
        rows = [['Springfield', '', str(i), 'NB', str(i), 132] for i in range(6)]
        rows += [['Another', '', 'North', 'NS', 'One', 10],
                 ['Another, W. O.', '', 'South', 'NS', 'Two', 10]]
        data = dict(edition='1874-07-01', offices=rows, pageSource='example')
        self.assertTrue(mail(data)['places']['Another'][1][-1])
        rows[-1][4] = 'One'
        self.assertNotIn('Another', mail(data)['places'])

    def test_opening_letter(self):
        data = json.loads((ROOT/'data/v2-mail.json').read_text(encoding='utf8'))
        self.assertIn(['NB','York','Jessie Clarke',132,True], data['places']['Springfield'])
