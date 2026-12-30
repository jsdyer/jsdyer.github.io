import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'scripts'))
from audit_live_dependencies import inventory

WORKER = "const monitoredRoutes = new Set(['/api/sample/search']);"
TABLE = """<!-- routes:start -->
| Tool ID | Shared Worker | Browser lookup | Reviewed flow |
| --- | --- | --- | --- |
| one | sample | Example | Mixed source |
| two | - | - | Local import |
<!-- routes:end -->"""


def tool(key, mode, access='browser'):
    return dict(id=key, title=key, access=access, data_info=dict(mode=mode))


class LiveDependencyTests(unittest.TestCase):
    def setUp(self):
        self.tools = [tool('one', 'live'), tool('two', 'mixed'), tool('three', 'snapshot'),
                      tool('four', 'live', 'install')]

    def test_unreviewed_is_distinct_from_reviewed_without_live_lookup(self):
        rows = list(inventory(self.tools, TABLE, WORKER))
        self.assertEqual({r['id']: r['channel'] for r in rows},
                         {'one': 'both', 'two': 'no_live_lookup_seen', 'three': 'unreviewed'})

    def test_one_tool_can_use_two_monitored_groups(self):
        table = TABLE.replace('| sample |', '| sample, extra |')
        worker = WORKER.replace("'/api/sample/search'", "'/api/sample/search','/api/extra/search'")
        self.assertEqual(next(inventory(self.tools, table, worker))['channel'], 'both')
        with self.assertRaisesRegex(ValueError, 'Worker groups'):
            list(inventory(self.tools, table, WORKER))

    def test_new_live_tools_require_review(self):
        for mode in ('live', 'mixed'):
            with self.subTest(mode=mode), self.assertRaisesRegex(ValueError, 'Missing'):
                list(inventory(self.tools + [tool('new', mode)], TABLE, WORKER))

    def test_duplicate_unknown_or_malformed_reviews_fail(self):
        for name in ('one', 'obsolete', 'bad | row'):
            with self.subTest(name=name), self.assertRaises(ValueError):
                list(inventory(self.tools, TABLE.replace('| two |', f'| {name} |'), WORKER))

    def test_worker_route_group_drift_fails(self):
        with self.assertRaisesRegex(ValueError, 'Worker groups'):
            list(inventory(self.tools, TABLE, WORKER.replace('sample/', 'renamed/')))

    def test_catalogue_and_worker_match_review(self):
        rows = inventory(
            json.loads((ROOT / 'data/tools.json').read_text(encoding='utf-8')),
            (ROOT / 'docs/live-dependency-inventory.md').read_text(encoding='utf-8'),
            (ROOT / 'services/cloudflare-visitor/worker.template.js').read_text(encoding='utf-8'))
        channels = {r['id']: r['channel'] for r in rows}
        self.assertEqual(channels['inspectiontrail'], 'worker')
        self.assertEqual(channels['maplelabel'], 'both')
        self.assertEqual(channels['marketshadows'], 'browser')
        self.assertEqual(channels['corporateghosts'], 'both')
