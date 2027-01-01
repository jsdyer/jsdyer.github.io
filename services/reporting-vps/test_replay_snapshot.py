"""Exercise recovery from two live WAL files with no network, Docker or root access."""
from contextlib import closing
from hashlib import sha256
import json
import os
from pathlib import Path
import sqlite3
import tempfile
import unittest
from unittest.mock import patch

import replay_snapshot as recovery
from replay_snapshot import ct


class ReplaySnapshot(unittest.TestCase):
    def setUp(self):
        old = os.umask(0o077)
        self.addCleanup(os.umask, old)
        root = tempfile.TemporaryDirectory()
        self.addCleanup(root.cleanup)
        for name in ('DATA', 'ARCHIVE', 'CONFIG'):
            directory = Path(root.name) / name
            directory.mkdir()
            self.enterContext(patch.object(ct, name, directory))
        key = 'ad' * 32
        (ct.CONFIG / 'inbox').write_text(key + '\n')
        fingerprint = sha256(bytes.fromhex(key)).hexdigest()
        self.seed = ct.ARCHIVE / 'seed-test.sqlite'
        with closing(sqlite3.connect(self.seed)) as db:
            db.executescript("""CREATE TABLE counts(type TEXT,total INTEGER);
                              INSERT INTO counts VALUES('pageview',42),('click',10);""")
        marker = json.dumps(dict(version=1, verified=True, tables=len(ct.seed.TABLES), sha256=ct.seed.digest(self.seed)))
        Path(str(self.seed) + '.checked.json').write_text(marker)
        (ct.DATA / ct.READY).write_bytes(self.seed.read_bytes())
        (ct.DATA / ct.MARKER).write_text(marker)
        (ct.DATA / 'reports.sqlite').write_bytes(self.seed.read_bytes())
        self.inbox = self.wal('inbox.sqlite')
        self.reports = self.wal('reports.sqlite')
        self.inbox.executescript("""CREATE TABLE state(phase TEXT, fingerprint TEXT, firstDelivery INTEGER,
                                      applied INTEGER, seedRaw INTEGER);
                                    CREATE TABLE inbox(id TEXT PRIMARY KEY, payload BLOB);""")
        self.inbox.execute("INSERT INTO state VALUES('replaying',?,10,0,42)", (fingerprint,))
        self.inbox.execute("INSERT INTO inbox VALUES('original',zeroblob(64))")
        self.reports.executescript("""CREATE TABLE _cc_base(total INTEGER);
                                      INSERT INTO _cc_base VALUES(42);
                                      CREATE TABLE _cc_receipts(id TEXT PRIMARY KEY) WITHOUT ROWID;""")
        self.state = dict(phase='replaying', firstDelivery=10, lastDelivery=11, applied=0, pending=1,
                          duplicates=0, seedRaw=42, raw=42, error='present', updated=ct.millis())
        self.status()

    def wal(self, filename):
        db = sqlite3.connect(ct.DATA / filename, isolation_level=None)
        self.addCleanup(db.close)
        db.executescript('PRAGMA journal_mode=WAL; PRAGMA wal_autocheckpoint=0;')
        return db

    def status(self, **changes):
        self.state.update(changes)
        (ct.DATA / 'status.json').write_text(json.dumps(self.state))

    def test_preserves_wal_and_new_deliveries_on_original(self):
        copy = recovery.online_copy

        def arrival(src, dest, uid):
            copy(src, dest, uid)
            if src.name == 'inbox.sqlite':
                self.inbox.execute("INSERT INTO inbox VALUES('later',zeroblob(64))")
                self.status(pending=2, lastDelivery=12)

        with patch.object(recovery, 'online_copy', side_effect=arrival):
            result = recovery.snapshot()
        self.assertEqual(result.parent, ct.ARCHIVE)
        self.assertEqual(result.stat().st_mode & 0o777, 0o700)
        self.assertEqual((result / 'complete').read_text(), 'ok\n')
        self.assertEqual((result / ct.MARKER).read_bytes(), (ct.DATA / ct.MARKER).read_bytes())
        self.assertEqual(self.inbox.execute('SELECT count(payload) FROM inbox').fetchone(), (2,))
        with closing(sqlite3.connect((result / 'inbox.sqlite').as_uri() + '?mode=ro&immutable=1', uri=True)) as db:
            self.assertEqual(db.execute('SELECT id,length(payload) FROM inbox').fetchall(), [('original', 64)])
        self.assertEqual(self.reports.execute('SELECT count(*) FROM _cc_receipts').fetchone(), (0,))

    def refuse(self):
        with self.assertRaises((ct.Refused, OSError)):
            recovery.snapshot()
        self.assertEqual(list(ct.ARCHIVE.glob('*/complete')), [])

    def test_rejects_live_empty_stale_or_advanced_state(self):
        for change in (dict(phase='live'), dict(error=None), dict(pending=0), dict(applied=1),
                       dict(updated=0), dict(seedRaw=41, raw=41), dict(firstDelivery=5)):
            original = self.state.copy()
            with self.subTest(change=change):
                self.status(**change)
                self.refuse()
            self.status(**original)

    def test_rejects_missing_or_linked_sidecar_before_open(self):
        for suffix in ('-wal', '-shm'):
            sidecar = ct.DATA / ('reports.sqlite' + suffix)
            shadow = ct.DATA / 'tmp'
            sidecar.rename(shadow)
            try:
                self.refuse()
                self.assertFalse(sidecar.exists())
                sidecar.symlink_to(shadow)
                self.refuse()
                sidecar.unlink()
            finally:
                shadow.rename(sidecar)

    def test_rejects_already_committed_or_cleared_payload(self):
        self.reports.execute("INSERT INTO _cc_receipts VALUES('original')")
        self.refuse()
        self.reports.execute('DELETE FROM _cc_receipts')
        self.inbox.execute('UPDATE inbox SET payload=NULL')
        self.refuse()

    def test_rejects_wrong_key_or_changed_counts(self):
        self.reports.execute("UPDATE counts SET total=41 WHERE type='pageview'")
        self.refuse()
        self.reports.execute("UPDATE counts SET total=42 WHERE type='pageview'")
        self.reports.execute("UPDATE _cc_base SET total=41")
        self.refuse()
        self.reports.execute("UPDATE _cc_base SET total=42")
        (ct.CONFIG / 'inbox').write_text('bb' * 32)
        self.refuse()

    def test_rejects_corrupt_root_seed_and_different_receipt(self):
        marker = ct.DATA / ct.MARKER
        original = marker.read_bytes()
        marker.write_bytes(original + b'\n')
        self.refuse()
        marker.write_bytes(original)
        with self.seed.open('ab') as stream:
            stream.write(b'changed')
        self.refuse()


if __name__ == '__main__':
    unittest.main()
