import json
from pathlib import Path
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'scripts'))
import connections
import tool_finder
import tool_paths


class ToolPaths(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tools = json.loads((ROOT / 'data/tools.json').read_text())
        cls.browser = {t['id']: t for t in cls.tools if t['access'] == 'browser'}

    def test_catalogue_coverage_and_safe_destinations(self):
        groups = tool_paths.paths(ROOT, self.tools)
        self.assertEqual({t['id'] for t in self.tools} | {'directory'}, {key for keys in groups.values() for key in keys})
        for label, keys in groups.items():
            self.assertGreaterEqual(len(self.browser.keys() & set(keys)), 2, label)
        html = tool_paths.directory(ROOT, self.tools)
        self.assertEqual(html.count('</script>'), 1)
        payload = json.loads(html.split('id="path-data">')[1].split('</script>')[0])
        self.assertEqual(payload[1], groups)
        self.assertEqual(payload[0]['directory'][:2], ['Community Directory', '/directory/'])
        for t in self.tools:
            name, href, hint, install = payload[0][t['id']]
            self.assertTrue(name and hint)
            self.assertEqual(install, t['access'] == 'install')
            if install:
                self.assertTrue(href.startswith('https://github.com/jsdyer/'))
            else:
                self.assertEqual(href, '/' + t['id'] + '/')

    def test_only_reviewed_neighbours_in_footer_and_senders_first(self):
        examples = connections.handoffs(ROOT, self.tools)
        reviewed = tool_paths.links(ROOT, self.tools, examples)
        order = list(self.browser)
        picks = tool_finder.suggestions(self.browser, {}, reviewed)
        for key in order:
            weights = reviewed[key]
            count = min(3, len(weights.keys() & self.browser.keys()))
            shown = [order[i] for i in picks[key][:count]]
            self.assertGreater(count, 0, key)
            self.assertNotIn(key, shown)
            self.assertEqual(len(set(shown)), count)
            self.assertEqual([weights[x] for x in shown],
                             sorted((v for k,v in weights.items() if k in self.browser), reverse=True)[:count])
        self.assertEqual(reviewed['photolab']['arttimeline'], 3)

    def test_reject_broken_groups_and_redirects(self):
        with tempfile.TemporaryDirectory() as base:
            root = Path(base)
            path = root / 'connections/paths.json'
            path.parent.mkdir()
            for bad in ['{"A":["photolab"]}', '{"A":["photolab","unknown"]}',
                        '{"A":["photolab","photolab"]}',
                        '{"A":["photolab","arttimeline"],"B":["arttimeline","photolab"]}',
                        '{"A":["photolab","arttimeline"],"A":["priceatlas","datadrawer"]}']:
                path.write_text(bad)
                with self.assertRaises(ValueError):
                    tool_paths.paths(root, self.tools)
            path.write_text('{"A":["photolab","arttimeline"]}')
            for url in ['//redirect.example/', '/photolab/../admin/', '/wrong/']:
                with self.assertRaises(ValueError):
                    tool_paths.directory(root, [dict(self.browser['photolab'], url=url), self.browser['arttimeline']])
            safe = tool_paths.directory(root, [dict(self.browser['photolab'],task_label='</script>'), self.browser['arttimeline']])
            self.assertEqual(safe.count('</script>'), 1)
