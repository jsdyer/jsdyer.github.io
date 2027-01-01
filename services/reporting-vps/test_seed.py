"""Offline handoff rehearsal, including interrupted, stale, and corrupt copies."""
from contextlib import closing
import hashlib
import json
from pathlib import Path
import sqlite3
import tempfile
import unittest
from unittest.mock import patch

import seed


class SeedTest(unittest.TestCase):
    def setUp(self):
        home = tempfile.TemporaryDirectory()
        self.addCleanup(home.cleanup)
        self.path = Path(home.name) / 'fresh.sqlite'
        self.receipt = Path(str(self.path) + '.checked.json')
        self.db = sqlite3.connect(':memory:')
        self.addCleanup(self.db.close)
        self.db.row_factory = sqlite3.Row
        self.db.executescript(seed.SCHEMA + seed.EMPTY + """
            CREATE TABLE owner_sessions(id TEXT PRIMARY KEY,sealed TEXT);
            CREATE TABLE edge_days(day TEXT PRIMARY KEY,summary TEXT);
            CREATE TABLE reports(id TEXT PRIMARY KEY,description TEXT);
            INSERT INTO salts VALUES ('2027-01-01','private');
            INSERT INTO owner_sessions VALUES ('owner','private');
            INSERT INTO edge_days VALUES ('2027-01-01','private');
            INSERT INTO reports VALUES ('id','private');
            INSERT INTO limits VALUES (9,'client','private',10,45);
            INSERT INTO event_limits VALUES (9,'event','opaque',1);
            INSERT INTO counter_days VALUES ('2026-12-31',10,1,10,1,1,1,1);
            INSERT INTO counter_snapshot VALUES (1,10,'2026-12-31','2026-12-31',10,1,1,1,1,6);
            INSERT INTO public_page_totals VALUES (1,10,'2027-01-01',15,14,'2026-12-31','2026-12-31',15,
                '2026-12-31','2026-12-31',14);
            INSERT INTO action_days VALUES ('2027-01-01','tool',12,7);
            INSERT INTO action_reach_minutes VALUES (2,'tool',12,7,'{}','{}','{}');
            INSERT INTO owner_traffic_exclusions VALUES ('id','digest',4,0,10);
            INSERT INTO automation_minutes VALUES (1,2,3,1,2,1,'{}','{}','{}');
            INSERT INTO d1_budget_days(day,rowsRead) VALUES ('2027-01-01',5);
        """)
        self.db.executemany("""INSERT INTO counts (day,tool,experiment,variant,type,total,screened,included,known,opened)
            VALUES ('2026-12-31',?,'','','pageview',1,1,1,1,1)""", [(f'tool{i}',) for i in range(12)])
        self.db.commit()
        self.calls = []

    def query(self, sql, args):
        self.assertTrue(sql.startswith('SELECT '))
        self.assertNotIn('OFFSET', sql)
        self.calls.append(sql)
        rows = [dict(row) for row in self.db.execute(sql, args)]
        return dict(success=True, results=rows, meta=dict(rows_read=len(rows),rows_written=0))

    def test_exact_read_only_roundtrip(self):
        self.assertEqual(len(seed.TABLES),75)
        self.assertFalse(set(seed.mirror.history.TABLES) - set(seed.TABLES))
        self.db.execute('PRAGMA query_only=ON')
        with patch.object(seed, 'PAGE', 2):
            self.assertGreater(seed.publish(self.path, self.query), 0)
            self.assertFalse(self.receipt.exists())
            self.assertGreater(seed.publish(self.path, self.query, True), 0)
        self.assertTrue(any('FROM "counts" WHERE (' in q for q in self.calls))
        self.assertEqual(self.path.stat().st_mode & 0o777,0o600)
        self.assertEqual(self.receipt.stat().st_mode & 0o777,0o600)
        checks = json.loads(self.receipt.read_text())
        self.assertTrue(checks['verified'])
        self.assertEqual(checks['sha256'], hashlib.sha256(self.path.read_bytes()).hexdigest())
        with closing(sqlite3.connect(self.path)) as local:
            self.assertEqual(local.execute('SELECT sum(total) FROM traffic_open_days').fetchone()[0],12)
            self.assertEqual(local.execute('SELECT sum(total) FROM traffic_screened_days').fetchone()[0],12)
            self.assertEqual(local.execute('SELECT count(*) FROM event_limits').fetchone()[0],1)
            self.assertEqual(local.execute('SELECT count(*) FROM salts').fetchone()[0],0)
            self.assertEqual(local.execute('SELECT count(*) FROM limits').fetchone()[0],0)
            self.assertEqual(local.execute('SELECT a FROM action_reach_minutes').fetchone()[0],'{}')
            self.assertEqual(local.execute('SELECT family FROM owner_traffic_exclusions').fetchone()[0],4)
            self.assertFalse({'owner_sessions','edge_days','reports'} & set(seed.schema(local)))
            self.assertTrue({'current_audience_marks','live_audience_rollups'} <= set(seed.schema(local)))
        self.assertNotIn(b'private', self.path.read_bytes())

    def test_all_restarts_seek_an_index(self):
        # Exercise the actual query generator, including empty source tables.
        # A one-row fake response is consumed by the local insert only.
        with closing(sqlite3.connect(':memory:')) as local:
            local.executescript(seed.SCHEMA)
            with patch.object(seed, 'PAGE', 1):
                for name in seed.TABLES:
                    class Discard:
                        def execute(self, sql, params=()):
                            if sql.startswith('PRAGMA'):
                                return local.execute(sql,params)
                            if not sql.startswith('INSERT '):
                                raise AssertionError('Unexpected local statement')
                    keys = local.execute(f'PRAGMA table_info("{name}")').fetchall()
                    stages = []
                    def plan(sql, params):
                        stages.append(sql)
                        if not params:
                            return [{c[1]: 1 if c[2].upper() == 'INTEGER' else 'key' for c in keys}]
                        rows = local.execute('EXPLAIN QUERY PLAN ' + sql, params).fetchall()
                        self.assertTrue(rows and all('SEARCH ' in r[3] for r in rows), (name, rows))
                        return []
                    seed.source_rows(Discard(), plan, name, check=False)
                    self.assertEqual(len(stages), 2)

    def test_blocks_mixed_boundary(self):
        def changing(sql,args):
            if 'FROM "view_week_days"' in sql:
                self.db.execute('UPDATE action_days SET measured=measured+1')
            return self.query(sql,args)
        with self.assertRaisesRegex(seed.Refused,'source changed'):
            seed.publish(self.path,changing)
        self.assertEqual(list(self.path.parent.iterdir()),[])

    def test_changed_same_total_and_stale_receipt(self):
        seed.publish(self.path,self.query)
        self.db.execute('UPDATE d1_budget_days SET rowsRead=200')
        self.db.execute("INSERT INTO unusual_days VALUES ('2027-01-01','x',3)")
        seed.publish(self.path,self.query,True)
        self.assertTrue(self.receipt.exists())
        self.db.execute("UPDATE counts SET tool='replacement' WHERE tool='tool1'")
        with self.assertRaisesRegex(seed.Refused,'differs in counts'):
            seed.publish(self.path,self.query,True)
        self.assertFalse(self.receipt.exists())

    def test_schema_changes_and_quota_stop(self):
        with patch.object(seed,'ROW_LIMIT',1020),self.assertRaisesRegex(seed.Refused,'allowance'):
            seed.publish(self.path,self.query)
        self.assertFalse(self.path.exists())
        self.db.execute('ALTER TABLE counts ADD COLUMN new_key TEXT')
        with self.assertRaisesRegex(seed.Refused,'schema'):
            seed.publish(self.path,self.query)
        self.assertFalse(self.path.exists())

    def test_no_overwrite_or_dirty_check(self):
        self.path.symlink_to(self.path.parent/'unknown')
        with self.assertRaises(seed.Refused):
            seed.publish(self.path,self.query)
        self.assertFalse(self.calls)
        self.path.unlink()
        seed.publish(self.path,self.query)
        with self.assertRaises(seed.Refused):
            seed.publish(self.path,self.query)
        wal = Path(str(self.path)+'-wal')
        wal.write_bytes(b'unresolved')
        with self.assertRaisesRegex(seed.Refused,'sidecars'):
            seed.publish(self.path,self.query,True)
        self.assertEqual(wal.read_bytes(),b'unresolved')
        self.assertFalse(self.receipt.exists())

    def test_interrupt_bad_metadata_and_cursor(self):
        def failure(sql,args):
            if 'FROM "counts"' in sql:
                raise OSError('fixture')
            return self.query(sql,args)
        with self.assertRaises(OSError):
            seed.publish(self.path,failure)
        self.assertFalse(self.path.exists())
        with self.assertRaises(seed.Refused):
            seed.publish(self.path,lambda *a: {'success':True,'results':[],'meta':{}},False)
        def stuck(sql,args):
            data = self.query(sql,args)
            if 'FROM "counts"' in sql:
                data['results'][1] = data['results'][0]
            return data
        with self.assertRaisesRegex(seed.Refused,'Non-advancing'):
            seed.publish(self.path,stuck)
        self.assertFalse(self.path.exists())

    def test_private_destination(self):
        self.path.parent.chmod(0o755)
        with self.assertRaisesRegex(seed.Refused,'private'):
            seed.publish(self.path,self.query)
        self.assertFalse(self.calls)


if __name__ == '__main__':
    unittest.main()
