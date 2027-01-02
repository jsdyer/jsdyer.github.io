#!/usr/bin/env python3
"""Inspect the local reporting databases, including operations when installed. No secrets or network access."""
import argparse
from contextlib import closing
from datetime import date, datetime, timezone
import json
import os
from pathlib import Path
import pwd
import re
import shutil
import sqlite3
import stat
import sys
import time

DATA = Path('/var/lib/coolcode-reporting')
METERED = ('reports', 'inbox')
DATABASES = (*METERED, 'operations')
METRICS = ('statements', 'rowsReturned', 'rowsChanged', 'errors')


def number(value):
    if type(value) is not int or value < 0:
        raise ValueError('Invalid counter')
    return value


def utc(ms):
    if not number(ms):
        return None
    return datetime.fromtimestamp(ms / 1000, timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')


def read_json(path):
    with os.fdopen(os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK), 'rb') as f:
        info = os.fstat(f.fileno())
        if not stat.S_ISREG(info.st_mode) or info.st_size > 131072:
            raise ValueError('Invalid status file')
        return json.loads(f.read(131073))


def workload(root, day, now):
    try:
        snapshot = read_json(root / 'workload.json')
    except FileNotFoundError:
        return None
    if snapshot['version'] != 1:
        raise ValueError('Unsupported workload file')
    row = snapshot['days'].get(day)
    if row is None:
        return None
    usage = {name: {k: number(row[name][k]) for k in METRICS} for name in METERED}
    usage['combined'] = {k: sum(usage[name][k] for name in METERED) for k in METRICS}
    return dict(since=utc(row['since']), ageSeconds=max(0, (now-number(snapshot['updated']))//1000), **usage)


def inspect_db(root, name, day, minute, minutes, check):
    path = root / (name + '.sqlite')
    info = path.lstat()
    if not stat.S_ISREG(info.st_mode):
        raise ValueError('Invalid database file')
    try:
        wal = path.with_name(path.name + '-wal').lstat().st_size
    except FileNotFoundError:
        wal = 0
    result = dict(fileBytes=info.st_size, walBytes=wal)
    # A live WAL can contain committed events absent from the main file.
    # Never use immutable=1 or force a checkpoint on the running service.
    with closing(sqlite3.connect(path.as_uri() + '?mode=ro', uri=True, timeout=2)) as db:
        db.executescript('PRAGMA query_only=ON; PRAGMA trusted_schema=OFF; BEGIN;')
        size = db.execute('PRAGMA page_size').fetchone()[0]
        result['reusableBytes'] = size * db.execute('PRAGMA freelist_count').fetchone()[0]
        result['tables'] = number(db.execute(
            "SELECT count(*) FROM sqlite_schema WHERE type='table' AND name NOT GLOB 'sqlite_*'").fetchone()[0])
        if name == 'reports':
            result['raw'] = number(db.execute('SELECT total FROM _cc_base').fetchone()[0])
            result['dayRaw'] = number(db.execute(
                "SELECT coalesce(sum(total),0) FROM counts WHERE day=? AND type='pageview'", (day,)).fetchone()[0])
            result['recentRaw'] = number(db.execute(
                "SELECT coalesce(sum(total),0) FROM count_minutes WHERE minute>=? AND minute<? AND type='pageview'",
                (minute-minutes, minute)).fetchone()[0])
            if db.execute("SELECT 1 FROM sqlite_schema WHERE type='table' AND name='browser_error_days'").fetchone():
                reports, issues, signals = db.execute(
                    'SELECT coalesce(sum(events),0),count(*),coalesce(sum(automated),0) '
                    'FROM browser_error_days WHERE day=?', (day,)).fetchone()
                result.update(browserErrors=number(reports), browserIssues=number(issues), errorSignals=number(signals))
            else:
                result.update(browserErrors=0, browserIssues=0, errorSignals=0)
            if db.execute("SELECT 1 FROM sqlite_schema WHERE type='table' AND name='worker_route_minutes'").fetchone():
                groups = db.execute('''SELECT route,method,status,sum(calls),sum(singapore),sum(sgSource),
                    sum(siteOrigin),sum(repeats),sum(pageviews) FROM worker_route_minutes
                    WHERE minute>=? AND minute<? GROUP BY route,method,status ORDER BY sum(calls) DESC LIMIT 512''',
                    (minute-minutes, minute))
                result['workerRoutes'] = [
                    dict(route=route, method=method, status=number(code), calls=number(calls),
                         singapore=number(sin), sgSource=number(sg), siteOrigin=number(origin),
                         repeats=number(repeats), pageviews=number(views))
                    for route, method, code, calls, sin, sg, origin, repeats, views in groups
                    if re.fullmatch(r'/[a-z0-9/-]{1,96}', route) and method in ('GET', 'POST', 'OPTIONS', 'OTHER')]
            if check:
                total = db.execute("SELECT coalesce(sum(total),0) FROM counts WHERE type='pageview'").fetchone()[0]
                result['rawMatches'] = total == result['raw']
        elif name == 'inbox':
            last, applied, duplicates = db.execute('SELECT lastDelivery,applied,duplicates FROM state').fetchone()
            result.update(lastDelivery=utc(last), applied=number(applied), duplicates=number(duplicates),
                          pending=db.execute('SELECT count(*) FROM inbox WHERE payload IS NOT NULL').fetchone()[0])
        if check:
            result['quickCheck'] = db.execute('PRAGMA quick_check(1)').fetchone() == ('ok',)
    return result


def collect(root, now, day=None, minutes=15, check=False):
    day = day or utc(now)[:10]
    status = read_json(root / 'status.json')
    phase = status['phase']
    if phase not in ('capture', 'replaying', 'live'):
        raise ValueError('Unknown reporting phase')
    usage = shutil.disk_usage(root)
    age = (now-number(status['updated']))//1000
    result = dict(utc=utc(now), day=day, minutes=minutes, phase=phase, heartbeatSeconds=age,
                  lastReview=utc(status.get('lastReview', 0)), reviewError=bool(status.get('reviewError')),
                  receiverError=status['error'] is not None, freeBytes=usage.free, totalBytes=usage.total,
                  workload=workload(root, day, now), workloadDatabases=list(METERED))
    ok = phase == 'live' and -5 <= age <= 30 and not result['receiverError'] and not result['reviewError']
    for name in DATABASES:
        if name == 'reports' and phase == 'capture':
            continue
        if name == 'operations' and not os.path.lexists(root / 'operations.sqlite'):
            # Older deployments lack both files. A receipt alone means the
            # expected live database disappeared. Never create a replacement.
            if os.path.lexists(root / 'operations.sqlite.checked.json'):
                result[name] = dict(unavailable=True)
                ok = False
            continue
        data = inspect_db(root, name, day, now//60000, minutes, check)
        result[name] = data
        if check and (not data['quickCheck'] or not data.get('rawMatches', True)):
            ok = False
    result['healthy'] = ok
    return result


def show(data):
    print(data['utc'], data['phase'], 'OK' if data['healthy'] else 'CHECK',
          f"heartbeat {data['heartbeatSeconds']}s ago", 'receiver error', data['receiverError'])
    print('Last review', data['lastReview'] or 'unavailable', 'review error', data['reviewError'])
    queue = data['inbox']
    print('Deliveries   applied', queue['applied'], 'pending', queue['pending'], 'duplicates', queue['duplicates'],
          'last accepted', queue['lastDelivery'] or 'none')
    if 'reports' in data:
        r = data['reports']
        print('Raw pageviews   all time', r['raw'], data['day'], 'UTC', r['dayRaw'],
              f"last {data['minutes']} complete minutes", r['recentRaw'])
        print('Browser errors', data['day'], 'UTC   reports', r['browserErrors'], 'issues', r['browserIssues'],
              'flagged as automated', r['errorSignals'])
        if r.get('workerRoutes'):
            print('Visitor Worker samples over the last', data['minutes'], 'complete minutes. Top 15 groups.')
            print('SIN = data centre, SG = network country. Samples exclude opt-outs and can have gaps.')
            print('Method   HTTP   Calls   SIN    SG  Origin  Repeats  View payloads   Route')
            for g in r['workerRoutes'][:15]:
                print(f"{g['method']:8} {g['status']:3} {g['calls']:7} {g['singapore']:5} {g['sgSource']:5}"
                      f" {g['siteOrigin']:7} {g['repeats']:8} {g['pageviews']:14}   {g['route']}")
        else:
            print('No Visitor Worker sample available for this interval.')
        if 'rawMatches' in r:
            print('Raw counter matches pageview sum', r['rawMatches'])
    print(f"Filesystem   {data['freeBytes']/2**30:.2f} GiB available of {data['totalBytes']/2**30:.2f} GiB")
    for name in DATABASES:
        if name in data:
            db = data[name]
            if db.get('unavailable'):
                print(name, 'missing database file for verified import')
                continue
            print(f"{name:10} file {db['fileBytes']/2**20:.2f} MiB   WAL {db['walBytes']/2**20:.2f} MiB   "
                  f"reusable {db['reusableBytes']/2**20:.2f} MiB   tables {db['tables']}",
                  ' quick_check ' + ('OK' if db['quickCheck'] else 'FAILED') if 'quickCheck' in db else '')
    usage = data['workload']
    if not usage:
        print('Receiver workload unavailable for', data['day'], 'UTC')
        return
    print('Receiver workload', data['day'], 'UTC   since', usage['since'], f"snapshot age {usage['ageSeconds']}s")
    print('Combined SQL activity covers reports and inbox only.')
    print('             Statements    Rows returned    Rows changed     Errors')
    for name in (*METERED, 'combined'):
        row = usage[name]
        print(f"{name:10}{row['statements']:13,}{row['rowsReturned']:17,}{row['rowsChanged']:16,}{row['errors']:11,}")
    print('Returned rows exclude unseen scans. Changes can include rolled-back work. D1 billing counts differ.')


def run():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--day', type=date.fromisoformat, help='UTC day for pageviews and workload (default today)')
    parser.add_argument('--minutes', type=int, default=15, help='Most recent complete minutes, 1 to 1440')
    parser.add_argument('--check', action='store_true', help='Run quick_check on each database present and verify the raw pageview total')
    parser.add_argument('--json', action='store_true', help='Output machine-readable aggregates')
    args = parser.parse_args()
    if not 1 <= args.minutes <= 1440:
        parser.error('Use --minutes 1 through 1440')
    # Do not open SQLite files owned by the container as root. The dedicated
    # account can participate in WAL coordination even during a restart.
    account = pwd.getpwnam('coolcode-reporting')
    if os.geteuid() == 0 and account.pw_uid:
        os.setgroups([])
        os.setgid(account.pw_gid)
        os.setuid(account.pw_uid)
    info = DATA.lstat()
    if (not stat.S_ISDIR(info.st_mode) or info.st_mode & 0o077 or
            not os.geteuid() or os.geteuid() != info.st_uid or info.st_uid != account.pw_uid):
        raise PermissionError('Expected private service directory')
    data = collect(DATA, time.time_ns()//1000000, args.day.isoformat() if args.day else None, args.minutes, args.check)
    if args.json:
        print(json.dumps(data))
    else:
        show(data)
    return 0 if data['healthy'] else 1


if __name__ == '__main__':
    try:
        sys.exit(run())
    except Exception as error:
        sys.exit(f'Local reporting check failed ({type(error).__name__}). Inspect cutover.py status and Docker locally.')
