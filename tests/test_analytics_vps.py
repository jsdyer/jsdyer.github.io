"""Run the standalone Linux service checks with isolated import paths."""
from pathlib import Path
import subprocess
import sys
import unittest


@unittest.skipUnless(sys.platform.startswith('linux'), 'VPS service runs on Linux')
class AnalyticsVPS(unittest.TestCase):
    def test_offline_suite(self):
        root = Path(__file__).resolve().parents[1] / 'services' / 'analytics-vps'
        run = subprocess.run([sys.executable, '-I', '-B', '-m', 'unittest', 'discover',
                              '-s', '.', '-p', 'test_*.py'], cwd=root, timeout=120,
                             capture_output=True, text=True)
        self.assertEqual(run.returncode, 0, run.stderr)
        self.assertNotIn('Ran 0 tests', run.stderr)
