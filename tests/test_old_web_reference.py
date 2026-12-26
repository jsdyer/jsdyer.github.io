"""Tiny offline fixtures for the old web reference importer."""
from io import BytesIO
from pathlib import Path
import sys
import unittest
from zipfile import ZipFile

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts' / 'old_web'))
from prepare_reference import DISK_BYTES, GAMES, THEMES, emoji, formats, neighbourhoods


class ReferenceTests(unittest.TestCase):
    def test_disk_boundary_and_directory_totals(self):
        payload = BytesIO()
        with ZipFile(payload, 'w') as z:
            z.writestr('allmods.txt', f'{DISK_BYTES}\tNew Format/a/file\n'
                                      f'{DISK_BYTES + 1}\tNew Format/b/file\n16\tAnother/c/file\n')
        self.assertEqual(formats(payload), [
            dict(name='New Format', count=2, bytes=2915329, median=1457664.5,
                 min=1457664, max=1457665, fit=1),
            dict(name='Another', count=1, bytes=16, median=16, min=16, max=16, fit=1),
        ])

    def test_source_sequences_and_blanks(self):
        names = '0031;DIGIT ONE;Nd\n20E3;COMBINING ENCLOSING KEYCAP;Me'
        row, = emoji('# comment\n0031 20E3;F987;;F7C6\n', names)
        self.assertEqual(row['glyph'], '1\u20e3')
        self.assertEqual(row['name'], 'DIGIT ONE + COMBINING ENCLOSING KEYCAP')
        self.assertEqual(row['kddi'], '')
        self.assertEqual(row['softbank'], 'F7C6')
        with self.assertRaises(ValueError):
            emoji('0031 20E3;;;\n', names)

    def test_only_indexed_groups_survive(self):
        home = '<a href="http://oocities.com/timessquare/">TimesSquare</a>'
        for root in THEMES:
            if root != 'TimesSquare':
                slug = root.lower()
                home += (f'<div class="geo-row"><span class="geo-root"><a href="/{slug}">{root}</a></span>'
                         f'<a href="/{slug}/bay">Bay</a> <a href="/{slug}/bay">Bay</a></div>')
        games = ''.join(f'<a href="{g}/">{g}/</a>' for g in [*GAMES, '1234', 'Other', 'img'])
        rows = {r['slug']: r for r in neighbourhoods(home, games)}
        self.assertEqual(rows['area51']['groups'], ['Bay'])
        self.assertEqual(rows['timessquare']['groups'], GAMES)
        with self.assertRaises(ValueError):
            neighbourhoods(home, '<a href="Other/">Other</a>')


if __name__ == '__main__':
    unittest.main()
