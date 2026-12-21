"""Check the dated comparisons without fetching live data during the build."""
from datetime import date
from decimal import Decimal
from pathlib import Path
import csv
import json
import re
import unittest
from xml.etree import ElementTree

ROOT = Path(__file__).resolve().parents[1]
NOTES = ROOT / 'field-notes'
SLUGS = (
    'aklavik-ice-road-daylight',
    'cbc-kids-halifax-vancouver-tv-clocks',
    'toronto-elevators',
    'sackville-river-salmon-counts',
    'plaskett-plate-dates',
)


def rows(index, name):
    with (NOTES / SLUGS[index] / name).open(encoding='utf-8', newline='') as f:
        return list(csv.DictReader(f))


class RecordPairTests(unittest.TestCase):
    def test_discovery(self):
        links = [item.text for item in ElementTree.parse(NOTES/'feed.xml').findall('channel/item/link')]
        for slug in SLUGS:
            url = f'https://coolcode.ca/field-notes/{slug}/'
            page = (NOTES/slug/'index.html').read_text()
            self.assertIn(f'rel="canonical" href="{url}"', page)
            self.assertEqual(links.count(url), 1)
            self.assertIn(f'href="{slug}/"', (NOTES/'index.html').read_text())
            self.assertIn(f'"slug": "{slug}"', (ROOT/'data/topics.json').read_text())
            article, crumbs = json.loads(re.search(r'application/ld\+json">(.*?)</script>',page)[1])
            self.assertEqual(article['url'], url)
            self.assertEqual(crumbs['itemListElement'][-1]['item'], url)
            self.assertEqual(article['image'], url+'share.png')
            self.assertTrue((NOTES/slug/'share.png').is_file())
            for path in (NOTES/slug).glob('*.csv'):
                self.assertIn(f'href="{path.name}"', page)
                self.assertIn(url+path.name, [d['distribution']['contentUrl'] for d in article['hasPart']])
            self.assertIn('By Jeffrey Dyer', page)
            self.assertIn('id="sources"', page)
            image = (NOTES/slug/'share.png').read_bytes()
            self.assertGreater(len(image), 15000)
            self.assertEqual([int.from_bytes(image[j:j+4], 'big') for j in (16,20)], [1200,630])

    def test_days_and_daylight(self):
        data = rows(0, 'aklavik.csv')
        self.assertEqual(len(data), 32)
        for r in data:
            span = date.fromisoformat(r['closed'])-date.fromisoformat(r['opened'])
            self.assertEqual(int(r['reported_days']), span.days)
        self.assertEqual(sum(int(r['reported_days']) for r in data), 4005)
        old, new, *rest = [r for r in data if r['reported_days']=='140']
        self.assertEqual(len(rest), 2)
        for key, expected in [('aklavik_daylight_hours',286), ('inuvik_daylight_hours',287),
                              ('aklavik_hours_if_counting_close_instead_of_open',288)]:
            self.assertEqual(round(Decimal(new[key])-Decimal(old[key])), expected)

    def test_two_clocks(self):
        data = rows(1,'cbc-starts.csv')
        cartoons = [r for r in data if r['show']=='Mini-Jon and Mini-Maple']
        saturday = [r for r in data if r['show']=='Unicorn Academy']
        self.assertEqual([len(cartoons),len(saturday)], [132,21])
        self.assertEqual(sum(r['Halifax_local']==r['Vancouver_local']=='07:00:00' for r in cartoons), 44)
        exceptions = [(r['date'],r['west_minus_east_clock_seconds']) for r in cartoons
                      if r['Halifax_local']!=r['Vancouver_local']]
        self.assertEqual(exceptions, [('2026-09-30','81')]*2)
        self.assertEqual(len({r['date'] for r in saturday}),8)
        self.assertTrue(all(r['Halifax_UTC']==r['Vancouver_UTC'] for r in saturday))
        greetings = [int(r['duration_seconds']) for r in rows(1,'september-30.csv')
                     if r['local_start']=='07:03:30']
        self.assertEqual(max(greetings)-min(greetings),81)

    def test_maintenance(self):
        data = rows(2,'city-elevator-checks.csv')
        def graded(r):
            return all(r[f'maintenance_{i}'] in ('1','2','3') for i in (1,2))
        self.assertEqual(sum(map(graded,data)),2111)
        self.assertEqual(sum(r['maintenance_1']==r['maintenance_2']=='3' for r in data),2032)
        intervals = rows(2,'elevator-intervals.csv')
        self.assertEqual([(int(r['minimum_whole_days']),int(r['addresses']),int(r['top_maintenance_both_times']))
                          for r in intervals],[(2,122,114),(7,97,89),(14,70,63),(30,23,18)])

    def test_sackville(self):
        data = rows(3,'bedford-days.csv')
        self.assertEqual(len(data),731)
        self.assertEqual([r['date'] for r in data if r['water_level_m']==r['flow_m3_s']==''],['2023-07-22'])
        a,b = [r for r in rows(3,'bedford-levels.csv') if r['local_datetime'].startswith('2023')]
        self.assertEqual(b['flag'],'Estimated')
        self.assertEqual(Decimal(b['water_level_m'])-Decimal(a['water_level_m']), Decimal('4.047'))
        self.assertEqual((date.fromisoformat(b['local_datetime'][:10])-date.fromisoformat(a['local_datetime'][:10])).days,49)
        fish = rows(3,'sackville-fish.csv')
        for value,year in [('', '2023'), ('0', '2025')]:
            self.assertEqual([r['year'] for r in fish if r['grilse_lt_63cm_by_oct31']==value],[year])

    def test_date_rules(self):
        data = rows(4,'plate-dates.csv')
        self.assertEqual(sum(r['in_plaskett_plates']=='yes' for r in data),19)
        for early,expected in [(True,[33,1,28]),(False,[11,50,21])]:
            group = [r for r in data if (r['printed_date']<'1925')==early]
            matches = [sum(r[test+'_test']=='match' for r in group)
                       for test in ['greenwich_noon','greenwich_midnight','vancouver_midnight']]
            self.assertEqual(matches,expected)
        a,b = [r for r in data if r['plate'] in ('7213','26649')]
        self.assertEqual(Decimal(b['hjd_minus_2400000'])-Decimal(a['hjd_minus_2400000']),5485)
