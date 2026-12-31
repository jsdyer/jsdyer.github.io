"""Offline parity and failure-path tests for the allow-listed traffic replica."""
import sqlite3
import unittest
from datetime import datetime, timedelta, timezone
from unittest.mock import patch

import history


class Pause(Exception):
    pass


class HistoryTests(unittest.TestCase):
    def setUp(self):
        self.source = sqlite3.connect(':memory:')
        self.local = sqlite3.connect(':memory:')
        self.addCleanup(self.source.close)
        self.addCleanup(self.local.close)
        self.source.row_factory = sqlite3.Row
        history.initialize(self.source)
        self.source.execute('CREATE TABLE owner_sessions(id TEXT, sealed TEXT)')
        self.source.execute('ALTER TABLE action_reach_minutes ADD COLUMN a TEXT')
        self.source.execute('ALTER TABLE counts ADD COLUMN future_field TEXT')
        self.at = datetime(2026, 12, 31, 23, 40, tzinfo=timezone.utc)
        self.m = int(self.at.timestamp() // 60)
        self.reads = []
        self.source.execute('PRAGMA query_only=ON')

    def seed(self, sql, params=()):
        self.source.execute('PRAGMA query_only=OFF')
        self.source.execute(sql, params)
        self.source.commit()
        self.source.execute('PRAGMA query_only=ON')

    def query(self, sql, params):
        self.assertTrue(sql.startswith('SELECT '))
        self.assertNotIn('*', sql)
        self.assertNotIn('OFFSET', sql)
        self.assertNotIn('future_field', sql)
        self.assertNotIn('owner_sessions', sql)
        self.assertNotIn('marks', sql)
        self.assertNotIn('secret', sql)
        self.reads.append((sql, params))
        try:
            plan = self.source.execute('EXPLAIN QUERY PLAN ' + sql, params)
            self.assertTrue(all('SCAN' not in r[-1] for r in plan), sql)
            return [dict(row) for row in self.source.execute(sql, params)]
        except sqlite3.OperationalError as exc:
            if 'no such table' in str(exc):
                raise LookupError(sql) from exc
            raise

    def pull(self, offset=0, query=None):
        return history.sync(self.local, query or self.query, self.at + timedelta(minutes=offset))

    def get(self, sql):
        return self.local.execute(sql).fetchall()

    def test_coverage_dedup_sparse_and_historical_totals(self):
        self.seed("INSERT INTO counts VALUES('2026-12-03','abc','','','pageview',10,0,0,0,0,0,'private')")
        self.seed("INSERT INTO counts VALUES('2026-12-31','site','test','','pageview',5,5,4,5,3,1,'private')")
        self.seed("INSERT INTO counts VALUES('2026-12-31','site','','','click',23,0,0,0,0,0,'private')")
        self.seed("INSERT INTO open_days VALUES('2026-12-25','cool','','15',10,3,2)")
        self.seed("INSERT INTO screened_days VALUES('2026-12-25','cool','',15,11)")
        self.seed("INSERT INTO action_reach_minutes VALUES(?,'abc',2,1,'hidden')", (self.m - 6,))
        self.seed("INSERT INTO traffic_incidents VALUES('29970000-*',29970000,'{}','[]')")
        self.seed("INSERT INTO counter_snapshot VALUES(1,?,'2026-12-25','2026-12-31',13,0,4,3,0,6)", (self.m,))
        result = self.pull()
        self.assertEqual(result['through'], self.m - 2)
        self.assertEqual(result['pending'], [])
        self.assertEqual(self.get('SELECT SUM(total) FROM traffic_screened_days'), [(15,)])
        self.assertEqual(self.get('SELECT SUM(total),SUM(flagged),SUM(reloads) FROM traffic_open_days'),
                         [(13, 4, 3)])
        self.assertEqual(self.get("SELECT SUM(total) FROM counts WHERE type='pageview'"), [(15,)])
        self.assertEqual(self.get('SELECT * FROM action_reach_minutes'), [(self.m - 6, 'abc', 2, 1)])
        self.assertEqual(self.get('SELECT minutes FROM traffic_incidents'), [('[]',)])
        self.assertEqual(self.get('SELECT first,kept FROM counter_snapshot'), [('2026-12-25', 6)])
        self.assertNotIn('future_field', [row[1] for row in self.get('PRAGMA table_info(counts)')])
        self.assertEqual(self.get("SELECT count(*) FROM sqlite_master WHERE name='owner_sessions'"), [(0,)])
        self.reads.clear()
        self.assertEqual(self.pull()['rows'], 0)
        self.assertEqual(self.reads, [])

    def test_rollover_late_correction_and_no_unbounded_replay(self):
        self.seed("INSERT INTO count_minutes VALUES(?,'site','home','','pageview',1,1,1,1,1,0)", (self.m - 3,))
        self.seed("INSERT INTO count_minutes VALUES(?,'site','home','','pageview',1,1,1,1,1,0)", (self.m - 1,))
        self.seed("INSERT INTO counts VALUES('2026-12-31','site','home','','pageview',2,2,2,2,2,0,'private')")
        self.seed("INSERT INTO counter_days VALUES('2026-12-31',?,0,2,0,0,0,0)", (self.m,))
        self.pull()
        self.assertEqual(self.get('SELECT sum(total) FROM count_minutes'), [(1,)])
        self.seed('UPDATE count_minutes SET total=3 WHERE minute=?', (self.m - 3,))
        self.reads.clear()
        self.pull(15)
        self.assertTrue(all('minutes ' in sql for sql, _ in self.reads))
        self.assertEqual(self.get('SELECT sum(total) FROM count_minutes'), [(4,)])
        self.pull(21)  # Jan 1 00:01 UTC, before closure
        self.seed("UPDATE counts SET total=4 WHERE day='2026-12-31'")
        self.seed("UPDATE counter_days SET sealed=1, eligible=4 WHERE day='2026-12-31'")
        self.seed("INSERT INTO counts VALUES('2027-01-01','site','home','','pageview',1,1,1,1,1,0,'private')")
        self.reads.clear()
        self.pull(36)
        self.assertEqual(self.get('SELECT eligible,sealed FROM counter_days'), [(4, 1)])
        self.assertEqual(self.get('SELECT day,total FROM counts ORDER BY day'),
                         [('2026-12-31', 4), ('2027-01-01', 1)])
        self.assertFalse(any(' FROM counts WHERE day<?' in sql for sql, _ in self.reads))

    def test_paged_cold_history_quota_pause_and_resume(self):
        for i in range(6):
            self.seed("INSERT INTO counts VALUES('2026-12-01',?,'','','pageview',1,1,1,1,1,0,'secret')", (f't{i}',))

        def pause(sql, args):
            if ' FROM counts WHERE (' in sql:
                raise Pause()
            return self.query(sql, args)

        with patch.object(history, 'PAGE', 2):
            with self.assertRaises(Pause):
                self.pull(query=pause)
            self.assertEqual(self.get('SELECT count(*) FROM counts'), [(2,)])
            self.assertIn('counts', history.status(self.local)['pending'])
            self.reads.clear()
            self.seed("INSERT INTO use_minutes VALUES(?,'tool',7)", (self.m,))
            self.pull(15)
            self.assertFalse(any(' FROM counts WHERE day<?' in sql for sql, _ in self.reads))
            self.assertEqual(self.get('SELECT count(*) FROM counts'), [(6,)])
            self.assertEqual(self.get('SELECT views FROM use_minutes'), [(7,)])
            self.assertEqual(history.status(self.local)['pending'], [])

    def test_minute_cursor_not_promoted_on_failure(self):
        for i in range(5):
            self.seed("INSERT INTO count_minutes VALUES(?,?,'','','pageview',1,1,1,1,1,0)",
                      (self.m - 8, f't{i}'))

        def pause(sql, args):
            if ' FROM count_minutes WHERE (' in sql:
                raise Pause()
            return self.query(sql, args)

        with patch.object(history, 'PAGE', 2):
            with self.assertRaises(Pause):
                self.pull(query=pause)
            self.assertEqual(history.status(self.local)['through'], 0)
            self.pull(15)
            self.assertEqual(self.get('SELECT sum(total) FROM count_minutes'), [(5,)])
            self.assertGreaterEqual(self.pull(30)['through'], self.m + 28)

    def test_reserve_protects_current_replay_and_lifetime_snapshot(self):
        self.seed("INSERT INTO counter_days VALUES('2026-12-25',?,1,3,0,0,0,0)", (self.m - 8000,))
        self.seed("INSERT INTO counts VALUES('2026-12-01','abc','','','pageview',1,1,1,1,1,0,'hidden')")
        self.seed("INSERT INTO count_minutes VALUES(?,'abc','','','pageview',1,1,1,1,1,0)", (self.m - 3,))

        class Metered:
            lower = False

            def set_backfill(inner, lower):
                inner.lower = lower

            def __call__(inner, sql, args):
                if inner.lower:
                    raise Pause()
                return self.query(sql, args)

        meter = Metered()
        with self.assertRaises(Pause):
            self.pull(query=meter)
        self.assertFalse(meter.lower)
        self.assertEqual(self.get('SELECT eligible FROM counter_days'), [(3,)])
        self.assertEqual(self.get('SELECT total FROM count_minutes'), [(1,)])
        self.assertIn('counts', history.status(self.local)['pending'])
        self.assertNotIn('counter_days', history.status(self.local)['pending'])
        self.seed("INSERT INTO count_minutes VALUES(?,'abc','','','pageview',2,1,1,1,1,0)", (self.m + 3,))
        with self.assertRaises(Pause):
            self.pull(15, meter)
        self.assertEqual(self.get('SELECT sum(total) FROM count_minutes'), [(3,)])
        self.assertFalse(self.pull(30)['pending'])
        self.assertEqual(self.get('SELECT total FROM counts'), [(1,)])

    def test_expired_interrupted_bookmark_and_autocommit(self):
        self.local.isolation_level = None
        for i in range(2):
            self.seed("INSERT INTO detail_minutes VALUES(?, 'abc', 100, 'Chrome', 'clear', 'navigate', 1)",
                      (self.m - history.RETENTION + i,))

        def pause(sql, args):
            if ' FROM detail_minutes WHERE (' in sql:
                raise Pause()
            return self.query(sql, args)

        with patch.object(history, 'PAGE', 1):
            with self.assertRaises(Pause):
                self.pull(query=pause)
        self.assertFalse(self.local.in_transaction)
        self.assertEqual(self.get("SELECT count(*) FROM history_cursor WHERE name='detail_minutes'"), [(1,)])
        history.prune(self.local, self.at + timedelta(minutes=15))
        self.assertEqual(self.get('SELECT count(*) FROM history_cursor'), [(0,)])
        self.assertEqual(self.get('SELECT count(*) FROM detail_minutes'), [(0,)])

    def test_expiry_while_offline_and_recovery_after_long_gap(self):
        self.seed("INSERT INTO use_minutes VALUES(?,'abc',3)", (self.m - 5,))
        self.seed("INSERT INTO use_days VALUES('2026-12-31','abc',3)")
        self.pull()
        history.prune(self.local, self.at + timedelta(days=3))
        self.assertEqual(self.get('SELECT * FROM use_minutes'), [])
        self.assertEqual(self.get('SELECT views FROM use_days'), [(3,)])
        self.seed("INSERT INTO use_days VALUES('2027-01-01','abc',2)")
        result = self.pull(3 * history.DAY)
        self.assertGreaterEqual(result['gaps'], 4)
        self.assertEqual(self.get("SELECT first,through FROM history_gap WHERE name='use_minutes'"),
                         [(self.m - 2, self.m + history.DAY)])
        self.assertEqual(self.get('SELECT sum(views) FROM use_days'), [(5,)])

    def test_optional_missing_and_required_missing_are_visible(self):
        self.seed('DROP TABLE visit_days')
        report = self.pull()
        self.assertEqual(report['missing'], ['visit_days'])
        self.assertIn('visit_days', report['pending'])
        self.seed('DROP TABLE use_minutes')
        with self.assertRaises(LookupError):
            self.pull(15)


if __name__ == '__main__':
    unittest.main()
