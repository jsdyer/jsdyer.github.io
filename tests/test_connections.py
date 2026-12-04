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
from build import write_search_files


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
                for _, path in item['tools']:
                    self.assertIn(item['href'], [a['href'] for a in incoming[path.split('/')[1]]])

    def test_unknown_tool_cannot_be_published(self):
        with tempfile.TemporaryDirectory() as folder, self.assertRaisesRegex(ValueError, 'catalogue paths'):
            connections.write_connections(Path(folder), ROOT, [])
