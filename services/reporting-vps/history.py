#!/usr/bin/env python3
"""Private, read-only VPS history. All windows use UTC and exclude the end."""
import argparse
from contextlib import closing
import csv
from datetime import date, datetime, timezone
import json
import os
from pathlib import Path
import pwd
import re
import sqlite3
import stat
import subprocess
import sys
import time

ROOT = Path('/var/lib/coolcode-reporting')
SCOPES = ('combined', 'reports', 'inbox')
METRICS = ('statements', 'exactStatements', 'rowsReturned', 'rowsChanged', 'errors')
TYPES = ('pageview', 'click', 'impression', 'screened', 'included', 'known', 'opened',
         'refreshed', 'action-enabled', 'first-action')
QPS_JS = """
import {DatabaseSync} from 'node:sqlite';
import {readWorkloadHistory} from '/app/sqlite.mjs';
const db = new DatabaseSync('/data/inbox.sqlite', {readOnly:true});
try {
  db.exec('PRAGMA query_only=ON; PRAGMA trusted_schema=OFF; PRAGMA busy_timeout=2500; BEGIN');
  console.log(JSON.stringify(readWorkloadHistory(db,process.argv[2])));
} finally { db.close(); }
"""


def stamp(seconds):
    return datetime.fromtimestamp(seconds, timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')


def number(n):
    if type(n) is not int or n < 0:
        raise ValueError('Invalid count')
    return n


def utc_day(raw):
    if not re.fullmatch(r'[0-9]{4}-[0-9]{2}-[0-9]{2}', raw):
        raise ValueError('Expected YYYY-MM-DD')
    return date.fromisoformat(raw)


def interval(raw):
    if raw not in ('1h', '24h', '7d', '30d', '365d', 'all'):
        utc_day(raw[:10])
        if not re.fullmatch(r'(?:T(?:[01][0-9]|2[0-3])(?::[0-5][0-9])?)?', raw[10:]):
            raise ValueError('Expected YYYY-MM-DD, YYYY-MM-DDTHH or YYYY-MM-DDTHH:MM')
    return raw


def tool_id(raw):
    if not re.fullmatch(r'[a-z0-9][a-z0-9-]{0,63}', raw):
        raise ValueError('Expected a catalogue ID')
    return raw


def qps(period):
    # Use the exact same implementation as the owner dashboard, in a
    # separate read-only process. No API token or reporting configuration.
    proc = subprocess.run(['/usr/bin/docker', '--host', 'unix:///var/run/docker.sock',
                           'exec', '-i', 'coolcode-reporting', 'node', '--input-type=module',
                           '-', interval(period)], input=QPS_JS, text=True, capture_output=True,
                          timeout=20, check=True)
    data = json.loads(proc.stdout)
    if data['version'] != 1 or data['range'] != period:
        raise ValueError('Unknown history format')
    return data


def show_qps(data, export):
    if export:
        writer = csv.writer(sys.stdout)
        writer.writerow(['schema', 'start_utc', 'end_utc', 'database', 'seconds_observed', 'legacy',
                         *METRICS, 'peak_qps', 'peak_utc'])
        rows = {row['start']: row for row in data['rows']}
        for start in range(data['start'], data['end'], data['step']):
            row = rows.get(start)
            for scope in SCOPES:
                values = [None]*9
                if row:
                    item = row[scope]
                    peak = item['peak']
                    values = [number(row['seconds']), int(row['legacy']),
                              *(number(item[k]) for k in METRICS),
                              number(peak) if peak is not None else None,
                              stamp(number(item['peakAt'])//1000) if peak is not None else None]
                writer.writerow(['cc_sql_v1', stamp(start//1000),
                                 stamp(min(start+data['step'], data['end'])//1000), scope, *values])
        return
    totals = data['totals']
    print('SQLite workload', stamp(data['start']//1000), 'to', stamp(data['end']//1000),
          '· saved', stamp(data['updated']//1000))
    print('Per-second recording began', stamp(data['exactSince']//1000),
          '· seconds observed', totals['seconds'])
    if not totals['seconds'] and not totals['legacy']:
        print('No saved measurements in this interval.')
        return
    if totals['legacy']:
        print('Includes older aggregate totals. Only timed statements contribute to QPS.')
    for scope in SCOPES:
        item = totals[scope]
        avg = f"{item['exactStatements']/totals['seconds']:.3f}" if totals['seconds'] else 'unknown'
        peak = f"{item['peak']:,} at {stamp(item['peakAt']//1000)}" if item['peak'] is not None else 'unknown'
        print(f"{scope:<9} statements {item['statements']:,}   average QPS {avg}   peak QPS {peak}")
        print(f"          returned {item['rowsReturned']:,}   changed {item['rowsChanged']:,}   errors {item['errors']:,}")


def edge(db, day, start, end):
    # Only compare identical boundaries. In particular the proxy was off
    # for the first part of its launch date.
    if day <= date(2026, 12, 25):
        return None
    try:
        until, limited, text = db.execute(
            'SELECT until_ms,limited,summary FROM edge_days WHERE day=?', (day.isoformat(),)).fetchone()
        item = json.loads(text)
        total = number(item['requests'])
        if (until != end*60000 or item['until'] != until or type(item['sampled']) is not bool
                or limited not in (0, 1)):
            return None
        last = count = 0
        for offset, n in item['cuts']:
            if number(offset) <= last or number(n) < count:
                return None
            last, count = offset, n
        if last == end-start and count == total:
            return total, item['sampled'], bool(limited)
    except (sqlite3.Error, TypeError, ValueError, KeyError, RecursionError):
        return None


def traffic(db, day, tool, now):
    start = (day-date(1970, 1, 1)).days*1440
    end = min(start+1440, now)
    if end < start:
        raise ValueError('Future date')
    # Read five extra minutes in case the winning window starts at midnight.
    bounds = (start-5, end)
    sql = """SELECT minute,type,sum(views) FROM _cc_stat_minutes
             WHERE minute>=? AND minute<?"""
    if tool:
        sql += ' AND tool=?'
    records = {(m,t): number(v) for m,t,v in db.execute(
        sql+' GROUP BY minute,type', bounds+((tool,) if tool else ())) if t in TYPES}
    masks = dict(db.execute('SELECT minute,mask FROM robot_minute_health WHERE minute>=? AND minute<?', bounds))
    if any(number(mask)>63 for mask in masks.values()):
        raise ValueError('Invalid health mask')
    # A typo in a tool ID must not generate a full day of apparent zeroes.
    active = any(m>=start and t=='pageview' for m,t in records)
    def count(m):
        if (m,'pageview') in records:
            return records[m,'pageview']
        if active and masks.get(m)==63:
            return 0
        return None
    def window(at):
        minutes = range(at, at+5)
        if active and all(masks.get(m)==63 for m in minutes):
            return sum(count(m) for m in minutes)
        return None
    peak = None
    for minute in range(start, end-4):
        value = window(minute)
        if value is not None and (peak is None or value > peak[1]):
            peak = (minute, value, window(minute-5))
    seconds = None
    if not tool:
        seconds = db.execute("""SELECT second,views FROM _cc_stat_seconds
            WHERE second>=? AND second<? ORDER BY views DESC,second LIMIT 1""", (start*60, end*60)).fetchone()
    return dict(start=start, end=end, tool=tool, peak=peak, second=seconds, records=records,
                edge=edge(db,day,start,end) if not tool and end>start else None,
                rows=[(m,masks.get(m),count(m)) for m in range(start,end)])


def show_traffic(info, export):
    rows = info['rows']
    if export:
        writer = csv.writer(sys.stdout)
        writer.writerow(['schema','minute_utc','scope','tool','health_mask',*TYPES])
        for m, mask, n in rows:
            writer.writerow(['cc_traffic_v1', stamp(m*60), 'tool' if info['tool'] else 'all',
                             info['tool'], mask, n, *(info['records'].get((m,t)) for t in TYPES[1:])])
        return
    observed = [v for _,_,v in rows if v is not None]
    print('Raw pageviews', info['tool'] or 'all pages', stamp(info['start']*60), 'to', stamp(info['end']*60))
    print('Recorded views', f'{sum(observed):,}' if observed else 'unknown',
          '· fully sampled minutes', sum(mask==63 for _,mask,_ in rows), 'of', len(rows),
          '· minutes without a count', len(rows)-len(observed))
    if info['peak']:
        at,n,prior = info['peak']
        print('Peak fully sampled 5 minutes', stamp(at*60), f'{n:,}',
              '· preceding 5 minutes', stamp((at-5)*60), f'{prior:,}' if prior is not None else 'unknown')
    else:
        print('No five consecutive fully sampled minutes with count coverage.')
    if not info['tool']:
        second = info['second']
        print('Highest recorded site-wide second', f'{stamp(second[0])}  {number(second[1]):,}' if second else 'unknown')
        if info['edge']:
            total, sampled, limited = info['edge']
            print('Separate HTTP requests over the same period', f'{total:,}', '· sampled', sampled, '· limited', limited)
        else:
            print('No matching HTTP request summary for this exact interval.')
    print('Raw counts can include automation. Missing measurements remain unknown.')


def local_traffic(day, tool):
    owner = pwd.getpwnam('coolcode-reporting')
    if not owner.pw_uid:
        raise PermissionError()
    os.setgroups([])
    os.setgid(owner.pw_gid)
    os.setuid(owner.pw_uid)
    path = ROOT/'reports.sqlite'
    for item, check in ((ROOT,stat.S_ISDIR),(path,stat.S_ISREG)):
        info = item.lstat()
        if not check(info.st_mode) or info.st_uid!=owner.pw_uid or info.st_mode&0o077:
            raise PermissionError()
    with closing(sqlite3.connect(path.as_uri()+'?mode=ro', uri=True, timeout=3)) as db:
        db.executescript('PRAGMA query_only=ON; PRAGMA trusted_schema=OFF; PRAGMA temp_store=MEMORY; BEGIN')
        return traffic(db,day,tool,int(time.time()//60))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest='action', required=True)
    sql = sub.add_parser('qps', help='SQLite workload')
    sql.add_argument('period', type=interval, nargs='?', default='1h',
                     help='1h, 24h, 7d, 30d, 365d, all or YYYY-MM-DD[THH[:MM]]')
    visits = sub.add_parser('traffic', help='Raw pageviews in completed minutes')
    visits.add_argument('day', nargs='?', type=utc_day, default=datetime.now(timezone.utc).date())
    visits.add_argument('--tool', type=tool_id)
    for command in (visits,sql):
        command.add_argument('--csv', action='store_true', help='Write private CSV to standard output')
    args = parser.parse_args()
    if os.geteuid():
        parser.error('Run locally as root on the VPS')
    if args.action=='qps':
        show_qps(qps(args.period),args.csv)
    else:
        show_traffic(local_traffic(args.day,args.tool),args.csv)


if __name__=='__main__':
    try:
        main()
    except (OSError, sqlite3.Error, subprocess.SubprocessError, KeyError, TypeError, ValueError, OverflowError):
        sys.exit('History unavailable. Check the selected date, receiver release and local database status.')
