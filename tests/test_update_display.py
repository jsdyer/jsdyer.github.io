import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'scripts'))
import update_display as ui


class UpdateDisplayTests(unittest.TestCase):
    def setUp(self):
        self.tool = dict(id='demo', title='Demo & sample', url='/demo/',
                         data_info=dict(detail='Selected records', probes=[
                             dict(label='Checked', value='2026-12-04 09:15 UTC'),
                             dict(label='Filing years', value='2022–2024')]))
        self.change = dict(date='2026-11-12', url='https://github.com/jsdyer/demo/commit/' + 'c' * 40)
        self.changes = {'demo': self.change}

    def test_check_does_not_advance_the_tool_date(self):
        code, data = ui.stamps(self.tool, self.changes)
        self.assertIn('12 Nov 2026', code)
        self.assertIn('4 Dec 2026 09:15 UTC', data)
        self.assertIn('More dates', data)
        self.assertIn('12 Nov 2026', ui.home_stamp(self.changes, [self.tool]))
        self.assertEqual(ui.stamps(self.tool, {})[0], '')
        self.assertNotIn('2026', ui.home_stamp({}, [self.tool]))

    def test_history_has_provenance_ranges_and_retained_warnings(self):
        probe = self.tool['data_info']['probes'][0]
        probe.update(unavailable=True, notice='Earlier copy <retained>')
        html = ui.entry(self.tool, self.change)
        for part in ('2022–2024', 'last known', '&lt;retained&gt;', 'Demo &amp; sample', self.change['url']):
            self.assertIn(part, html)
        with self.assertRaises(ValueError):
            ui.entry(self.tool, dict(self.change, url='javascript:void(0)'))

    def test_direct_links_and_undated_tools_work_without_scripts(self):
        other = dict(id='other', title='Another', url='/other/', data_info=dict(detail='Local calculation'))
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / 'data').mkdir()
            (root / 'templates').mkdir()
            (root / 'templates/updates.html').write_text('{{ENTRIES}}')
            (root / 'data/tool-changes.json').write_text(json.dumps(self.changes))
            ui.write_updates(root, root, [other, self.tool])
            page = (root / 'updates/index.html').read_text()
            self.assertLess(page.index('id="demo"'), page.index('id="other"'))
            self.assertIn('No dated change', page)
            self.assertIn('/updates/#demo', ui.stamp_link('demo', ui.stamps(self.tool, self.changes)))
