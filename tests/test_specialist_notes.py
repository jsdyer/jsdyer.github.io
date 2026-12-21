"""Check the specialist Field Notes without fetching live data during the build."""
from datetime import date
from itertools import combinations
from pathlib import Path
import csv
import json
import re
import unittest
from xml.etree import ElementTree

ROOT = Path(__file__).resolve().parents[1]
NOTES = ROOT / 'field-notes'
SLUGS = (
    'london-stamp-packet-2',
    'comox-herring-three-beaches',
    'fredericton-wilmot-polaris',
    'healey-falls-lock-map',
    'fredericton-flippins-trackball',
)


def rows(index, name):
    with (NOTES / SLUGS[index] / name).open(encoding='utf-8', newline='') as f:
        return list(csv.DictReader(f))


class SpecialistNotesTests(unittest.TestCase):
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
                self.assertIn(url+path.name, [d['distribution']['contentUrl'] for d in article['hasPart'] if 'distribution' in d])
            self.assertIn('By Jeffrey Dyer', page)
            self.assertIn('id="sources"', page)
            image = (NOTES/slug/'share.png').read_bytes()
            self.assertGreater(len(image), 15000)
            self.assertEqual([int.from_bytes(image[j:j+4], 'big') for j in (16,20)], [1200,630])
            pdf, = (NOTES/slug).glob('*.pdf')
            self.assertGreater(pdf.stat().st_size, 20000)
            self.assertTrue(pdf.read_bytes().startswith(b'%PDF-'))
            self.assertIn(f'href="{pdf.name}" download', page)
            self.assertIn(f'href="{slug}/{pdf.name}"', (NOTES/'index.html').read_text())
            self.assertEqual([r['url'] for r in article['hasPart'] if r['@type']=='LearningResource'],
                             [url+pdf.name])

    def test_stamp_orders(self):
        data = rows(0,'staebler-packets.csv')
        shelf = json.loads((NOTES/SLUGS[0]/'staebler-shelf.json').read_text())['entries']
        self.assertEqual(len({e['id'] for e in shelf}),44)
        self.assertEqual(len(data),44)
        editions = {(r['edition'],int(r['packet'])):
                    (int(r['price_cents']), int(r['advertised_count'])) for r in data}
        self.assertEqual([i for i in range(1,23) if editions['January',i] == editions['March',i]], [22])
        def total(edition, numbers):
            return tuple(map(sum, zip(*(editions[edition,n] for n in numbers))))
        self.assertEqual(total('March',[2,4,14,15]), (70,85))
        orders = rows(0,'staebler-orders.csv')
        self.assertEqual(len(orders),1080)
        scores = []
        for r in orders:
            packets = tuple(map(int,r['packet_numbers'].split()))
            self.assertIn(2,packets)
            self.assertTrue(len(packets)>=3 and len(set(packets))==len(packets))
            cents, count = total('January',packets)
            self.assertEqual((int(r['subtotal_cents']),int(r['advertised_sum'])),(cents,count))
            scores.append((count,cents))
        self.assertEqual(sum(c<=100 for _,c in scores),455)
        self.assertEqual(sum(c==100 for _,c in scores),15)
        self.assertEqual(max(s for s in scores if s[1]<=100),(470,97))
        self.assertEqual(max(s for s in scores if s[1]==100),(295,100))
        self.assertEqual(max(scores),(521,117))
        self.assertEqual(max(s for s in scores if s[1]==120),(500,120))

    def test_three_lines(self):
        data = rows(1,'comox-march.csv')
        self.assertEqual([int(r['point_to_line_m']) for r in data],[510,528,16])
        offsets = [(date.fromisoformat(r['first_sign_date'])-date.fromisoformat(r['dfo_start'])).days
                   for r in data]
        self.assertEqual(offsets,[-2,0,2])
        seasons = rows(1,'comox-seasons.csv')
        self.assertEqual(len(seasons),18)
        self.assertEqual(sum(int(r['spread_days'])==0 for r in seasons),4)
        self.assertEqual(max((int(r['spread_days']),r['season']) for r in seasons),(14,'2012'))
        places = rows(1,'comox-names.csv')
        self.assertEqual([round(float(r['point_to_point_m'])) for r in places
                          if r['dfo_code']=='1854'],[48,339,655,1205])

    def test_object_d(self):
        skies = rows(2,'polaris.csv')
        self.assertEqual([int(r['sample_utc'][:4]) for r in skies],[*range(1852,1975),2026])
        for r in skies:
            gap = 2+57/60+8/3600-float(r['west_of_north_deg'])
            self.assertAlmostEqual(gap,float(r['gap_deg']),places=5)
            self.assertGreater(gap,0.82)
        self.assertEqual([round(float(r['gap_deg']),2) for r in skies
                          if r['sample_utc'][:4] in ('1852','1874','1974','2026')],[0.83,1,1.73,2.06])

    def test_lifts(self):
        stations = rows(3,'campbellford-locks.csv')
        rises = [float(r['chart_lift_m']) for r in stations]
        self.assertEqual(rises[0],sum(rises[1:3]))
        self.assertEqual(round(sum(rises[3:])/0.3048,1),75.8)
        self.assertEqual(round(float(stations[-1]['station_page_m'])/0.3048),27)
        self.assertEqual(round(rises[-1]/0.3048),54)
        maps = rows(3,'healey-map.csv')
        self.assertEqual([m['print_year'] for m in maps],['1933','1941'])
        for r in maps:
            self.assertEqual(r['survey_year'],'1931')
            self.assertEqual(int(r['mccann_ft'])-int(r['dorrie_ft']),76)
        self.assertTrue((NOTES/SLUGS[3]/'healey-1933.jpg').read_bytes().startswith(b'\xff\xd8'))

    def test_pinball_pairs(self):
        titles = rows(4,'flippins-quiz.csv')
        self.assertEqual([r['title'] for r in titles if r['year']=='1982'],['Millipede'])
        pairs = [(a,b) for a,b in combinations(titles,2) if a['year']!=b['year']]
        self.assertEqual(len(pairs),22)
        self.assertEqual(sum((a['manufacturer']=='Atari')!=(b['manufacturer']=='Atari') for a,b in pairs),10)
        parts = rows(4,'atari-trackballs.csv')
        a,b = [{r[k] for r in parts} for k in ('centipede_mini','millipede_midi')]
        self.assertEqual((len(a),len(b),len(a & b),len(a | b)),(15,15,9,21))
        self.assertIn('035937-01',a & b)
        self.assertIn('038043-01',b - a)
        self.assertIn('035931-01',a - b)
