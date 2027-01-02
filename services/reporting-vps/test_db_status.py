"""Read-only local reporting checks against the production seed schema."""
from contextlib import redirect_stdout
from io import StringIO
import json
from pathlib import Path
import sqlite3
import tempfile
import unittest
from unittest.mock import patch

import db_status as status
import seed

NOW = 1798801200000  # 2027-01-01 11:00 UTC


class DatabaseStatus(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.reports = sqlite3.connect(self.root / 'reports.sqlite', isolation_level=None)
        self.inbox = sqlite3.connect(self.root / 'inbox.sqlite', isolation_level=None)
        self.addCleanup(self.reports.close)
        self.addCleanup(self.inbox.close)
        self.inbox.executescript("""
            PRAGMA journal_mode=WAL;
            CREATE TABLE state(lastDelivery INTEGER, applied INTEGER, duplicates INTEGER, fingerprint TEXT);
            INSERT INTO state VALUES(1798801180000, 22, 4, 'PRIVATE');
            CREATE TABLE inbox(seq INTEGER PRIMARY KEY, id TEXT UNIQUE, payload BLOB);
            CREATE INDEX todo ON inbox(seq) WHERE payload IS NOT NULL;
            INSERT INTO inbox VALUES(1,'PRIVATE',NULL),(2,'PRIVATE-ID','PRIVATE');
        """)
        self.reports.executescript('PRAGMA journal_mode=WAL;' + seed.SCHEMA + """
            CREATE TABLE _cc_base(total INTEGER);
            INSERT INTO _cc_base VALUES(29);
            INSERT INTO counts(day,tool,experiment,variant,type,total)
              VALUES ('2026-12-31','PRIVATE','','','pageview',10),
                     ('2027-01-01','PRIVATE','','','pageview',19),
                     ('2027-01-01','PRIVATE','','','click',6);
        """)
        self.reports.executemany(
            """INSERT INTO count_minutes(minute,tool,experiment,variant,type,total)
               VALUES (?,'PRIVATE','','',?,?)""",
            [(NOW//60000 - age, event, views) for age, event, views in [
                (16, 'pageview', 4), (15, 'pageview', 2), (2, 'click', 6), (1, 'pageview', 5), (0, 'pageview', 8)]])
        self.status = self.root / 'status.json'
        self.status.write_text(json.dumps(dict(phase='live', error=None, updated=NOW, secret='PRIVATE')))

    def test_worker_routes_only_complete_minutes(self):
        self.reports.execute('''CREATE TABLE worker_route_minutes(minute,route,method,status,calls,singapore,
                              sgSource,siteOrigin,repeats,pageviews)''')
        self.reports.executemany('INSERT INTO worker_route_minutes VALUES(?,?,?,?,?,?,?,?,?,?)',
            [(NOW//60000-age, '/event-backup', 'POST', 204, 2, 1, 2, 2, 0, 1) for age in (0, 1, 3, 16)])
        self.reports.commit()
        result=status.collect(self.root, NOW)
        self.assertEqual(result['reports']['workerRoutes'],[dict(route='/event-backup', method='POST',
            status=204,calls=4,singapore=2,sgSource=4,siteOrigin=4,repeats=0,pageviews=2)])

    def test_reading_wal_uses_only_aggregates_and_complete_minutes(self):
        before = [db.execute('PRAGMA data_version').fetchone() for db in (self.inbox, self.reports)]
        result = status.collect(self.root, NOW, check=True)
        self.assertTrue(result['healthy'])
        self.assertEqual(result['reports']['raw'], 29)
        self.assertEqual(result['reports']['dayRaw'], 19)
        self.assertEqual(result['reports']['recentRaw'], 7)
        self.assertEqual(result['inbox']['pending'], 1)
        self.assertEqual(result['inbox']['duplicates'], 4)
        self.assertIsNone(result['workload'])
        self.assertTrue(result['reports']['rawMatches'])
        self.assertGreater(result['reports']['walBytes'], 0)
        self.assertNotIn('PRIVATE', json.dumps(result))
        self.assertEqual(before, [db.execute('PRAGMA data_version').fetchone() for db in (self.inbox, self.reports)])

    def test_operations_counts_real_tables_and_wal_without_changing_the_database(self):
        file = self.root / 'operations.sqlite'
        db = sqlite3.connect(file, isolation_level=None)
        self.addCleanup(db.close)
        db.executescript("""
            PRAGMA journal_mode=WAL;
            CREATE TABLE private_names(id INTEGER PRIMARY KEY AUTOINCREMENT, n INTEGER);
            CREATE VIEW private_view AS SELECT * FROM private_names;
            INSERT INTO private_names(n) VALUES (1);
        """)
        before = db.execute('PRAGMA data_version').fetchone()
        data = status.collect(self.root, NOW, check=True)
        ops = data['operations']
        self.assertTrue(data['healthy'])
        self.assertTrue(ops['quickCheck'])
        self.assertEqual(ops['tables'], 1)
        self.assertEqual(ops['fileBytes'], file.stat().st_size)
        self.assertEqual(ops['walBytes'], (self.root / 'operations.sqlite-wal').stat().st_size)
        self.assertGreater(ops['walBytes'], 0)
        self.assertEqual(before, db.execute('PRAGMA data_version').fetchone())
        with redirect_stdout(StringIO()) as output:
            status.show(data)
        self.assertRegex(output.getvalue(), r'operations +file .*WAL .*tables 1.*quick_check OK')
        self.assertNotIn('private_names', json.dumps(data) + output.getvalue())
        # Simulate a failed quick_check for this file only, without relying
        # on differences in how SQLite versions diagnose corrupt pages.
        connect = sqlite3.connect

        class FailedCheck(sqlite3.Connection):
            def execute(self, sql, *args):
                if sql == 'PRAGMA quick_check(1)':
                    return super().execute("SELECT 'failure in private_names'")
                return super().execute(sql, *args)

        def open_db(path, **kw):
            if 'operations.sqlite' in path:
                kw['factory'] = FailedCheck
            return connect(path, **kw)

        with patch.object(status.sqlite3, 'connect', side_effect=open_db):
            failure = status.collect(self.root, NOW, check=True)
        self.assertFalse(failure['healthy'])
        self.assertFalse(failure['operations']['quickCheck'])
        self.assertNotIn('private_names', json.dumps(failure))

    def test_missing_operations_file_is_optional_only_before_import(self):
        before = status.collect(self.root, NOW)
        self.assertNotIn('operations', before)
        self.assertTrue(before['healthy'])
        (self.root / 'operations.sqlite.checked.json').write_text('{}')
        result = status.collect(self.root, NOW)
        self.assertFalse(result['healthy'])
        self.assertEqual(result['operations'], dict(unavailable=True))
        self.assertFalse((self.root / 'operations.sqlite').exists())

    def test_usage_by_day(self):
        reports = dict(statements=25, rowsReturned=14, rowsChanged=7, errors=1, secret='PRIVATE')
        inbox = dict(statements=24, rowsReturned=8, rowsChanged=15, errors=0)
        then = NOW - 86400000
        row = dict(reports=reports, inbox=inbox, since=then)
        (self.root / 'workload.json').write_text(json.dumps(dict(
            version=1, updated=NOW-15000, days={'2026-12-31': row})))
        self.assertIsNone(status.collect(self.root, NOW)['workload'])
        result = status.collect(self.root, NOW, '2026-12-31', minutes=1)
        self.assertEqual(result['reports']['dayRaw'], 10)
        self.assertEqual(result['reports']['recentRaw'], 5)
        self.assertNotIn('quickCheck', result['reports'])
        self.assertEqual(result['workload']['combined'], dict(
            statements=49, rowsReturned=22, rowsChanged=22, errors=1))
        self.assertEqual(result['workload']['ageSeconds'], 15)
        with redirect_stdout(StringIO()) as output:
            status.show(result)
        self.assertIn('Rows returned', output.getvalue())
        self.assertEqual(result['workloadDatabases'], ['reports', 'inbox'])
        self.assertIn('reports and inbox only', output.getvalue())
        self.assertNotIn('PRIVATE', output.getvalue() + json.dumps(result))

    def test_stale_capture_error_and_drift(self):
        self.assertFalse(status.collect(self.root, NOW+31000)['healthy'])
        self.reports.execute('UPDATE _cc_base SET total=100')
        self.assertFalse(status.collect(self.root, NOW, check=True)['healthy'])
        self.status.write_text(json.dumps(dict(phase='capture', error='PRIVATE', updated=NOW)))
        result = status.collect(self.root, NOW)
        self.assertFalse(result['healthy'])
        self.assertNotIn('reports', result)
        self.assertNotIn('PRIVATE', json.dumps(result))

    def test_busy_or_missing_database_cannot_be_created(self):
        with self.assertRaises(FileNotFoundError):
            status.inspect_db(self.root, 'absent', '2027-01-01', 0, 15, False)
        self.assertFalse((self.root / 'absent.sqlite').exists())
        with patch.object(status.sqlite3, 'connect', wraps=sqlite3.connect) as connect:
            status.collect(self.root, NOW)
        for call in connect.call_args_list:
            self.assertTrue(call.args[0].endswith('?mode=ro'))
            self.assertTrue(call.kwargs['uri'])


if __name__ == '__main__':
    unittest.main()
