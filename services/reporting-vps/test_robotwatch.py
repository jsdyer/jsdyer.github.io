"""Private read-only comparisons, with no calls to Cloudflare or a VPS."""
from contextlib import redirect_stdout
from datetime import datetime, timezone
from io import StringIO
import os
from pathlib import Path
import sqlite3
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

import robotwatch as rw

SCHEMA = """
CREATE TABLE _cc_intake_minutes (
    minute INTEGER,route TEXT,method TEXT,status INTEGER,calls INTEGER,sgSource INTEGER,
    PRIMARY KEY (minute,route,method,status)) WITHOUT ROWID;
CREATE TABLE _cc_intake_coverage (
    minute INTEGER PRIMARY KEY,mask INTEGER,peak INTEGER,peakSecond INTEGER);
CREATE TABLE worker_route_minutes (
    minute INTEGER,route TEXT,method TEXT,status INTEGER,calls INTEGER,singapore INTEGER,
    sgSource INTEGER,siteOrigin INTEGER,repeats INTEGER,pageviews INTEGER,
    PRIMARY KEY(minute,route,method,status)) WITHOUT ROWID;
CREATE TABLE worker_legacy_minutes (
    minute INTEGER,kind TEXT,format TEXT,calls INTEGER,singapore INTEGER,sgSource INTEGER,
    PRIMARY KEY(minute,kind,format)) WITHOUT ROWID;
"""


class RobotWatch(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.path = self.root/'reports.sqlite'
        self.db = sqlite3.connect(self.path)
        self.addCleanup(self.db.close)
        self.db.executescript('PRAGMA journal_mode=WAL;' + SCHEMA)
        os.chmod(self.path, 0o600)
        self.start = m = int(datetime(2027,1,1,tzinfo=timezone.utc).timestamp() // 60)
        self.db.executemany('INSERT INTO _cc_intake_coverage VALUES(?,?,?,?)', [
            (m,1,2,m*60+42),(m+1,63,2,m*60+67),(m+2,63,0,None),
            (m+60,63,99999,(m+60)*60)])
        self.db.executemany('INSERT INTO _cc_intake_minutes VALUES(?,?,?,?,?,?)', [
            (m,'/event','POST',204,9,4),(m,'/event','OPTIONS',204,3,0),
            (m,'/poll','GET',503,1,0),(m,'/total','GET',200,3,1),
            (m,'/coolcode-intake/v1','POST',200,37,0),
            (m,'/coolcode-intake/v1','GET',200,2,0),
            (m,'@poll-refresh','GET',200,1,0),(m+1,'@poll-refresh','GET',0,1,0),
            (m+1,'/private-url','private-method',403,2,0),
            (m+1,'/event','POST',0,1,0),
            (m+60,'/event','POST',204,99999,0)])
        self.db.executemany('INSERT INTO worker_route_minutes VALUES(?,?,?,?,?,?,?,0,0,0)', [
            (m,'/event','POST',204,8,6,5),(m,'/event','OPTIONS',204,6,4,3),
            (m,'/event-backup','OPTIONS',204,2,1,1),
            (m,'/poll','GET',200,1,0,0),(m+1,'/private-name','GET',403,3,2,1),
            (m-1,'/event','POST',204,99999,0,0)])
        self.db.executemany('INSERT INTO worker_legacy_minutes VALUES(?,?,?,?,0,0)', [
            (m,'preflight','private-label',6),(m,'pageview','plain',4),
            (m,'suggestion','plain',3),(m,'private-kind','plain',1),
            (m+60,'suggestion','plain',99999)])
        self.db.commit()

    def render(self, offset=0):
        out = StringIO()
        with redirect_stdout(out):
            rw.report(self.db, self.start+offset, self.start+offset+60)
        rendered = out.getvalue()
        for hidden in ('private-', '99,999', '99999'):
            self.assertNotIn(hidden, rendered)
        return rendered

    def test_separate_sources_and_methods(self):
        self.db.execute('PRAGMA query_only=ON')
        text = self.render()
        for fragment in ('Public calls 19', '16 in the minute starting 2027-01-01 00:00',
                         'Busiest recorded second  2 at 2027-01-01 00:00:42',
                         'full 2 of 60 · partial 1 · unknown 57',
                         'bridge  POST 37 · health GET 2',
                         'refresh attempts to Worker 2 · 4xx/5xx 0 · no reply 1',
                         '20 samples across 2 of 60', 'pageviews 4 · suggestions 3 · other 1',
                         '14 of 20 samples (70.0%)', '480 calls', 'Calls without an HTTP response  1'):
            self.assertIn(fragment, text)
        self.assertRegex(text, r'/event-backup\s+2\s+0\s+0\s+2\s+0\s+0\s+1\s+1')
        self.assertRegex(text, r'/event\s+14\s+8\s+0\s+6\s+0\s+0\s+8\s+10')

    def test_missing_coverage_does_not_claim_zero(self):
        text = self.render(100)
        self.assertIn('Traffic is unknown.', text)
        self.assertNotIn('Public calls 0', text)
        self.assertNotIn('would', text)
        self.assertNotIn('repeated for 24 h', text)
        self.db.executescript('DROP TABLE _cc_intake_coverage; DROP TABLE worker_legacy_minutes;')
        text = self.render()
        self.assertIn('No VPS request meter', text)
        self.assertIn('20 samples', text)
        self.assertIn('no report-type breakdown', text)
        self.db.execute('DROP TABLE worker_route_minutes')
        self.assertIn('No Worker route meter', self.render())

    def test_host_samples(self):
        self.assertIn('no hostname information', self.render())
        self.db.execute('CREATE TABLE worker_host_minutes(minute,host,route,method,status,calls,sgSource)')
        self.db.executemany('INSERT INTO worker_host_minutes VALUES(?,?,?,?,?,?,?)', [
            (self.start,'original','/event','POST',204,5,2),
            (self.start,'original','/event','OPTIONS',204,4,2),
            (self.start+59,'original','/poll','GET',200,1,0),
            (self.start+60,'api','/event','POST',204,99999,0),
            (self.start,'api','/event-backup','POST',202,2,1),
            (self.start,'private-host','/private-route','POST',204,99999,0)])
        text = self.render()
        for value in ('12 of 20 samples','api.coolcode.ca · calls 2','workers.dev · calls 10',
                      '/event POST 5 OPTIONS 4','last /event 2027-01-01 00:00 UTC',
                      'last 2027-01-01 00:59 UTC','/event-backup POST 2 OPTIONS 0'):
            self.assertIn(value, text)

    def test_window(self):
        self.assertEqual(rw.window(60,'2027-01-01T01:00Z',self.start+9000),
                         (self.start, self.start+60))
        self.assertEqual(rw.window(1440,None,self.start),(self.start-1440,self.start))
        for minutes, through in [(0,None),(1441,None),(1,'2027-01-02T00:00Z'),
                                 (30,'2027-01-01T00:00'),(1,'2027-01-01T0:0Z')]:
            with self.assertRaises(ValueError):
                rw.window(minutes,through,self.start)

    def test_bad_data_fails_closed(self):
        self.db.execute('UPDATE _cc_intake_coverage SET peakSecond=0')
        with self.assertRaises(ValueError):
            self.render()
        self.db.execute('DROP TABLE _cc_intake_coverage')
        self.db.execute("UPDATE worker_route_minutes SET calls='private-label'")
        with self.assertRaises(ValueError):
            self.render()

    def test_local_wal_and_private_mode(self):
        account = SimpleNamespace(pw_uid=1001, pw_gid=1002)
        real_stat = Path.lstat

        def owned(path):
            info = real_stat(path)
            return SimpleNamespace(st_mode=info.st_mode, st_uid=account.pw_uid)

        output = StringIO()
        with patch.object(rw, 'DATA', self.root), patch.object(rw.pwd, 'getpwnam', return_value=account), \
                patch.object(rw.os, 'geteuid', return_value=account.pw_uid), patch.object(Path, 'lstat', owned), \
                patch.object(rw.time, 'time', return_value=(self.start+60)*60), \
                patch.object(rw.sys, 'argv', ['robotwatch.py']), redirect_stdout(output):
            rw.main()
            os.chmod(self.path, 0o640)
            with self.assertRaises(PermissionError):
                rw.main()
        self.assertIn('Public calls 19', output.getvalue())
        self.assertIn('20 samples', output.getvalue())
        self.assertNotIn('private-', output.getvalue())


if __name__ == '__main__':
    unittest.main()
