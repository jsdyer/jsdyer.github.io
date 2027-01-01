import os
from pathlib import Path
import stat
import tempfile
import unittest
from unittest.mock import patch

import credentials as keys


class Provision(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.host = 'intake.example.test'
        self.config = Path(tmp.name) / 'config'
        self.state = Path(tmp.name) / 'state'
        self.admin = (os.getuid(), os.getgid())
        self.enterContext(patch.multiple(keys, CONFIG=self.config, STATE=self.state, ADMIN=self.admin))

    def provision(self, existing=False):
        keys.provision(self.host, *self.admin, existing=existing)

    def test_rerun_preserves_independent_secrets(self):
        self.provision()
        values = [(self.config / key).read_bytes() for key in keys.KEYS]
        self.assertEqual(len({value.split(b'#')[-1] for value in values}), 3)
        self.assertRegex(values[-1], b'^[a-f0-9]{64}\n$')
        for item in values[:-1]:
            self.assertRegex(item, b'^https://intake.example.test/coolcode-intake/v1#[a-f0-9]{64}\n$')
        for directory in (self.config, self.config / 'runtime', self.state):
            self.assertEqual(stat.S_IMODE(directory.stat().st_mode), 0o700)
        (self.state / 'inbox.sqlite').write_bytes(b'existing')
        self.provision(True)
        for key, value in zip(keys.KEYS, values):
            for location, mode in [(self.config, 0o600), (self.config / 'runtime', 0o400)]:
                self.assertEqual((location / key).read_bytes(), value)
                self.assertEqual(stat.S_IMODE((location / key).stat().st_mode), mode)
        self.host = 'wrong.example.test'
        with self.assertRaises(keys.Refused):
            self.provision()

    def test_does_not_replace_missing_key_after_init_or_change_existing(self):
        self.provision()
        missing = self.config / 'inbox'
        missing.unlink()
        with self.assertRaises(keys.Refused):
            self.provision()
        self.assertFalse(missing.exists())
        with self.assertRaises(keys.Refused):
            self.provision(True)

    def test_state_present_without_config(self):
        self.state.mkdir(0o700)
        (self.state / 'inbox.sqlite').write_bytes(b'private')
        with self.assertRaises(keys.Refused):
            self.provision()
        self.assertFalse((self.config / 'inbox').exists())

    def test_refuses_unsafe_modes_links_and_divergence(self):
        self.provision()
        original = self.config / 'visitor'
        original.chmod(0o644)
        with self.assertRaises(keys.Refused):
            self.provision()
        original.chmod(0o600)
        duplicate = self.config / 'runtime' / 'visitor'
        duplicate.unlink()
        duplicate.symlink_to(original)
        with self.assertRaises(keys.Refused):
            self.provision()
        duplicate.unlink()
        duplicate.write_bytes((self.config / 'robot').read_bytes())
        duplicate.chmod(0o400)
        with self.assertRaises(keys.Refused):
            self.provision()


if __name__ == '__main__':
    unittest.main()
