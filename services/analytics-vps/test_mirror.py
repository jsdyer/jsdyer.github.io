import json
import sqlite3
import unittest
from datetime import datetime, timezone, timedelta
from unittest.mock import patch
import history
import mirror
import status

class MirrorTest(unittest.TestCase):
    def setUp(self):
        self.now = datetime.now(timezone.utc).replace(hour=12, minute=10, second=0, microsecond=0)
        self.source = sqlite3.connect(':memory:')
        self.source.row_factory = sqlite3.Row
        self.db = sqlite3.connect(':memory:')
        self.addCleanup(self.source.close)
        self.addCleanup(self.db.close)
        history.initialize(self.source)
        self.source.execute('CREATE TABLE d1_budget_days(day TEXT,mode TEXT,rowsRead INTEGER,rowsWritten INTEGER,checked INTEGER)')
        self.source.execute("INSERT INTO d1_budget_days VALUES(?,'normal',1,2,?)", (str(self.now.date()),int(self.now.timestamp()*1000)))
        self.calls=[]

    def request(self,sql,args):
        self.calls.append(sql)
        rows = [dict(r) for r in self.source.execute(sql,args)]
        return dict(success=True,results=rows,meta=dict(rows_read=max(len(rows),1),rows_written=0))

    def test_steady(self):
        y=(self.now.date()-timedelta(days=1)).isoformat()
        end=int(self.now.timestamp()//86400)*1440
        self.source.execute("INSERT INTO counts VALUES(?,'tool','','','pageview',1,1,1,1,1,0)",(y,))
        self.source.execute("INSERT INTO count_minutes VALUES(?,'tool','','','pageview',1,1,1,1,1,0)",(end-8,))
        self.source.execute("INSERT INTO detail_minutes VALUES(?,'tool',1,'Chrome','clear','navigate',1)",(end-8,))
        self.source.execute('INSERT INTO counter_days VALUES(?,?,1,1,0,0,0,0)',(y,end+15))
        self.source.execute('INSERT INTO counter_snapshot VALUES(1,?,?,?,1,0,0,0,0,1)',(end+15,y,y))
        self.source.execute('INSERT INTO public_page_totals VALUES(1,?,?,1,1)',(end+15,str(self.now.date())))
        self.source.execute('PRAGMA query_only=1')
        for i in range(2):
            data=mirror.collect(self.db,self.request,self.now)
            self.assertEqual(data['state'],'ok',data)
            self.assertEqual(data['comparison']['status'],'match',data)
            self.assertEqual(data['baseline']['status'],'match')
            self.assertEqual(data['mirrorReads'],len(self.calls))
            self.assertEqual(data['sync']['pending'],[])
            self.assertIn('Matched days in a row 1',status.summary(data))
        self.assertTrue(all(s.startswith('SELECT ') for s in self.calls))

        self.db.execute('UPDATE public_page_totals SET past=99')
        self.assertEqual(mirror.baseline(self.db, data['sync'])['status'], 'mismatch')

    def test_account_pressure(self):
        self.source.execute("UPDATE d1_budget_days SET mode='low'")
        data=mirror.collect(self.db,self.request,self.now)
        self.assertEqual(data['state'],'paused')
        self.assertEqual(data['mirrorReads'],1)
        self.assertIn('paused',status.summary(data))

    def test_meter_and_restart(self):
        q=mirror.Meter(self.db,self.request,self.now)
        for sql in ('UPDATE counts SET total=2','SELECT * FROM salts WHERE 1',
                    'SELECT * FROM counts WHERE 1; DELETE FROM counts'):
            with self.assertRaises(mirror.Failure):
                q(sql,[])
        with patch.object(mirror,'BUDGET',1000):
            data=mirror.collect(self.db,self.request,self.now)
            self.assertEqual(data['state'],'paused')
            self.assertEqual(mirror.collect(self.db,self.request,self.now)['calls'],1)
        self.assertEqual(mirror.collect(self.db,self.request,self.now)['state'],'ok')

    def test_error_charged(self):
        def offline(*a):
            raise mirror.Failure('Offline')
        data=mirror.collect(self.db,offline,self.now)
        self.assertEqual(data['state'],'error')
        self.assertEqual(data['mirrorReads'],mirror.PAGE_RESERVE)
        self.assertEqual(data['table'],'d1_budget_days')
