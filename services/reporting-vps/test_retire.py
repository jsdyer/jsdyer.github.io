"""Offline D1 emulation. No credentials, HTTP, Docker or active databases."""
from contextlib import closing
import json
from pathlib import Path
import sqlite3
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

import retire as r


class RetireTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.base = Path(tmp.name)
        self.data = self.base / 'receiver'
        self.archive = self.base / 'archive'
        self.data.mkdir(mode=0o700)
        self.archive.mkdir(mode=0o700)
        for name, path in [('DATA', self.data), ('ARCHIVE', self.archive)]:
            changed = patch.object(r.cutover, name, path)
            changed.start()
            self.addCleanup(changed.stop)
        for name in ('reports.sqlite', 'inbox.sqlite'):
            (self.data / name).write_bytes(b'ACTIVE RECEIVER, never open')
        self.path = self.data / r.FILE
        self.marker = self.data / r.MARKER
        self.db = sqlite3.connect(':memory:')
        self.addCleanup(self.db.close)
        self.db.row_factory = sqlite3.Row
        self.db.executescript(r.seed.SCHEMA + r.seed.EMPTY + r.OPERATIONS + """
            DROP TABLE vps_outage_days;
            CREATE TABLE _cf_KV (key TEXT PRIMARY KEY, value BLOB) WITHOUT ROWID;
            INSERT INTO _cf_KV VALUES ('key',x'01');
            INSERT INTO reports VALUES ('id','tool','feedback','private','2027-01-01','open');
            INSERT INTO counts VALUES ('2027-01-01','tool','','','pageview',55,0,0,0,0,0);
            INSERT INTO salts VALUES ('2027-01-02','secret');
            INSERT INTO limits VALUES (123,'api','tag',1,123456);
            INSERT INTO event_limits VALUES (123,'event','opaque',1);
            INSERT INTO api_lookup_daily VALUES ('2027-01-02','api',1,200,'ok',42,130,'time');
            INSERT INTO owner_sessions VALUES ('session',123,'private','sealed');
            INSERT INTO owner_traffic_exclusions VALUES ('id','digest',6,0,0);
            INSERT INTO crawler_lists VALUES ('name',9,'edition','[]');
            INSERT INTO gateway_cache VALUES ('id','payload',123,111);
            INSERT INTO worker_route_status VALUES(1,NULL);
            INSERT INTO public_page_totals VALUES (1,10,'2027-01-01',15,14,'2026-12-31','2026-12-31',15,
                '2026-12-31','2026-12-31',14);
            INSERT INTO counter_snapshot VALUES (1,10,'2026-12-31','2026-12-31',10,1,1,1,1,6);
            INSERT INTO community_homepage VALUES (1,'settings');
            INSERT INTO community_polls VALUES (5,'poll','title','[]','{}','created',NULL);
            INSERT INTO community_ballots VALUES ('poll','tag','choice');
            INSERT INTO edge_days VALUES ('2027-01-01',5,0,'{}',NULL,NULL);
            INSERT INTO edge_ai_sample_days VALUES ('2027-01-02',9,'ai summary');
            INSERT INTO sharing_records VALUES ('2027-01-02','id',NULL,0,12);
            INSERT INTO sharing_ai_counts VALUES ('2027-01-02','code','service','signal','tool','path','CA',5,3,1);
        """)
        self.sql = []
        self.query = r.seed.Reader(self.request)

    def request(self, sql, args):
        self.assertTrue(sql.startswith('SELECT '))
        self.assertNotIn(';', sql)
        self.sql.append(sql)
        rows = list(map(dict, self.db.execute(sql, args)))
        return dict(success=True, meta=dict(rows_read=len(rows), rows_written=0), results=rows)

    def tearDown(self):
        for name in ('reports.sqlite', 'inbox.sqlite'):
            self.assertEqual((self.data / name).read_bytes(), b'ACTIVE RECEIVER, never open')

    def test_complete_independent_copy_and_audit(self):
        self.db.executemany('INSERT INTO sharing_ai_counts VALUES (?,?,?,?,?,?,?,?,?,?)', [
            ('2027-01-02', f'item {i}', "Unicode 🛰", 'signal', 'tool', '/path', 'CA', 10, 9, 4)
            for i in range(12)])
        with patch.object(r.seed, 'PAGE', 3):
            receipt = r.prepare(self.query)
            self.assertEqual(r.audit(self.query), receipt)
        self.assertEqual(receipt['copied'], 52)
        self.assertEqual(receipt['tables'], 54)
        self.assertEqual(receipt['sha256'], r.seed.digest(self.path))
        self.assertEqual(receipt, json.loads(self.marker.read_text()))
        self.assertEqual(receipt, r.verify(r.archive_root() / receipt['baseline']))
        self.assertNotIn('private', self.marker.read_text())
        self.assertEqual(self.path.stat().st_mode & 0o777, 0o600)
        self.assertEqual(self.marker.stat().st_mode & 0o777, 0o600)
        self.assertTrue(any(' WHERE ("day","code")>(' in sql for sql in self.sql))
        self.assertFalse(any('OFFSET' in sql for sql in self.sql))
        with r.readonly(self.path) as db:
            tables = r.seed.schema(db)
            self.assertNotIn('counts', tables)
            self.assertNotIn('_cf_KV', tables)
            self.assertNotIn('vps_event_outbox', tables)
            self.assertIn('reports_created', tables)
            self.assertIn('limits_expiry', tables)
            self.assertEqual(db.execute('SELECT count(*) FROM event_limits').fetchone()[0], 0)
            for table in r.TABLES:
                if table not in ('event_limits', 'vps_outage_days'):
                    expected = [tuple(row) for row in self.db.execute('SELECT * FROM ' + table)]
                    self.assertCountEqual(db.execute('SELECT * FROM ' + table), expected, table)

    def test_missing_unused_tables_are_initialized(self):
        self.db.executescript('DROP TABLE gateway_cache;DROP TABLE worker_route_status;')
        receipt = r.prepare(self.query)
        self.assertEqual(receipt['copied'], 50)
        self.assertEqual(r.audit(self.query), receipt)
        with r.readonly(self.path) as db:
            self.assertEqual(db.execute('SELECT * FROM gateway_cache').fetchall(), [])
        self.db.execute('DROP TABLE edge_ai_sample_days')
        with self.assertRaisesRegex(r.Refused, 'catalogue'):
            r.audit(self.query)

    def test_queue_is_never_decrypted_or_copied(self):
        self.db.executescript(r.OUTBOX + ';' + r.EXPECTED['vps_outage_days'] + ';')
        self.db.execute("INSERT INTO vps_outage_days VALUES ('2027-01-02',1,'ticket')")
        self.db.execute("INSERT INTO vps_event_outbox VALUES (1,'id',x'ABC0',x'1234')")
        with self.assertRaisesRegex(r.Refused, 'Pending emergency'):
            r.prepare(self.query)
        self.assertFalse(self.path.exists())
        self.db.execute('DELETE FROM vps_event_outbox')
        self.assertEqual(r.prepare(self.query)['copied'], 53)
        with r.readonly(self.path) as db:
            self.assertEqual(db.execute('SELECT admissions FROM vps_outage_days').fetchone(), (1,))
        self.db.execute("INSERT INTO vps_event_outbox VALUES (2,'id',x'ABC0',x'1234')")
        with self.assertRaisesRegex(r.Refused, 'Pending emergency'):
            r.audit(self.query)
        for sql in self.sql:
            if 'FROM vps_event_outbox' in sql:
                self.assertEqual(sql, 'SELECT 1 AS pending FROM vps_event_outbox LIMIT 1')

    def test_catalogue_and_d1_result_checks_fail_closed(self):
        self.db.execute('CREATE TABLE private_unknown(value)')
        with self.assertRaisesRegex(r.Refused, 'Unreviewed') as cm:
            r.prepare(self.query)
        self.assertNotIn('private', str(cm.exception))
        self.db.execute('DROP TABLE private_unknown')
        with patch.object(r.seed, 'ROW_LIMIT', 999):
            with self.assertRaisesRegex(r.Refused, 'allowance'):
                r.prepare(self.query)
        self.db.execute('ALTER TABLE reports ADD COLUMN private TEXT')
        with self.assertRaisesRegex(r.Refused, 'schema for reports'):
            r.prepare(self.query)
        self.db.execute('DROP TABLE reports')
        with self.assertRaisesRegex(r.Refused, 'required'):
            r.prepare(self.query)
        self.assertFalse(self.path.exists())

    def test_source_changes_during_copy_abort_without_installing(self):
        def change(sql, args):
            if 'FROM "reports"' in sql and sql in self.sql:
                self.db.execute("UPDATE reports SET description='PRIVATE CHANGE'")
            return self.request(sql, args)
        with self.assertRaisesRegex(r.Refused, 'in reports') as cm:
            r.prepare(r.seed.Reader(change))
        self.assertNotIn('PRIVATE', str(cm.exception))
        self.assertFalse(self.path.exists())
        self.assertFalse(self.marker.exists())
        self.assertEqual(list(r.archive_root().iterdir()), [])

    def test_overlarge_numbers_and_bad_d1_meter_are_refused(self):
        self.db.execute('UPDATE edge_days SET until_ms=?', (2**53,))
        with self.assertRaisesRegex(r.Refused, 'unsafe integer'):
            r.prepare(self.query)
        self.assertFalse(self.path.exists())
        self.assertFalse(self.marker.exists())
        query = r.seed.Reader(lambda *args: dict(success=True, results=[],
                                                meta=dict(rows_read=3, rows_written=1)))
        with self.assertRaisesRegex(r.Refused, 'metadata'):
            r.inventory(query)

    def test_reject_changed_receipt_and_private_baseline(self):
        receipt = r.prepare(self.query)
        self.marker.write_text(json.dumps({**receipt, 'baseline': '../private'}))
        with self.assertRaisesRegex(r.Refused, 'marker'):
            r.audit(self.query)
        self.marker.write_text(json.dumps(receipt))
        (r.archive_root() / receipt['baseline'] / r.FILE).write_bytes(b'bad backup')
        with self.assertRaisesRegex(r.Refused, 'checksum'):
            r.audit(self.query)
        with self.assertRaisesRegex(r.Refused, 'checksum'):
            r.prepare(self.query, refresh=True)
        self.assertEqual(r.seed.digest(self.path), receipt['sha256'])

    def test_recheck_then_refresh_fenced_d1_including_deletes(self):
        first = r.prepare(self.query)
        with self.assertRaisesRegex(r.Refused, 'already installed'):
            r.prepare(self.query)
        self.db.execute('DELETE FROM owner_traffic_exclusions')
        self.db.execute('UPDATE sharing_ai_counts SET actions=actions+1')
        with self.assertRaisesRegex(r.Refused, 'missing'):
            r.audit(self.query)
        second = r.prepare(self.query, refresh=True)
        self.assertNotEqual(second['sha256'], first['sha256'])
        self.assertEqual(r.verify(r.archive_root() / first['baseline']), first)
        self.assertEqual(r.audit(self.query), second)
        with r.readonly(self.path) as db:
            self.assertEqual(db.execute('SELECT * FROM owner_traffic_exclusions').fetchall(), [])
            self.assertEqual(db.execute('SELECT actions FROM sharing_ai_counts').fetchone(), (2,))

    def test_no_overwriting_live_data_and_audit_uses_immutable_copy(self):
        first = r.prepare(self.query)
        wal = self.data / (r.FILE + '-wal')
        wal.touch()
        with self.assertRaisesRegex(r.Refused, 'already installed.*WAL and SHM'):
            r.prepare(self.query)
        self.assertTrue(wal.is_file())
        with self.assertRaisesRegex(r.Refused, 'sidecars'):
            r.prepare(self.query, refresh=True)
        wal.unlink()
        with closing(sqlite3.connect(self.path)) as db:
            db.execute("UPDATE reports SET status='resolved'")
            db.commit()
        with self.assertRaisesRegex(r.Refused, 'changed'):
            r.prepare(self.query, refresh=True)
        self.assertEqual(r.audit(self.query), first)
        with r.readonly(self.path) as db:
            self.assertEqual(db.execute('SELECT status FROM reports').fetchone(), ('resolved',))

    def test_interrupted_install_needs_recognized_baseline(self):
        r.prepare(self.query)
        self.marker.unlink()
        r.prepare(self.query, refresh=True)
        self.marker.unlink()
        self.path.write_bytes(b'unknown')
        with self.assertRaisesRegex(r.Refused, 'Unknown'):
            r.prepare(self.query, refresh=True)
        self.assertEqual(self.path.read_bytes(), b'unknown')

    def test_wal_aware_daily_backup_and_tamper_detection(self):
        r.prepare(self.query)
        with closing(sqlite3.connect(self.path)) as live:
            live.execute('PRAGMA journal_mode=WAL')
            live.execute('PRAGMA wal_autocheckpoint=0')
            live.execute("UPDATE reports SET status='resolved'")
            live.commit()
            folder = r.backup(True)
            self.assertEqual(r.backup(True), folder)
            self.assertNotEqual(r.backup(), folder)
            self.assertEqual(r.verify(folder)['verified'], True)
            self.assertEqual(folder.stat().st_mode & 0o777, 0o700)
            self.assertEqual((folder / r.FILE).stat().st_mode & 0o777, 0o600)
            with r.readonly(folder / r.FILE) as db:
                self.assertEqual(db.execute('SELECT status FROM reports').fetchone(), ('resolved',))
            self.assertEqual(live.execute('PRAGMA journal_mode').fetchone(), ('wal',))
        (folder / r.FILE).write_bytes(b'corrupt')
        with self.assertRaisesRegex(r.Refused, 'checksum'):
            r.verify(folder)
        with self.assertRaisesRegex(r.Refused, 'checksum'):
            r.backup(True)

    def test_disk_pressure_and_symlink_guards(self):
        with patch.object(r.shutil, 'disk_usage', return_value=SimpleNamespace(free=100)):
            with self.assertRaisesRegex(r.Refused, 'disk space'):
                r.prepare(self.query)
        self.path.symlink_to(self.data / 'reports.sqlite')
        with self.assertRaises(r.Refused):
            r.prepare(self.query)
        with self.assertRaises(r.Refused):
            r.prepare(self.query, refresh=True)
        self.path.unlink()
        r.prepare(self.query)
        with patch.object(r.shutil, 'disk_usage', return_value=SimpleNamespace(free=r.RESERVE)):
            with self.assertRaisesRegex(r.Refused, 'disk space'):
                r.backup()


if __name__ == '__main__':
    unittest.main()
