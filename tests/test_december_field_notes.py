"""Check the dated comparisons without fetching live data during the build."""
from datetime import date
from decimal import Decimal
from pathlib import Path
from statistics import median
import csv
import json
import re
import unittest
from xml.etree import ElementTree

ROOT = Path(__file__).resolve().parents[1]
NOTES = ROOT / 'field-notes'
SLUGS = (
    'toronto-bike-share-world-series-game-7',
    'lost-villages-st-lawrence-island-names',
    'uda-r-corkum-1927-august-gale',
    'quebec-electricity-montreal-eclipse',
    'alberta-saskatchewan-corn-deliveries-harvest',
)


def rows(index, name):
    with (NOTES / SLUGS[index] / name).open(encoding='utf-8', newline='') as f:
        return list(csv.DictReader(f))


class PublicRecordStories(unittest.TestCase):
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

    def test_midnight(self):
        data = rows(0,'game7.csv')
        nights = rows(0,'midnights.csv')
        self.assertEqual(len({r['Toronto_date'] for r in nights}),365)
        activity = [int(r['citywide_starts_00_to_0059']) for r in nights]
        self.assertEqual(activity[:5],[2520,1353,1077,1060,1020])
        for r, count in zip(nights,activity):
            self.assertEqual(int(r['rank_descending']),1+sum(v>count for v in activity))
        city = 'citywide_trip_starts'
        station = 'Bremner_Rees_trip_starts'
        def bins(d, field):
            return [int(r[field]) for r in data if r['Toronto_date']==d]
        key = '2025-11-02'
        others = sorted({r['Toronto_date'] for r in data} - {key, '2025-11-01'})
        self.assertEqual((len(others),len(data)), (8,120))
        self.assertEqual(sum(bins(key,city)),2520)
        self.assertEqual(sum(bins(key,city)[4:8]),1315)
        self.assertEqual(median(sum(bins(d,city)) for d in others),445)
        self.assertEqual(sum(bins(key,station)),88)
        self.assertEqual(sum(sum(bins(d,station)) for d in others),26)

    def test_names(self):
        names = {x['CGNDB_key']: x for x in rows(1,'decisions.csv')}
        self.assertEqual(sum(x['feature']=='Island' for x in names.values()),16)
        intervals = []
        for r in rows(1,'offices.csv'):
            if r['event']=='closing' and r['matching_decision']:
                n=names[r['matching_decision']]
                self.assertEqual(n['name'],r['community']+' Island')
                intervals.append((date.fromisoformat(r['date'])-date.fromisoformat(n['decision_date'])).days)
        self.assertEqual(sorted(intervals),[277,385,405])

    def test_boxing_day_cover_and_establishment_are_distinct(self):
        events = {r['community']: (r['event'],r['date']) for r in rows(1,'offices.csv')}
        self.assertEqual(events['Wales'], ('closing','1957-12-26'))
        self.assertEqual(events['Ingleside'], ('opening','1957-12-27'))
        self.assertEqual(events['Dickinson’s Landing'], ('closing','1957-06-28'))
        page = (NOTES/SLUGS[1]/'index.html').read_text()
        note = page.split('id="ingleside">',1)[1].split('</aside>',1)[0]
        self.assertIn('520.pdf#page=17',note)
        self.assertIn('WALES · PM · DE 26 · 57',note)
        self.assertIn('1983-04-20.pdf#page=1',note)
        self.assertIn('IdNumber=21000',note)
        self.assertIn('521.pdf#page=8',page)

    def test_gale(self):
        ships = rows(2,'register-1927-08-24.csv')
        sable = [r for r in ships if r['place']=='Sable Island']
        self.assertEqual((len(ships),len(sable)), (13,5))
        self.assertEqual([r['vessel'] for r in sable if r['event']=='Unknown'],['Uda R. Corkum'])
        fixes = rows(2,'storm-1927-08.csv')
        self.assertEqual(len(fixes),89)
        self.assertEqual(min((int(r['km_from_sable_reference']),r['time_utc']) for r in fixes),
                         (364,'1927-08-25 03:00:00'))

    def test_eclipse(self):
        readings = rows(3,'april.csv')
        delta = sorted((abs(Decimal(r['hour_ending_16_MW'])-Decimal(r['hour_ending_15_MW'])),r['date_EDT'])
                       for r in readings)
        self.assertEqual(len(set(d for x,d in delta)),210)
        self.assertEqual(delta[1],(Decimal('2.73'),'2024-04-08'))
        self.assertEqual(next(r for r in delta if date.fromisoformat(r[1]).weekday()==0),delta[1])

    def test_corn(self):
        data = rows(4,'corn.csv')
        self.assertEqual(len(data),29)
        for province,expected in [('Alberta',2),('Saskatchewan',5)]:
            harvest, = [Decimal(r['tonnes']) for r in data if r['period']=='2021' and r['province']==province]
            deliveries = [Decimal(r['tonnes']) for r in data if r['period']=='2021-2022' and r['province']==province]
            self.assertEqual(sum(v>harvest for v in deliveries),expected)
