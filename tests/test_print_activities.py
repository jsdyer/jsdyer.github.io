"""Check the December 21 activities without fetching live data during the build."""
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
    'halifax-fungi-and-rain',
    'rail-crossings-one-map-pin',
    'newfoundland-radio-shack-model-100',
    'anne-murray-two-voices',
    'montreal-cinema-beaubien-parks',
)


def rows(index, name):
    with (NOTES / SLUGS[index] / name).open(encoding='utf-8', newline='') as f:
        return list(csv.DictReader(f))


class PrintActivityTests(unittest.TestCase):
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

    def test_fungi_days(self):
        records = rows(0, 'halifax-fungi.csv')
        self.assertEqual(len({r['date'] for r in records}), 276)
        for wet, expected in [(True,(93,118,60)), (False,(183,113,113))]:
            days = [r for r in records if (Decimal(r['rain_mm'])>0) == wet]
            self.assertEqual((len(days), sum(int(r['fungi_records']) for r in days),
                              sum(int(r['records_without_matches']) for r in days)), expected)
        for month, remaining in [('2024-09',19), ('2025-09',35)]:
            totals = [int(r['fungi_records']) for r in records if r['date'].startswith(month)]
            self.assertEqual(sum(totals)-max(totals), remaining)

    def test_pins_and_numbers(self):
        records = rows(1,'crossing-points.csv')
        ontario = [r for r in records if r['province']=='ON']
        for data, size, reports, points, pairs in [(records,293,289,278,4),(ontario,78,76,76,2)]:
            by_pin, by_number = {}, {}
            for r in data:
                pin = (r['report_lat'],r['report_lon'])
                by_pin.setdefault(pin,set()).add(r['crossing'])
                by_number.setdefault(r['crossing'],set()).add(pin)
            self.assertEqual(len(data),size)
            self.assertEqual(len({r['occurrence'] for r in data}),reports)
            for groups in (by_pin,by_number):
                self.assertEqual(len(groups),points)
                self.assertEqual(sum(len(g)==2 for g in groups.values()),pairs)

    def test_two_portables(self):
        ads = rows(2,'radio-shack.csv')
        first, second = [[Decimal(r['cad']) for r in ads if r['product'].startswith('Model 100')
                          and r['issue_date'].startswith(year)] for year in ('1983','1985')]
        self.assertEqual([b-a for (a,b) in (first,second)], [300,300])
        self.assertEqual([a-b for a,b in zip(first,second)], [700,700])
        self.assertEqual(first[0]-sum(second),1)
        for r in rows(2,'computer-budgets.csv'):
            budget = first[0]*Decimal(r['cpi_sum_1985'])/Decimal(r['cpi_sum_1983'])
            self.assertEqual(round(budget,2), Decimal(r['budget_cad']))
            self.assertEqual(round(budget,2)-sum(second)-Decimal('89.95'), Decimal(r['standard_left_cad']))

    def test_credits_and_dates(self):
        top = [r for r in rows(3,'rpm-1979.csv') if r['rank']=='1']
        dates = [date.fromisoformat(r['issue']) for r in top]
        self.assertEqual((len(top),len({r['chart'] for r in top}),(max(dates)-min(dates)).days),(7,3,56))
        self.assertEqual({r['catalogue'] for r in top},{'Capitol 4675-F'})
        credits = rows(3,'anne-murray.csv')
        self.assertEqual(len(credits),19)
        self.assertEqual({r['release_date'] for r in credits},{'1982-09-10'})
        self.assertEqual([r['isrc'] for r in credits if r['cancon']=='No'],['CAE150700120'])

    def test_park_names(self):
        park_rows = rows(4,'park-names.csv')
        self.assertEqual(len(park_rows),893)
        self.assertEqual(len({r['title'] for r in park_rows}),875)
        self.assertEqual(len({r['title'] for r in park_rows if int(r['rows_with_title'])>1}),16)
        pins = rows(4, 'park-distances.csv')
        self.assertEqual([int(r['direct_metres']) for r in pins if r['a_name']=='Cinéma Beaubien'],
                         [104,592,3796])
        self.assertEqual([r['direct_metres'] for r in pins if r['a_name'].startswith('Parc Beaubien')],
                         ['4366'])
