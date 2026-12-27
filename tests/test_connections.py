import json
from pathlib import Path
import re
import sys
import tempfile
import unittest
from xml.etree import ElementTree

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'scripts'))
import connections
from build import write_search_files, write_topics


class Connections(unittest.TestCase):
    def test_public_guides_are_linked_indexable_and_offline_buildable(self):
        tools = json.loads((ROOT / 'data/tools.json').read_text())
        items = connections.guides(ROOT)
        self.assertGreaterEqual(len(items), 9)
        with tempfile.TemporaryDirectory() as folder:
            stage = Path(folder)
            (stage / 'CNAME').write_text('coolcode.ca')
            connections.write_connections(stage, ROOT, tools)
            write_search_files(stage, tools)
            locations = [node.text for node in ElementTree.parse(stage / 'sitemap-pages.xml').findall('.//{*}loc')]
            hub = (stage / 'connections/index.html').read_text()
            incoming = connections.related(ROOT)
            for path in ['/connections/', *(i['href'] for i in items)]:
                url = 'https://coolcode.ca' + path
                page = (stage / path.strip('/') / 'index.html').read_text()
                self.assertEqual(locations.count(url), 1)
                self.assertIn(f'rel="canonical" href="{url}"', page)
                self.assertNotIn('noindex', page)
                schema = json.loads(re.search(r'application/ld\+json">(.*?)</script>', page)[1])
                self.assertEqual(schema['url'], url)
                self.assertEqual(schema['breadcrumb']['itemListElement'][-1]['item'], url)
            for item in items:
                self.assertIn('href="' + item['href'] + '"', hub)
                folder = stage / item['href'].strip('/')
                self.assertTrue((folder / 'app.js').is_file())
                self.assertFalse((folder / 'info.json').exists())
                if item['slug'] == 'bill-votes':
                    page = (folder / 'index.html').read_text()
                    self.assertIn('/votes/45/1/33', page)
                    self.assertIn('/votes/45/1/34', page)
                    self.assertFalse((folder / 'example.html').exists())
                for _, path in item['tools']:
                    self.assertIn(item['href'], [a['href'] for a in incoming[path.split('/')[1]]])

    def test_project_comparisons_link_both_tools_without_copying_pages(self):
        tools = json.loads((ROOT / 'data/tools.json').read_text())
        by_url = {t['url']: t for t in tools}
        related = connections.related(ROOT)
        with tempfile.TemporaryDirectory() as folder:
            stage = Path(folder)
            connections.write_connections(stage, ROOT, tools)
            hub = (stage / 'connections/index.html').read_text()
            for item in connections.comparisons(ROOT):
                if 'slug' in item:
                    continue
                href = item['href']
                self.assertIn(f'href="{href}"', hub)
                self.assertFalse((stage / href.strip('/')).exists())
                for _, path in item['tools']:
                    self.assertIn(href, [a['href'] for a in related[path.strip('/')]])
                    if href.startswith(path):
                        self.assertIn(href, [path+c['path'] for c in by_url[path]['use_cases']])

    def test_topics_offer_a_shared_explorer_once_when_both_tools_appear(self):
        tools = json.loads((ROOT / 'data/tools.json').read_text())
        with tempfile.TemporaryDirectory() as folder:
            stage = Path(folder)
            write_topics(stage, tools, ROOT)
            def links(slug):
                return (stage / 'topics' / slug / 'index.html').read_text().count(
                    'href="/connections/bill-votes/"')
            self.assertEqual(links('canadian-public-disclosures'), 1)
            self.assertEqual(links('canadian-health-records'), 0)
            health = (stage / 'topics/canadian-health-records/index.html').read_text()
            for path in ('care-types/', 'inspections/ns-care-wllg/', 'communities/'):
                self.assertEqual(health.count(f'href="/carehomeatlas/{path}"'), 1)

    def test_topic_connections_are_crawlable_without_script(self):
        tools = json.loads((ROOT / 'data/tools.json').read_text())
        with tempfile.TemporaryDirectory() as folder:
            stage = Path(folder)
            write_topics(stage, tools, ROOT)
            topics = json.loads((ROOT / 'data/topics.json').read_text())
            for slug, topic in topics.items():
                page = (stage / 'topics' / slug / 'index.html').read_text()
                self.assertEqual(page.count('class="guide-pair"'), int('handoff' in topic), slug)
            for slug, source, target in [
                    ('canadian-jobs-and-pay', '/paygrid/ec-06/', '/federalcompetitions/classifications/ec-06/'),
                    ('canadian-money-calculators', '/wagewindow/#raise-form', '/paygrid/as-05/'),
                    ('canadian-imports-and-exports', '/importtrail/records/hs-440131/', '/exportneighbours/markets/bc-hs440131/'),
                    ('canadian-business-research', '/dutycheck/?code=03011900#lookup', '/importtrail/records/hs-030119/')]:
                page = (stage / 'topics' / slug / 'index.html').read_text()
                pair = page.split('class="guide-pair"')[1].split('</aside>')[0]
                self.assertEqual(re.findall(r'<a href="([^"]+)"', pair), [source, target])
                self.assertNotIn('nofollow', pair)

    def test_worth_it_guide_links_directly_to_worked_examples(self):
        tools = json.loads((ROOT / 'data/tools.json').read_text())
        with tempfile.TemporaryDirectory() as folder:
            stage = Path(folder)
            write_topics(stage, tools, ROOT)
            guide = (stage / 'topics/is-it-worth-it/index.html').read_text()
            self.assertIn('<link rel="canonical" href="https://coolcode.ca/topics/is-it-worth-it/">', guide)
            self.assertIn('href="/assets/worth-it.css"', guide)
            self.assertNotIn('{{', guide)
            main = guide.split('<article class="choices">')[1].split('</article>')[0]
            self.assertCountEqual(re.findall(r'<h2><a href="([^"]+)"', main), [
                '/internetbills/plancost/phone-deal/', '/fuelwindow/gas-detour/',
                '/accountcheck/savings-promo/', '/basketmath/second-grocery-stop.html'])
            self.assertNotIn('/internetbills/plancost/internet-promotion/', main)

    def test_handoffs_are_direct_local_examples_with_real_tool_ids(self):
        tools = json.loads((ROOT / 'data/tools.json').read_text())
        rows = connections.handoffs(ROOT, tools)
        section = connections.handoff_section(rows)
        self.assertGreaterEqual(len(rows), 7)
        self.assertIn('/internetbills/#service=mobile&amp;level=4&amp;region=Canada&amp;year=2025', section)
        self.assertIn('/arttimeline/#colour=487189', section)
        self.assertIn('/meetbytime/?stop=8640&amp;b=1074', section)
        self.assertIn('standard=1714', section)
        self.assertIn('/dutycheck/?q=090111', section)
        self.assertIn('industry=7225&amp;a=5915004&amp;b=5915022', section)
        self.assertIn('/importtrail/records/hs-040900/2023/', section)
        self.assertIn('product=v1353834290&amp;areas=CA%2CBC%2CON%2CNS', section)
        self.assertIn('id=processed&amp;from=2023-03&amp;to=2025-03', section)
        for row in rows:
            self.assertIn('id="pass-' + row['id'] + '"', section)
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / 'connections' / 'handoffs.json'
            path.parent.mkdir()
            for url in ['//external.example/', '/arttimeline/../admin/', '/missing/', 'https://external.example/arttimeline/']:
                path.write_text(json.dumps([dict(rows[0], to=url)]))
                with self.assertRaises(ValueError):
                    connections.handoffs(Path(tmp), tools)

    def test_unknown_tool_cannot_be_published(self):
        with tempfile.TemporaryDirectory() as folder, self.assertRaisesRegex(ValueError, 'catalogue paths'):
            connections.write_connections(Path(folder), ROOT, [])
