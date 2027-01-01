from contextlib import closing
from hashlib import sha256
from pathlib import Path
import sqlite3
import tempfile
import unittest
from unittest.mock import patch

import maintenance as upgrade


class Upgrade(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.data = Path(tmp.name)
        self.config = self.data / 'config'
        self.config.mkdir()
        (self.config / 'runtime').mkdir()
        (self.config / 'inbox').write_text('ef' * 32)
        self.snapshot = self.data / 'backup-1234567890123'
        self.snapshot.mkdir()
        self.archive = self.data / 'archive'
        for module in (upgrade, upgrade.cutover):
            self.enterContext(patch.multiple(module, DATA=self.data, CONFIG=self.config, ARCHIVE=self.archive))
        self.enterContext(patch.object(upgrade.cutover.seed, 'private'))
        (self.snapshot / 'complete').write_text('ok\n')
        (self.snapshot / 'ready.sqlite.checked.json').write_text('{"version":1,"verified":true}')
        with closing(sqlite3.connect(self.snapshot / 'reports.sqlite')) as db:
            db.executescript('CREATE TABLE _cc_base(total INTEGER); INSERT INTO _cc_base VALUES (0);')
        with closing(sqlite3.connect(self.snapshot / 'inbox.sqlite', isolation_level=None)) as db:
            db.executescript('CREATE TABLE state(phase TEXT, fingerprint TEXT); CREATE TABLE inbox(payload BLOB);')
            db.execute("INSERT INTO state VALUES('live',?)",(sha256(bytes.fromhex('ef'*32)).hexdigest(),))

    def test_paired_archive_and_matching_restore(self):
        (self.snapshot / 'reach.sha256').write_text(sha256(b'fixture').hexdigest() + '\n')
        (self.config / 'runtime/reach').write_bytes(b'fixture')
        upgrade.archive('/data/' + self.snapshot.name)
        [dest] = list(self.archive.iterdir())
        self.assertEqual((dest / 'complete').read_text(), 'ok\n')
        upgrade.verify(dest)
        (self.config / 'runtime/reach').write_bytes(b'wrong')
        with self.assertRaises(upgrade.Refused):
            upgrade.verify(dest)

    def test_no_success_marker_for_wrong_credentials_or_incomplete_backup(self):
        (self.config / 'inbox').write_text('aa' * 32)
        with self.assertRaises(upgrade.Refused):
            upgrade.archive('/data/' + self.snapshot.name)
        (self.snapshot / 'complete').write_text('no')
        with self.assertRaises(upgrade.Refused):
            upgrade.archive('/data/' + self.snapshot.name)
        with self.assertRaises(upgrade.Refused):
            upgrade.archive('/data/../etc')
        self.assertEqual(list(self.archive.glob('*/complete')), [])

    def test_live_after_new_container_boot(self):
        with patch.object(upgrade.cutover, 'millis', return_value=80000), \
                patch.object(upgrade.cutover, 'healthy', return_value={'phase':'live','pending':0,'updated':79000}):
            upgrade.live()
            with self.assertRaises(upgrade.Refused):
                upgrade.live(79900)


if __name__ == '__main__':
    unittest.main()
