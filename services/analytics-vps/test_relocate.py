"""Offline relocation tests. Never start a service or connect to Cloudflare."""
from contextlib import closing
from datetime import datetime, timedelta, timezone
import io
import os
from pathlib import Path
import sqlite3
import sys
import tempfile
import unittest
from unittest.mock import patch

import history
import mirror
import relocate as move
import verify


class Relocation(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.before, self.after = self.root/'old', self.root/'new'
        self.before.mkdir()
        self.after.mkdir()
        self.transfer = self.root/'private'
        self.now = datetime(2027, 1, 15, 4, 12, tzinfo=timezone.utc)
        self.minute = int(self.now.timestamp() // 60)

        source = self.before/move.FILE
        db = sqlite3.connect(source)
        self.addCleanup(db.close)
        history.initialize(db)
        mirror.Meter(db, None, self.now)
        verify.check(db, self.now)
        db.commit()
        self.assertEqual(db.execute('PRAGMA journal_mode=WAL').fetchone()[0], 'wal')
        db.execute('PRAGMA wal_autocheckpoint=0')
        with db:
            db.execute("INSERT INTO history_state VALUES ('count_minutes',?,?)", (self.minute-2800,self.minute-2))
            db.execute("INSERT INTO history_gap VALUES ('count_minutes',3,6)")
            db.execute("INSERT INTO history_backfill VALUES ('counts','2026-12-27')")
            db.execute("INSERT INTO history_cursor VALUES ('counts','backfill',?,NULL,'2026-12-27','[]')",
                       (self.minute,))
            db.execute("UPDATE vps_usage SET reads=27314,calls=63")
            db.execute("INSERT INTO vps_parity VALUES('2027-01-14','match',?,'{}')", (self.minute,))
            db.execute("INSERT INTO counts VALUES ('2026-12-31','site','','','pageview',2000,1900,1800,1700,1600,100)")
            db.executemany("INSERT INTO use_minutes VALUES (?,'tool',1)",
                           [(self.minute-2900,), (self.minute-2879,), (self.minute-3,)])
        self.db = db

    def ferry(self, action, checksum=None, **ioargs):
        if action == '_send':
            move._send(self.before, ioargs['stdout'], self.now)
        else:
            move._receive(self.after, ioargs['stdin'], checksum, self.now + timedelta(minutes=3))

    def make_copy(self):
        with patch.object(move,'_guard'), patch.object(move,'_run',side_effect=self.ferry):
            return move.export(self.transfer)

    def test_wal_and_restore_retain_checkpoints_and_prune_expired(self):
        self.assertGreater((self.before/(move.FILE+'-wal')).stat().st_size, 0)
        receipt = self.make_copy()
        self.assertEqual(receipt,move.verify(self.transfer))
        self.assertEqual(0o700,self.transfer.stat().st_mode & 0o777)
        for file in self.transfer.iterdir():
            self.assertEqual(0o600,file.stat().st_mode & 0o777)
        with closing(sqlite3.connect(self.transfer/move.FILE)) as copy:
            self.assertEqual(copy.execute('SELECT count(*) FROM use_minutes').fetchone()[0],2)
        self.assertEqual(self.db.execute('SELECT count(*) FROM use_minutes').fetchone()[0],3)
        with patch.object(move,'_guard'), patch.object(move,'_run',side_effect=self.ferry):
            self.assertEqual(move.restore(self.transfer),receipt)
            with self.assertRaises(move.Refused):
                move.restore(self.transfer)
        self.assertEqual(move.verify(self.transfer),receipt)
        with closing(sqlite3.connect(self.after/move.FILE)) as db:
            self.assertEqual(db.execute('PRAGMA quick_check').fetchone()[0],'ok')
            self.assertEqual(db.execute('SELECT minute FROM use_minutes').fetchall(),[(self.minute-3,)])
            for table in ('counts','history_cursor','history_gap','history_backfill','history_state',
                          'vps_usage','vps_parity'):
                self.assertEqual(db.execute('SELECT * FROM '+table).fetchall(),
                                 self.db.execute('SELECT * FROM '+table).fetchall())
            self.assertEqual(db.execute('PRAGMA journal_mode=WAL').fetchone()[0],'wal')

    def test_does_not_read_existing_export_or_publish_to_nonempty_state(self):
        self.transfer.mkdir()
        with self.assertRaises(FileExistsError):
            self.make_copy()
        for extra in [move.FILE, move.FILE+'-wal', 'status.json']:
            target=self.after/extra
            target.write_bytes(b'important')
            with self.assertRaises(move.Refused):
                move._receive(self.after,io.BytesIO(b''),'wrong',self.now)
            self.assertEqual(target.read_bytes(),b'important')
            target.unlink()

    def test_stale_transfer_warns_and_drops_old_minutes_only(self):
        receipt = self.make_copy()
        with (self.transfer/move.FILE).open('rb') as f, patch.object(sys, 'stderr', io.StringIO()) as err:
            move._receive(self.after, f, receipt, self.now + timedelta(hours=49))
            self.assertIn('48-hour', err.getvalue())
        with closing(sqlite3.connect(self.after/move.FILE)) as db:
            self.assertEqual(db.execute('SELECT count(*) FROM use_minutes').fetchone()[0], 0)
            self.assertEqual(db.execute('SELECT total FROM counts').fetchone()[0], 2000)
            self.assertEqual(db.execute('SELECT first=through FROM history_state').fetchone()[0], 1)

    def test_refuse_mirror_in_use(self):
        with move._lock(self.before), self.assertRaises(BlockingIOError):
            move._send(self.before,io.BytesIO(),self.now)
        with move._lock(self.after), self.assertRaises(BlockingIOError):
            move._receive(self.after,io.BytesIO(b''),'f'*64,self.now)

    def test_corrupt_copy_or_bad_modes(self):
        receipt=self.make_copy()
        path=self.transfer/move.FILE
        path.chmod(0o644)
        with self.assertRaises(move.Refused):
            move.verify(self.transfer)
        path.chmod(0o600)
        with path.open('ab') as f:
            f.write(b'corruption')
        with self.assertRaises(move.Refused):
            move.verify(self.transfer)
        with path.open('rb') as stream, self.assertRaises(move.Refused):
            move._receive(self.after,stream,receipt,self.now)
        self.assertFalse((self.after/move.FILE).exists())

    def test_unknown_app_objects_or_missing_table(self):
        with self.db:
            self.db.execute('CREATE TABLE unrelated(secret TEXT)')
        with self.assertRaises(move.Refused):
            move._send(self.before, io.BytesIO(), self.now)
        with self.db:
            self.db.execute('DROP TABLE unrelated')
            self.db.execute('DROP TABLE history_cursor')
        with self.assertRaises(move.Refused):
            move._send(self.before, io.BytesIO(), self.now)

    def test_verify_rejects_extra_files_or_symlinks(self):
        self.make_copy()
        (self.transfer/(move.FILE+'-shm')).touch()
        with self.assertRaises(move.Refused):
            move.verify(self.transfer)
        (self.transfer/(move.FILE+'-shm')).unlink()
        p = self.transfer/move.FILE
        p.unlink()
        p.symlink_to(self.before/move.FILE)
        with self.assertRaises(move.Refused):
            move.verify(self.transfer)

    def test_timer_and_service_must_not_overlap(self):
        for states in (['enabled'], ['disabled','active'], ['disabled','inactive','activating']):
            with patch.object(os,'geteuid',return_value=0), \
                    patch.object(move.subprocess,'check_output',side_effect=states), self.assertRaises(move.Refused):
                move._guard()
        with patch.object(os,'geteuid',return_value=0), \
                patch.object(move.subprocess,'check_output',side_effect=['disabled','inactive','inactive']):
            move._guard()
        with patch.object(move.subprocess,'run') as run:
            move._run('_receive', 'a'*64)
            args=run.call_args.args[0]
            self.assertIn('DynamicUser=yes',args)
            self.assertIn('StateDirectory=coolcode-analytics',args)
            self.assertIn('PrivateNetwork=yes',args)
            self.assertIn('--pipe',args)
            self.assertFalse(any('credential' in arg.lower() for arg in args))


if __name__ == '__main__':
    unittest.main()
