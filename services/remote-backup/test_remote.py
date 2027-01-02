"""Offline only. Temporary test identity, no SSH, no real keys or reporting files."""
from contextlib import closing, redirect_stderr
from hashlib import sha256
from pathlib import Path
import json
import shutil
import sqlite3
from unittest.mock import patch
import io
import os
import subprocess
import sys
import tarfile
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import remote
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'reporting-vps'))
import maintenance
import retire
import cutover


class RoundTrip(unittest.TestCase):
    def test_export_and_repeated_pull(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            vault = root / 'vault'
            vault.mkdir(mode=0o700)
            key = root / 'recipient.pem'
            private = root / 'test.key'
            subprocess.run(['openssl', 'req', '-x509', '-newkey', 'rsa:2048', '-noenc',
                            '-subj', '/CN=Fixture', '-keyout', private, '-out', key,
                            '-days', '1'], check=True, stderr=subprocess.PIPE)
            fixture = root / 'fixture'
            fixture.write_bytes(b'private data for the offline test')
            latest = root / 'latest'
            for day in (1, 2):
                remote.pack([(fixture, 'config/inbox')], 'a'*40, f'2027010{day}T110000Z',
                            key, root, os.getgid())
                self.assertNotIn(fixture.read_bytes(), latest.read_bytes())
                for _ in range(2):
                    remote.pull(['cat', str(latest)], vault)
                self.assertEqual(len(list(vault.iterdir())), day)
            saved = sorted(vault.iterdir())[-1]
            data = subprocess.check_output(['openssl', 'cms', '-decrypt', '-binary', '-inform', 'DER',
                                            '-in', saved, '-recip', key, '-inkey', private])
            with tarfile.open(fileobj=io.BytesIO(data)) as tar:
                self.assertEqual(tar.extractfile('config/inbox').read(), fixture.read_bytes())
                self.assertEqual(tar.extractfile('RELEASE').read(), b'a'*40 + b'\n')
            with self.assertRaises(ValueError):
                remote.pull(['sh', '-c', 'cat "$1"; exit 1', 'test', str(latest)], vault)
            saved.write_bytes(b'damaged')
            with self.assertRaises(ValueError):
                remote.pull(['cat', str(latest)], vault)
            self.assertEqual(saved.read_bytes(), b'damaged')
            prior = latest.read_bytes()
            with self.assertRaises(ValueError):
                remote.pack([(fixture.parent, 'wrong')], 'a'*40, '20270103T110000Z',
                            key, root, os.getgid())
            self.assertEqual(latest.read_bytes(), prior)
            for bad in [latest.read_bytes()[:-1], b'invalid\n', b'CC1 ../../bad\n']:
                latest.write_bytes(bad)
                with self.assertRaises(ValueError):
                    remote.pull(['cat', str(latest)], vault)
            self.assertEqual(len(list(vault.iterdir())), 2)


class Snapshot(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = root = Path(temp.name)
        self.addCleanup(os.umask, os.umask(0o077))
        self.data = root / 'data'
        self.archive = root / 'archive'
        self.snapshot = self.archive / 'upgrade-fixture'
        config = root / 'config'
        for path in (self.data, self.archive, self.snapshot, config, config / 'runtime'):
            path.mkdir(mode=0o700)
        for module, key, value in [(cutover, 'ARCHIVE', self.archive), (cutover, 'DATA', self.data),
                                   (cutover, 'CONFIG', config), (maintenance, 'CONFIG', config)]:
            setting = patch.object(module, key, value)
            setting.start()
            self.addCleanup(setting.stop)
        for name, value in [('inbox', 'a'*64), ('visitor', 'visitor-fixture'), ('robot', 'robot-fixture')]:
            for path in (config, config / 'runtime'):
                (path / name).write_text(value)
        (config / 'runtime' / 'reach').write_bytes(b'reach-fixture')
        (self.snapshot / 'reach.sha256').write_text(sha256(b'reach-fixture').hexdigest())
        with closing(sqlite3.connect(self.snapshot / 'inbox.sqlite')) as db:
            db.executescript('CREATE TABLE state(phase, fingerprint);CREATE TABLE inbox(payload);')
            db.execute('INSERT INTO state VALUES(?,?)', ('live', sha256(bytes.fromhex('a'*64)).hexdigest()))
            db.commit()
        with closing(sqlite3.connect(self.snapshot / 'reports.sqlite')) as db:
            db.executescript('CREATE TABLE _cc_base(total);INSERT INTO _cc_base VALUES(55);')
        seed = self.archive / 'seed-example.sqlite'
        seed.write_bytes(b'original frozen seed fixture')
        meta = json.dumps(dict(version=1, verified=True, tables=len(cutover.seed.TABLES),
                               sha256=cutover.seed.digest(seed)))
        (self.archive / (seed.name + '.checked.json')).write_text(meta)
        (self.snapshot / cutover.MARKER).write_text(meta)
        (self.snapshot / 'complete').write_bytes(b'ok\n')
        self.baseline = self.archive / 'operations' / 'frozen-example'

    def activate(self):
        self.baseline.mkdir(parents=True)
        with closing(sqlite3.connect(self.baseline / retire.FILE)) as db:
            db.executescript(retire.SCHEMA)
        retire.seal(self.baseline, baseline=self.baseline.name, source='b'*64)
        for name in (retire.FILE, retire.MARKER):
            shutil.copyfile(self.baseline / name, self.snapshot / name)
            shutil.copyfile(self.baseline / name, self.data / name)
        with closing(sqlite3.connect(self.snapshot / retire.FILE)) as db:
            db.execute('INSERT INTO community_homepage VALUES(1,?)', ('later poll settings',))
            db.commit()

    def entries(self):
        return remote.snapshot_entries(self.snapshot, cutover, maintenance)

    def test_active_bundle_restores_operations_separately_from_baseline(self):
        self.activate()
        (self.snapshot / 'unexpected').write_text('exclude')
        entries, stamp = self.entries()
        root = self.root
        key, private = root / 'recipient.pem', root / 'test.key'
        subprocess.run(['openssl', 'req', '-x509', '-newkey', 'rsa:2048', '-noenc',
                        '-subj', '/CN=Fixture', '-keyout', private, '-out', key,
                        '-days', '1'], check=True, stderr=subprocess.PIPE)
        remote.pack(entries, 'a'*40, stamp, key, root, os.getgid())
        vault = root / 'vault'
        vault.mkdir()
        remote.pull(['cat', str(root / 'latest')], vault)
        data = subprocess.check_output(['openssl', 'cms', '-decrypt', '-binary', '-inform', 'DER',
                                        '-in', next(vault.iterdir()), '-recip', key, '-inkey', private])
        restore = root / 'restored'
        with tarfile.open(fileobj=io.BytesIO(data)) as tar:
            self.assertNotIn('reporting-snapshot/unexpected', tar.getnames())
            for item in tar:
                self.assertTrue(item.isfile() and not item.name.startswith('/') and '..' not in Path(item.name).parts)
                target = restore / item.name
                target.parent.mkdir(parents=True, exist_ok=True)
                with target.open('xb') as dest:
                    dest.write(tar.extractfile(item).read())
        snapshot = restore / 'reporting-snapshot'
        with patch.object(maintenance, 'CONFIG', restore / 'config'):
            maintenance.verify(snapshot)
        baseline = restore / 'audit' / 'operations' / self.baseline.name
        self.assertEqual(retire.verify(baseline), json.loads((snapshot / retire.MARKER).read_text()))
        with retire.readonly(snapshot / retire.FILE) as db:
            self.assertEqual(db.execute('SELECT settings FROM community_homepage').fetchall(),
                             [('later poll settings',)])
        with retire.readonly(baseline / retire.FILE) as db:
            self.assertEqual(db.execute('SELECT count(*) FROM community_homepage').fetchone(), (0,))

    def test_refuse_partial_or_pre_switch_export_after_activation(self):
        self.assertFalse(any('operations' in name for _, name in self.entries()[0]))
        self.activate()
        for name in (retire.FILE, retire.MARKER):
            (self.snapshot / name).unlink()
            with self.assertRaisesRegex(cutover.Refused, 'complete operations'):
                self.entries()

    def test_refuse_unrelated_or_corrupt_import(self):
        self.activate()
        marker = self.snapshot / retire.MARKER
        receipt = marker.read_bytes()
        marker.write_text(json.dumps(dict(json.loads(receipt), source='c'*64)))
        with self.assertRaisesRegex(cutover.Refused, 'different import'):
            self.entries()
        marker.write_bytes(receipt)
        (self.baseline / retire.FILE).write_bytes(b'damaged')
        with self.assertRaisesRegex(cutover.Refused, 'checksum'):
            self.entries()

    def test_missing_historical_copy_warns_without_losing_live_recovery(self):
        self.activate()
        self.baseline.rename(self.root / 'offline')
        with redirect_stderr(io.StringIO()) as warnings:
            names = [name for _, name in self.entries()[0]]
        self.assertIn('Missing frozen operations baseline', warnings.getvalue())
        self.assertIn('reporting-snapshot/operations.sqlite', names)
        self.assertIn('reporting-snapshot/operations.sqlite.checked.json', names)


if __name__ == '__main__':
    unittest.main()
