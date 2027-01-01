"""Exercise the one-shot D1 queue check offline with SQLite."""
from datetime import datetime, timezone
import json
import sqlite3
import unittest

import outbox_status as status

NOW = datetime(2027, 1, 1, 0, 1, tzinfo=timezone.utc)


class OutboxStatus(unittest.TestCase):
    def setUp(self):
        self.db = sqlite3.connect(':memory:')
        self.addCleanup(self.db.close)
        self.db.row_factory = sqlite3.Row
        self.db.execute('CREATE TABLE counts(day TEXT)')
        self.calls = 0

    def request(self, sql, args):
        self.calls += 1
        self.assertNotRegex(sql.lower(), r'\b(?:id|sealed|iv|ticket)\b')
        self.db.execute('PRAGMA query_only=ON')
        try:
            rows = [dict(row) for row in self.db.execute(sql, args)]
        finally:
            self.db.execute('PRAGMA query_only=OFF')
        return dict(success=True, results=rows, meta=dict(rows_read=5, rows_written=0))

    def create_queue(self):
        self.db.execute('''CREATE TABLE vps_event_outbox(created INTEGER,id TEXT,iv BLOB,sealed BLOB,
            PRIMARY KEY(created,id)) WITHOUT ROWID''')
        self.db.executemany("INSERT INTO vps_event_outbox VALUES(?, 'PRIVATE', 'PRIVATE', 'PRIVATE')",
                            [(int(NOW.timestamp()*1000) - age,) for age in (120000, 5000)])

    def test_never_queued_or_wrong_database(self):
        result = status.collect(self.request, NOW)
        self.assertEqual(self.calls, 1)
        self.assertFalse(result['queueExists'])
        self.assertEqual(result['pending'], 0)
        self.assertIsNone(result['oldestSeconds'])
        self.db.execute('DROP TABLE counts')
        with self.assertRaises(status.seed.Refused):
            status.collect(self.request, NOW)

    def test_older_queue_has_no_claim_history(self):
        self.create_queue()
        result = status.collect(self.request, NOW)
        self.assertEqual(result['pending'], 2)
        self.assertIsNone(result['admissionsToday'])

    def test_pending_across_midnight_and_drained(self):
        self.create_queue()
        self.db.executescript("""
            CREATE TABLE vps_outage_days(day TEXT PRIMARY KEY,admissions INTEGER,ticket TEXT) WITHOUT ROWID;
            INSERT INTO vps_outage_days VALUES('2026-12-31',26,'PRIVATE'),('2027-01-01',3,'PRIVATE');
        """)
        result = status.collect(self.request, NOW)
        self.assertEqual(result['pending'], 2)
        self.assertEqual(result['oldestSeconds'], 120)
        self.assertEqual(result['admissionsToday'], 3)
        self.assertEqual(result['rowsRead'], 10)
        self.assertNotIn('PRIVATE', json.dumps(result))
        self.db.execute('DELETE FROM vps_event_outbox')
        result = status.collect(self.request, NOW)
        self.assertTrue(result['queueExists'])
        self.assertEqual(result['pending'], 0)
        self.assertIsNone(result['oldestSeconds'])
        self.assertEqual(result['admissionsToday'], 3)

    def test_never_reports_empty_if_query_fails(self):
        with self.assertRaises(status.seed.Refused):
            status.collect(lambda *_: {'success': False}, NOW)
        with self.assertRaises(status.seed.Refused):
            status.collect(lambda *_: dict(success=True, results=[], meta=dict(rows_read=0, rows_written=1)), NOW)


if __name__ == '__main__':
    unittest.main()
