"""Local fixtures only. Never contact systemd or inspect real service data."""
import errno
import json
import os
from pathlib import Path
from types import SimpleNamespace
import subprocess
import tempfile
import unittest
from unittest.mock import patch

import host_health as health


class HostHealth(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.data = self.root / 'data'
        self.archive = self.root / 'archive'
        self.data.mkdir(mode=0o700)
        self.archive.mkdir(mode=0o700)
        self.enterContext(patch.multiple(health, DATA=self.data, ARCHIVE=self.archive))

    def test_only_numeric_and_status_fields(self):
        states = ['loaded\nActiveState=active', 'loaded\nActiveState=failed',
                  'not-found\nActiveState=inactive', 'loaded\nActiveState=active']
        responses = [SimpleNamespace(stdout='LoadState=' + s + '\nDetails=PRIVATE\n') for s in states]
        with patch.object(health.subprocess, 'run', side_effect=responses) as run, \
                patch.object(Path, 'read_text', return_value='MemTotal: 16 kB\nMemFree: 1 kB\nMemAvailable: 7 kB'), \
                patch.object(health.os, 'getloadavg', return_value=(1.25, 2, 3)), \
                patch.object(health.os, 'cpu_count', return_value=6), \
                patch.object(health.time, 'clock_gettime', return_value=29.7), \
                patch.object(health.time, 'time_ns', return_value=45678900000):
            data = health.collect()
        self.assertEqual(data, dict(at=45678, uptime=29, load=1.25, cores=6, ramTotal=16384, ramFree=7168,
                                    backup=None, services=dict(apache=True, docker=False, watchdog=None, sources=True)))
        self.assertEqual([call.args[0][-1] for call in run.call_args_list],
                         ['httpd.service', 'docker.service', 'coolcode-watchdog.timer', 'coolcode-source-checks.timer'])
        with patch.object(health.subprocess, 'run', side_effect=subprocess.TimeoutExpired('PRIVATE', 3)):
            self.assertIsNone(health.active('docker.service'))

    def fixture(self, name, stamp):
        folder = self.archive / name
        folder.mkdir(mode=0o700)
        for item in ('inbox.sqlite', 'reports.sqlite', 'ready.sqlite.checked.json', 'complete'):
            (folder / item).write_bytes(b'ok\n')
            (folder / item).chmod(0o600)
        os.utime(folder / 'complete', (stamp, stamp))
        return folder

    def test_newest_verified_live_marker_only(self):
        self.assertIsNone(health.last_backup())
        self.fixture('upgrade-a', 20)
        self.fixture('upgrade-b', 10)
        self.fixture('replay-recovery', 100)
        (self.fixture('upgrade-invalid', 120) / 'complete').write_text('bad')
        (self.fixture('upgrade-missing', 130) / 'reports.sqlite').unlink()
        symlink = self.fixture('upgrade-link', 140) / 'complete'
        symlink.unlink()
        symlink.symlink_to(self.archive / 'replay-recovery' / 'complete')
        (self.archive / 'upgrade-dir').symlink_to(self.archive / 'replay-recovery')
        self.assertEqual(health.last_backup(), 20000)

    def test_atomic_and_private_without_following_links(self):
        if os.geteuid() == 0:
            os.chown(self.data, 65534, 65534)
        owner = self.data.stat()
        account = SimpleNamespace(pw_uid=owner.st_uid, pw_gid=owner.st_gid)
        self.enterContext(patch.object(health.pwd, 'getpwnam', return_value=account))
        self.enterContext(patch.object(health.os, 'getxattr', side_effect=OSError(errno.ENODATA, 'no label')))
        target = self.root / 'untouched'
        target.write_text('PRIVATE')
        path = self.data / 'host-health.json'
        path.symlink_to(target)
        health.publish({'at': 1})
        self.assertFalse(path.is_symlink())
        self.assertEqual(target.read_text(), 'PRIVATE')
        self.assertEqual(path.stat().st_mode & 0o777, 0o600)
        self.assertEqual(path.stat().st_uid, owner.st_uid)
        with patch.object(health.os, 'replace', side_effect=OSError('Disk failure')):
            with self.assertRaises(OSError):
                health.publish({'at': 2})
        self.assertEqual(list(self.data.iterdir()), [path])
        self.assertEqual(json.loads(path.read_text()), {'at': 1})
        link = self.root / 'alias'
        link.symlink_to(self.root)
        with patch.object(health, 'DATA', link / 'data'):
            with self.assertRaises(OSError):
                health.publish({'at': 3})
        self.assertEqual(json.loads(path.read_text()), {'at': 1})


if __name__ == '__main__':
    unittest.main()
