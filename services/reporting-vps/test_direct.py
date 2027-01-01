import hashlib
from pathlib import Path
import stat
import tempfile
import unittest
from unittest.mock import patch

import direct


class Direct(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = Path(tmp.name)
        runtime = root / 'runtime'
        runtime.mkdir(mode=0o700)
        self.target = runtime / 'reach'
        for name in ('visitor', 'robot', 'inbox'):
            (root / name).write_bytes(b'independent-'+name.encode())
        (runtime / 'visitor').touch(mode=0o400)
        self.enterContext(patch.multiple(direct, CONFIG=root, DATA=root))
        self.enterContext(patch.object(direct.cutover, 'state', return_value=root.stat()))
        self.health = self.enterContext(patch.object(direct.cutover, 'healthy', return_value={'phase': 'live'}))
        self.prompt = self.enterContext(patch.object(direct.getpass, 'getpass', return_value='fixture'))
        self.fingerprint = root / 'reach.sha256'
        self.fingerprint.write_text(hashlib.sha256(b'fixture').hexdigest() + '\n')

    def test_key_matches_once(self):
        direct.install()
        self.assertEqual(self.target.read_bytes(), b'fixture')
        self.assertEqual(stat.S_IMODE(self.target.stat().st_mode), 0o400)
        with self.assertRaises(direct.Refused):
            direct.install()
        self.prompt.assert_called_once()

    def test_no_prompt_before_live_or_signed_proof(self):
        self.health.return_value = {'phase':'capture'}
        with self.assertRaises(direct.Refused):
            direct.install()
        self.health.return_value = {'phase':'live'}
        self.fingerprint.unlink()
        with self.assertRaises(direct.Refused):
            direct.install()
        self.prompt.assert_not_called()
        self.assertFalse(self.target.exists())

    def test_mismatch_never_installed(self):
        self.prompt.return_value = 'other'
        with self.assertRaises(direct.Refused):
            direct.install()
        self.assertFalse(self.target.exists())

    def test_reused_reporting_key_refused_even_if_fingerprint_matches(self):
        (self.target.parent.parent / 'robot').write_bytes(b'https://example.test/path#fixture\n')
        with self.assertRaisesRegex(direct.Refused, 'independent'):
            direct.install()
        self.assertFalse(self.target.exists())


if __name__ == '__main__':
    unittest.main()
