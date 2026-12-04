from pathlib import Path
from tempfile import TemporaryDirectory
from xml.etree import ElementTree as ET
import json
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/'scripts'))
import collect_latest
import latest_preview


class LatestPreview(unittest.TestCase):
    def test_every_collector_has_a_topic(self):
        self.assertEqual(set(collect_latest.SOURCES), set(latest_preview.TOPIC))

    def test_offline_edition_escapes_records_and_separates_rss_and_event_dates(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root/'templates').symlink_to(ROOT/'templates', target_is_directory=True)
            (root/'data').mkdir()
            checked = '2026-12-04T20:00:00Z'
            row = dict(id='item-demo', tool='bidwindow', when='2026-12-03', first=checked,
                       title='A & B <example>', detail='Record', kind='Tender', weight=2,
                       url='/bidwindow/?a=1&b=2', publisher='CanadaBuys', source='https://example.org/')
            data = dict(checked=checked, items=[row], sources={'bidwindow':dict(ok=checked,failed=False)})
            (root/'data/latest.json').write_text(json.dumps(data))
            home = latest_preview.build(root, root, [dict(id='bidwindow', title='Bid Window')])
            folder = root/'latest'
            for html in [home, (folder/'index.html').read_text()]:
                self.assertIn('A &amp; B &lt;example&gt;', html)
                self.assertIn('/v2/latest/#item-demo', html)
                self.assertIn('3 Dec 2026', html)
            self.assertEqual(json.loads((folder/'status.json').read_text())['successful'], 1)
            rss = ET.parse(folder/'feed.xml').find('channel/item')
            self.assertEqual(rss.findtext('title'), row['title'])
            self.assertIn('04 Dec 2026', rss.findtext('pubDate'))
            self.assertIn('3 Dec 2026', rss.findtext('description'))
            self.assertEqual(rss.findtext('link'), 'https://coolcode.ca'+row['url'])
