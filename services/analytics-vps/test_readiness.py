"""No network, live database or production identifiers."""
from contextlib import redirect_stdout
from datetime import datetime, timedelta, timezone
import fcntl
import io
import json
from pathlib import Path
import sqlite3
import tempfile
import unittest
from unittest.mock import patch

import history
import mirror
import readiness
import verify


class AuditTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        (self.root/'lock').touch()
        self.now = datetime(2027, 1, 3, 12, 5, tzinfo=timezone.utc)
        self.path = self.root/'analytics.sqlite3'
        db = sqlite3.connect(self.path)
        history.initialize(db)
        for days in (2, 1, 0):
            now = self.now - timedelta(days=days)
            day = str(now.date()-timedelta(days=1))
            minute = int(now.timestamp() // 60)
            yesterday = (minute // 1440 - 1)*1440
            with db:
                db.execute("INSERT INTO counts VALUES(?,'tool-private','','','pageview',1,1,1,1,1,0)", (day,))
                db.execute("INSERT INTO count_minutes VALUES(?,'tool-private','','','pageview',1,1,1,1,1,0)", (yesterday,))
                db.execute("INSERT INTO detail_minutes VALUES(?,'tool-private',1,'Chrome','clear','navigate',1)", (yesterday,))
                db.execute('INSERT INTO counter_days VALUES(?,?,1,1,0,0,0,0)', (day,minute))
                db.execute("INSERT OR REPLACE INTO counter_snapshot VALUES(1,?,'2026-12-31',?,?,0,0,0,0,?)",
                           (minute,day,3-days,3-days))
                db.execute('INSERT OR REPLACE INTO public_page_totals VALUES(1,?,?,?,?)',
                           (minute,str(now.date()),3-days,3-days))
                for name in history.TABLES:
                    db.execute('INSERT OR REPLACE INTO history_state VALUES(?,?,?)',
                               (name,minute-2880,minute-2 if name in history.MINUTES else minute))
            history.prune(db, now)
            with db:
                comparison = verify.check(db,now)
            self.assertEqual(comparison['status'],'match')
        sync = history.status(db)
        self.last = dict(state='ok', at=self.now.isoformat(), sync=sync,
                         baseline=mirror.baseline(db,sync), comparison=comparison)
        self.status()
        db.close()

    def status(self):
        (self.root/'status.json').write_text(json.dumps(self.last))

    def mutate(self,sql):
        db = sqlite3.connect(self.path)
        with db:
            db.execute(sql)
        db.close()

    def run_audit(self,days=3):
        return readiness.audit(self.root,self.now,days)

    def test_local_only(self):
        def files():
            return {p.name:(p.read_bytes(),p.stat().st_mtime_ns) for p in self.root.iterdir()}
        before = files()
        with patch.object(mirror,'reader',side_effect=AssertionError()):
            r = self.run_audit()
        self.assertEqual(before,files())
        self.assertEqual(r['mirror'],'matched',r)
        self.assertEqual(r['independentDelivery'],'unverified')
        self.assertIn('Keep D1 active',readiness.summary(r))
        self.assertEqual(r['lastSuccessfulRun'],self.now.isoformat())
        self.assertNotIn('tool-private',json.dumps(r))
        self.assertEqual(self.run_audit(4)['mirror'],'hold')

    def test_last_attempt_and_backfill(self):
        self.last.update(state='paused',reason='private')
        self.status()
        r = self.run_audit()
        self.assertIsNone(r['lastSuccessfulRun'])
        self.assertEqual(r['mirror'],'hold')
        self.assertIsNotNone(r['coreBefore'])
        self.assertNotIn('private',json.dumps(r))
        self.last.update(state='ok')
        self.status()
        self.mutate("INSERT INTO history_backfill VALUES('counts','2026-12-30')")
        r = self.run_audit()
        self.assertEqual(r['history'],'waiting')
        self.assertEqual(r['pending'],1)
        self.assertEqual(r['mirror'],'hold')

    def test_late_daily_edit_despite_matching_prefix(self):
        for day,delta in [('2026-12-31',1),('2027-01-01',-1)]:
            self.mutate(f"UPDATE counts SET total=total+({delta}) WHERE day='{day}'")
        r = self.run_audit()
        self.assertEqual(r['history'],'match')
        self.assertEqual(r['replay'],'match')
        self.assertEqual(r['closed']['2026-12-31'],'mismatch')
        self.assertEqual(r['mirror'],'hold')

    def test_history_and_replay(self):
        self.mutate("UPDATE public_page_totals SET past=4")
        self.assertEqual(self.run_audit()['history'],'mismatch')
        self.mutate("UPDATE public_page_totals SET past=3")
        self.mutate('DELETE FROM detail_minutes')
        r = self.run_audit()
        self.assertEqual(r['replay'],'mismatch')
        self.assertEqual(r['mirror'],'hold')

    def test_checkpoint_and_gap(self):
        self.mutate("UPDATE history_state SET through=through-60 WHERE name='count_minutes'")
        r=self.run_audit()
        self.assertEqual(r['stale'],1)
        self.assertEqual(r['mirror'],'hold')
        self.mutate("UPDATE history_state SET through=through+60 WHERE name='count_minutes'")
        self.mutate("INSERT INTO history_gap VALUES('crawler_minutes',1,4)")
        r=self.run_audit()
        self.assertEqual(r['mirror'],'hold')
        self.assertEqual(r['gaps'],1)

    def test_stale_last_sync_and_unresolved_old_mismatch(self):
        r = readiness.audit(self.root,self.now+timedelta(minutes=31))
        self.assertEqual(r['mirror'],'hold')
        self.mutate("INSERT INTO vps_parity VALUES('2026-12-30','mismatch',1,'{}')")
        r = self.run_audit()
        self.assertEqual(r['savedMismatches'],1)
        self.assertEqual(r['mirror'],'hold')

    def test_busy_or_dirty_snapshot(self):
        with (self.root/'lock').open('rb') as lock:
            fcntl.flock(lock,fcntl.LOCK_EX)
            with self.assertRaises(BlockingIOError):
                self.run_audit()
        Path(str(self.path)+'-wal').write_bytes(b'pending changes')
        with self.assertRaises(BlockingIOError):
            self.run_audit()

    def test_first_sync_distinct_from_recovery(self):
        (self.root/'status.json').unlink()
        def run(*options):
            with patch.object(readiness, 'STATE', self.root), patch('sys.argv', ['readiness.py', *options]), \
                    redirect_stdout(io.StringIO()) as out:
                self.assertEqual(readiness.main(), 2)
                return out.getvalue()
        with (self.root/'lock').open('rb') as lock:
            fcntl.flock(lock, fcntl.LOCK_EX)
            self.assertIn('in progress', run())
            self.assertEqual(json.loads(run('--json'))['mirror'], 'unavailable')
        journal = Path(str(self.path)+'-wal')
        journal.write_bytes(b'pending')
        self.assertIn('pending journal', run())
        self.assertEqual(journal.read_bytes(), b'pending')
        self.assertFalse((self.root/'status.json').exists())

    def test_absent_database_stays_absent(self):
        self.path.unlink()
        with self.assertRaises(sqlite3.OperationalError):
            self.run_audit()
        self.assertFalse(self.path.exists())
