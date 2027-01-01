import csv
from contextlib import redirect_stdout
from datetime import date
import importlib.util
import io
import json
from pathlib import Path
import sqlite3
import subprocess
import unittest
from unittest.mock import patch

spec = importlib.util.spec_from_file_location('reporting_history', Path(__file__).with_name('history.py'))
history = importlib.util.module_from_spec(spec)
spec.loader.exec_module(history)


def rendered(fn, data, export=True):
    out = io.StringIO()
    with redirect_stdout(out):
        fn(data, export)
    return list(csv.DictReader(io.StringIO(out.getvalue()))) if export else out.getvalue()


class HistoryTest(unittest.TestCase):
    def setUp(self):
        self.db = sqlite3.connect(':memory:')
        self.addCleanup(self.db.close)
        self.db.executescript("""
            CREATE TABLE _cc_stat_minutes(minute INTEGER,tool TEXT,type TEXT,views INTEGER);
            CREATE TABLE _cc_stat_seconds(second INTEGER PRIMARY KEY,views INTEGER);
            CREATE TABLE robot_minute_health(minute INTEGER PRIMARY KEY,mask INTEGER);
            CREATE TABLE edge_days(day TEXT PRIMARY KEY,until_ms INTEGER,limited INTEGER,summary TEXT);
        """)
        self.day = date(2027, 1, 1)
        self.start = (self.day-date(1970, 1, 1)).days*1440
        self.db.executemany('INSERT INTO _cc_stat_minutes VALUES(?,?,?,?)', [
            (self.start-1, 'one', 'pageview', 7),
            (self.start, 'one', 'pageview', 10), (self.start, 'one', 'first-action', 1),
            (self.start, 'two', 'pageview', 12), (self.start+1, 'one', 'pageview', 3),
            (self.start+5, 'one', 'pageview', 400), (self.start+7, 'one', 'pageview', 1200)])
        self.db.executemany('INSERT INTO robot_minute_health VALUES(?,?)',
                            [(self.start+i, 63 if i!=5 else 31) for i in range(-5, 6)])
        self.db.execute('INSERT INTO _cc_stat_seconds VALUES(?,?)', (self.start*60+1, 8))

    def read(self, tool=None):
        return history.traffic(self.db, self.day, tool, self.start+7)

    def test_sparse_coverage_and_previous_date(self):
        self.db.execute('PRAGMA query_only=ON')
        result = self.read()
        self.assertEqual(result['peak'], (self.start, 25, 7))
        self.assertEqual(result['second'], (self.start*60+1, 8))
        self.assertEqual(self.read('one')['peak'], (self.start, 13, 7))
        self.assertIsNone(self.read('one')['second'])
        self.assertIn('Recorded views 425', rendered(history.show_traffic, result, False))
        rows = rendered(history.show_traffic, self.read('one'))
        self.assertEqual(len(rows), 7)
        self.assertEqual(rows[0]['schema'], 'cc_traffic_v1')
        self.assertEqual(rows[0]['first-action'], '1')
        self.assertEqual(rows[0]['pageview'], '10')
        self.assertEqual(rows[1]['first-action'], '')
        self.assertEqual(rows[2]['pageview'], '0')
        self.assertEqual(rows[5]['health_mask'], '31')
        self.assertEqual(rows[5]['pageview'], '400')
        self.assertEqual(rows[6]['pageview'], '')
        self.assertEqual(rows[6]['health_mask'], '')

    def test_no_fabricated_peak_or_previous_window(self):
        self.db.execute('DELETE FROM robot_minute_health WHERE minute<?', (self.start,))
        self.assertEqual(self.read()['peak'], (self.start, 25, None))
        self.assertIsNone(self.read('absent')['peak'])
        self.assertTrue(all(n is None for _,_,n in self.read('absent')['rows']))
        self.db.execute('DELETE FROM robot_minute_health')
        self.assertIsNone(self.read()['peak'])
        self.assertEqual(self.read()['rows'][0], (self.start, None, 22))

    def test_http_summary_requires_matching_cutoff_and_valid_cuts(self):
        end = (self.start+7)*60000
        summary = dict(until=end, requests=900, cuts=[[3, 500], [7, 900]], sampled=True)
        self.db.execute('INSERT INTO edge_days VALUES(?,?,?,?)', (str(self.day), end, 0, json.dumps(summary)))
        self.assertEqual(self.read()['edge'], (900, True, False))
        self.assertIsNone(self.read('one')['edge'])
        self.assertIsNone(history.traffic(self.db,self.day,None,self.start+8)['edge'])
        summary['cuts'][0][1] = 1000
        self.db.execute('UPDATE edge_days SET summary=?', (json.dumps(summary),))
        self.assertIsNone(self.read()['edge'])
        self.db.execute('DROP TABLE edge_days')
        self.assertIsNone(self.read()['edge'])

    @patch.object(subprocess, 'run')
    def test_qps_export_and_gap(self, run):
        row = dict(start=0, seconds=1, legacy=False)
        for key in history.SCOPES:
            row[key] = dict.fromkeys(history.METRICS, 0)
            row[key].update(peak=0, peakAt=0)
        result = dict(version=1,range='1h',start=0,step=60000,end=120000,rows=[row],
                      updated=60000,exactSince=0,totals=row)
        run.return_value.stdout = json.dumps(result)
        data = history.qps('1h')
        self.assertEqual(run.call_args.args[0][-2:], ['-', '1h'])
        self.assertIn('readOnly:true', run.call_args.kwargs['input'])
        self.assertIn('peak QPS 0', rendered(history.show_qps, data, False))
        rows = rendered(history.show_qps, data)
        self.assertEqual(len(rows), 6)
        self.assertEqual(rows[0]['schema'], 'cc_sql_v1')
        self.assertEqual(rows[2]['peak_qps'], '0')
        self.assertEqual(rows[3]['peak_qps'], '')
        self.assertEqual(rows[3]['seconds_observed'], '')

    @patch.object(subprocess, 'run')
    def test_validate_before_exec(self, run):
        for period in ('2027-01-01T10:46', '2027-01-01T00', '1h', 'all'):
            self.assertEqual(history.interval(period), period)
        for period in ('2027-01-01T10:60', '2027-02-30', '--help', '2027-01-01T24'):
            self.assertRaises(ValueError, history.qps, period)
        for tool in ('=1+1', '-one', 'one,two'):
            self.assertRaises(ValueError, history.tool_id, tool)
        run.assert_not_called()
