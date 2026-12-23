"""Recalculate the Vancouver Field Note from the quiz's public aggregate edition."""
import json
import re
import unittest
from pathlib import Path
from xml.etree import ElementTree

ROOT = Path(__file__).resolve().parents[1]
SLUG = 'vancouver-web-archive-april-2017'
NOTES = ROOT / 'field-notes'
URL = f'https://coolcode.ca/field-notes/{SLUG}/'
PAGE = (NOTES / SLUG / 'index.html').read_text(encoding='utf-8')
CRAWL = json.loads((ROOT / 'facts/inputs/vancouver-web-2019.json').read_text(encoding='utf-8'))


class VancouverNoteTests(unittest.TestCase):
    def test_discovery_and_source(self):
        article, crumbs = json.loads(re.search(r'application/ld\+json">(.*?)</script>', PAGE)[1])
        self.assertEqual(article['url'], URL)
        self.assertEqual(crumbs['itemListElement'][-1]['item'], URL)
        self.assertEqual(article['image'], URL + 'share.png')
        self.assertTrue((NOTES / SLUG / 'share.png').is_file())
        links = ElementTree.parse(NOTES / 'feed.xml').findall('channel/item/link')
        self.assertEqual([link.text for link in links].count(URL), 1)
        self.assertIn(f'href="{SLUG}/#experiment"', (NOTES / 'index.html').read_text())
        self.assertIn(f'"slug": "{SLUG}"', (ROOT / 'data/topics.json').read_text())
        for uri in ('/facts/vancouver-web/', '/facts/quiz/?topic=vancouver-web', '/archiveweight/',
                    '/webhistory/#vancouver', '/webhistory/?view=files#vancouver',
                    '/webhistory/vancouver-crawl.json', f'https://archive-it.org/collections/{CRAWL["collection"]}'):
            self.assertIn(f'href="{uri}"', PAGE)

    def test_two_denominators(self):
        dates = CRAWL['revisitDates']
        days = dates['2017-04-20'], dates['2017-04-21']
        total = CRAWL['recordTypes']['revisit']
        self.assertEqual(sum(dates.values()), total)
        by_year = [sum(n for k, n in dates.items() if k.startswith(year)) for year in ('2017', '2018', '2019')]
        for n in by_year:
            self.assertIn(f'{n:,}', PAGE)
        self.assertIn(f'{total // 2 - sum(days):,} records short', PAGE)
        views = re.findall(r'<div data-choice="[^"]+">(.*?)</dl>', PAGE, re.S)
        self.assertEqual(len(views), 2)
        for view, denom in zip(views, (total, by_year[0])):
            expected = [*days, denom - sum(days)]
            self.assertEqual(re.findall(r'flex:(\d+)', view), [str(n) for n in expected])
            self.assertEqual(re.findall(r'<dd>([^<]+)</dd>', view), [f'{n:,}' for n in expected])
            self.assertIn(f'{sum(days) / denom:.1%}', view)
            self.assertIn(f'{sum(days):,} of {denom:,}', view)

    def test_file_direction_and_missing_files(self):
        pairs = CRAWL['revisitIDs']['filePairs']
        same = sum(row.get(i, 0) for i, row in pairs.items())
        total = sum(sum(row.values()) for row in pairs.values())
        row = pairs['4']
        self.assertIn(f'{total:,} matches', PAGE)
        self.assertIn(f'{same:,} stayed in the same file', PAGE)
        self.assertIn(f'{row["2"]:,} of the {total - same:,}', PAGE)
        self.assertIn(f'{sum(row.values()):,} ID matches', PAGE)
        self.assertIn(f'Just {row["4"]:,}.', PAGE)
        self.assertIn(f'{sum(row.values()) - row["4"]:,} matches in five other files', PAGE)
        self.assertEqual(len(row.keys() - {'4'}), 5)
        self.assertIn(f'{row["4"] + row["2"]:,} matches', PAGE)
