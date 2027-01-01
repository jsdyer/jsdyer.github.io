"""Rehearse local read-only traffic reports. No network or client records."""
from contextlib import redirect_stdout
from datetime import datetime, timezone
from io import StringIO
import os
from pathlib import Path
from types import SimpleNamespace
import sqlite3
import tempfile
import unittest
from unittest.mock import patch

import robots
import seed


class PrivateAnalytics(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.data = Path(tmp.name)
        self.db = sqlite3.connect(self.data/'reports.sqlite')
        self.addCleanup(self.db.close)
        os.chmod(self.data/'reports.sqlite',0o600)
        self.db.executescript('PRAGMA journal_mode=WAL;' + seed.SCHEMA + """
            CREATE TABLE _cc_pulse(second INTEGER,tool TEXT,nav TEXT,bot TEXT,views INTEGER,
                 PRIMARY KEY(second,tool,nav,bot)) WITHOUT ROWID;
            CREATE TABLE _cc_pulse_minutes(minute INTEGER,tool TEXT,nav TEXT,bot TEXT,views INTEGER,
                 PRIMARY KEY(minute,tool,nav,bot)) WITHOUT ROWID;
            INSERT INTO visit_days VALUES('2027-01-01',12,7,0,0,0,0,0,0,0,0,0,0);
            INSERT INTO counter_days VALUES('2027-01-01',1,0,14,2,1,1,2);
            INSERT INTO owner_traffic_exclusions VALUES('private-owner','secret',4,0,0);
        """)
        self.start = m = int(datetime(2027,1,1,tzinfo=timezone.utc).timestamp()//60)
        self.db.executemany("""INSERT INTO count_minutes
          (minute,tool,experiment,variant,type,total,screened,included,known,opened,refreshed)
          VALUES(?,?,'','',?,?,?,?,?,?,?)""",[
            (m-1440,'a','pageview',11,0,0,0,0,0),
            (m,'a','pageview',13,13,12,13,10,2),
            (m+1,'site','pageview',4,4,4,4,4,0),
            (m+2,'a','click',99999,0,0,0,0,0),
            (m+60,'b','pageview',99999,0,0,0,0,0)])
        self.db.execute("INSERT INTO open_minutes VALUES (?,'a','',11,11,0,0)", (m-1440,))
        self.db.executemany("INSERT INTO detail_minutes VALUES(?,?,?,?,?,?,?)",[
            (m,'a',64496,'Chrome','clear','navigate',8),
            (m,'a',64497,'Chrome','clear','navigate',2),
            (m,'a',64496,'Chrome','clear','reload',2),
            (m,'a',64499,'Unknown','Script','navigate',1),
            (m+1,'site',0,'not-authorized','clear','history',4)])
        self.db.execute("INSERT INTO crawler_minutes VALUES(?,'a','Googlebot','outside',1)",(m,))
        self.db.execute("INSERT INTO automation_minutes VALUES(?,13,13,0,0,1,'{}','{}','{}')",(m,))
        for offset in (1,2):
            bits='{"w1":3,"growth":{"n":100,"secret":"private"}}'
            self.db.execute("INSERT INTO action_reach_minutes VALUES(?,'a',5,2,?,?,?)",(m+offset,bits,bits,bits))
        self.db.executemany("INSERT INTO _cc_pulse VALUES(?,'a','navigate','Googlebot',?)",
                            [(m*60+57,3),(m*60+62,5),(m*60+72,1)])
        self.db.executemany("INSERT INTO _cc_pulse_minutes VALUES(?,'a','navigate',?,?)",
                            [(m,'Googlebot',3),(m+1,'Googlebot',6),(m+5,'unclassified',12)])
        self.db.commit()
        self.db.execute('PRAGMA query_only=ON')

    def render(self, *args):
        output = StringIO()
        with redirect_stdout(output):
            robots.report(self.db,self.start,self.start+60,*args)
        text = output.getvalue()
        for private in ('private-owner','secret','not-authorized','99999','99,999'):
            self.assertNotIn(private,text)
        return text

    def test_rolling_peaks_and_boundaries(self):
        self.assertEqual(robots.peak({9:1,10:5,19:3},0,20,10),(8,10))
        self.assertEqual(robots.peak({0:5,2:5},0,3,1),(5,0))
        self.assertIsNone(robots.peak({},0,60,1))
        self.assertIsNone(robots.peak({0:5},0,2,10))
        with self.assertRaises(ValueError):
            robots.window(SimpleNamespace(history=None,minutes=1441,through=None),self.start+60)
        self.assertEqual(robots.window(SimpleNamespace(history=None,minutes=60,through='2027-01-01T01:00Z'),
                                       self.start+60),(self.start,self.start+60))
        self.assertEqual(robots.window(SimpleNamespace(history='2027-01-01',minutes=None,through=None),
                                       self.start+1500),(self.start,self.start+1440))

    def test_legacy_and_compact_minutes_are_combined_once(self):
        result = self.render()
        for phrase in ('Raw views 17 | eligible tool opens 10 | eligible site opens 4',
                       'Raw views 11 | eligible tool opens 11', '10s 8 at', '1s 5 at', '30m 17 at',
                       'AS64496 8', '2 known ASNs', 'first actions 4', 'return markers 7',
                       'kept 8', 'outside 1', 'Hypothetical D1', 'without a recorded press'):
            self.assertIn(phrase,result)
        self.assertNotIn('AS64497',result)
        self.assertEqual(robots.action_estimates(self.db,self.start,self.start+60),{'a':(4,2)})

    def test_pulse_archive_and_sparse_sources_are_explicit(self):
        result = self.render(True)
        self.assertIn('Raw views 21 | eligible tool opens 12',result)
        self.assertIn('Googlebot 9',result)
        self.assertIn('730 days',result)
        history = SimpleNamespace(history='2027-01-01', minutes=None, through=None)
        self.assertEqual(robots.window(history,self.start+730*1440),(self.start,self.start+1440))
        with self.assertRaises(ValueError):
            robots.window(history,self.start+731*1440)
        self.assertIn('No retained pageview rows',result)
        self.assertNotIn('first actions',result)
        self.assertNotIn('return markers',result)

    def test_reads_live_wal_without_writes(self):
        output = StringIO()
        with patch.object(robots,'DATA',self.data),patch.object(robots.os,'geteuid',return_value=0), \
                patch.object(robots.time,'time',return_value=(self.start+60)*60), \
                patch.object(robots.sys,'argv',['robots.py']),redirect_stdout(output):
            robots.main()
        self.assertIn('Raw views 17',output.getvalue())
        self.assertNotIn('secret',output.getvalue())


if __name__ == '__main__':
    unittest.main()
