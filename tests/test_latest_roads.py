from pathlib import Path
import sys
import unittest
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
from latest_roads import roads


class RoadChanges(unittest.TestCase):
    def changes(self, count=111, scope='bc', hour=6):
        rows = [dict(count=count, scope=scope, capturedAt=f'2026-11-30T{hour:02}:00:00Z'),
                dict(count=100, scope='bc', capturedAt='2026-11-30T00:00:00Z')]
        return list(roads(lambda path: dict(captures=rows if path=='roadpulse/data/index.json' else [])))

    def test_scope_size_and_spacing(self):
        self.assertIn('100 to 111', self.changes()[0]['title'])
        self.assertIn('fell', self.changes(90)[0]['title'])
        self.assertFalse(self.changes(109))
        self.assertFalse(self.changes(0))
        self.assertFalse(self.changes(scope='changed'))
        self.assertFalse(self.changes(hour=12))
