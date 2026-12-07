import json
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'scripts'))
from directory_notes import context, read_notes, static_details


class DirectoryNotesTests(unittest.TestCase):
    def test_entire_preview_directory_has_short_invitations_and_tool_feedback(self):
        tools = json.loads((ROOT / 'data/tools.json').read_text())
        notes = read_notes(ROOT, tools)
        for tool in tools:
            with self.subTest(tool=tool['id']):
                note = context(tool, notes.get(tool['id']))
                self.assertTrue(note['intro'].strip())
                self.assertLessEqual(len(note['intro']), 160)
                self.assertNotIn('**', note['intro'])
                self.assertEqual(note['code'], tool['source'])
                self.assertEqual(note['inputs'], tool['data_info']['detail'])
                self.assertEqual(note['feedback'], 'https://coolcode.ca/report/?tool=' + tool['id'])

    def test_new_tool_gets_a_guide_intro_and_honest_last_known_date(self):
        item = {'id': 'example', 'description': 'Read the records.',
                'source': 'https://github.com/jsdyer/example',
                'readme': {'note': 'Compare **July** in Langley with the same month in Halifax. Open the source.'},
                'data_info': {'detail': 'Inputs from A & B', 'probes': [
                    {'label': 'File checked', 'value': '2026-11-02', 'unavailable': True}]}}
        note = context(item)
        self.assertEqual(note['intro'], 'Compare July in Langley with the same month in Halifax.')
        html = static_details({**item, **note})
        self.assertIn('File checked · 2026-11-02 (last known, check unavailable)', html)
        self.assertIn('Inputs from A &amp; B', html)
        self.assertIn('report/?tool=example', html)
        self.assertIn('href="https://github.com/jsdyer/example"', html.split('<details')[0])
