#!/usr/bin/env python3
"""Private RobotWatch comparison of VPS and visitor Worker HTTP traffic.

Read-only, local SQLite. The last 60 completed UTC minutes by default.
Use --through YYYY-MM-DDTHH:MMZ to end a window at a past UTC minute.
"""
import argparse
from collections import Counter, defaultdict
from contextlib import closing
from datetime import datetime, timezone
import os
from pathlib import Path
import pwd
import sqlite3
import stat
import sys
import time

DATA = Path('/var/lib/coolcode-reporting')
DAY = 1440
BUDGET = 10_000


def stamp(minute):
    return datetime.fromtimestamp(minute * 60, timezone.utc).strftime('%Y-%m-%d %H:%M')


def window(minutes, through, now):
    end = now
    if through is not None:
        value = datetime.strptime(through, '%Y-%m-%dT%H:%MZ').replace(tzinfo=timezone.utc)
        if value.strftime('%Y-%m-%dT%H:%MZ') != through:
            raise ValueError('Expected UTC date and time')
        end = int(value.timestamp() // 60)
    if not 1 <= minutes <= DAY or end > now or end < minutes:
        raise ValueError('Invalid window')
    return end - minutes, end


def number(n):
    if type(n) is not int or n < 0:
        raise ValueError('Invalid counter')
    return n


def exists(db, table):
    return bool(db.execute("SELECT 1 FROM sqlite_schema WHERE type='table' AND name=?", (table,)).fetchone())


def peak(series):
    minute = min(series, key=lambda key: (-series[key], key))
    return f'{series[minute]:,} in the minute starting {stamp(minute)}'


def count(group, method, status, calls, sg, sin=0):
    if number(sg) > number(calls) or number(sin) > calls or number(status) > 599:
        raise ValueError('Invalid sample')
    group['calls'] += calls
    group['sg'] += sg
    group['sin'] += sin
    group[method if method in ('POST', 'GET', 'OPTIONS') else 'OTHER'] += calls
    if status >= 400:
        group['4xx' if status < 500 else '5xx'] += calls
    if status == 0:
        group['noReply'] += calls


def show_table(groups, labels, worker=False):
    print(f"{'Route':<19} {'Calls':>8} {'POST':>8} {'GET':>8} {'OPTIONS':>8}"
          f" {'4xx':>6} {'5xx':>6} {'SG':>6}" + (f" {'SIN':>6}" if worker else ''))
    for label in labels:
        g = groups[label]
        print(f"{label:<19} {g['calls']:>8,} {g['POST']:>8,} {g['GET']:>8,} {g['OPTIONS']:>8,}"
              f" {g['4xx']:>6,} {g['5xx']:>6,} {g['sg']:>6,}" + (f" {g['sin']:>6,}" if worker else ''))
    other = sum(groups[k]['OTHER'] for k in labels)
    if other:
        print(f'Other methods included in calls  {other:,}')
    no_reply = sum(groups[k]['noReply'] for k in labels)
    if no_reply:
        print(f'Calls without an HTTP response  {no_reply:,}')


def intake(db, start, end):
    print('\nVPS intake · requests reaching the reporting service')
    if not all(exists(db, t) for t in ('_cc_intake_minutes', '_cc_intake_coverage')):
        print('No VPS request meter installed in this snapshot.')
        return
    complete = partial = 0
    best = None
    for minute, mask, high, second in db.execute(
            'SELECT minute,mask,peak,peakSecond FROM _cc_intake_coverage WHERE minute>=? AND minute<?',
            (start, end)):
        if number(mask) > 63:
            raise ValueError('Invalid coverage')
        if mask == 63:
            complete += 1
        elif mask:
            partial += 1
        if number(high):
            if number(second) // 60 != minute:
                raise ValueError('Invalid peak time')
            if not best or high > best[0] or (high == best[0] and second < best[1]):
                best = high, second
    print(f'Minutes observed in full {complete:,} of {end-start:,} · partial {partial:,} · '
          f'unknown {end-start-complete-partial:,}')
    groups = defaultdict(Counter)
    public = ('/event', '/poll', '/total', 'Other public')
    minutes = Counter()
    for minute, route, method, code, calls, sg in db.execute(
            'SELECT minute,route,method,status,calls,sgSource FROM _cc_intake_minutes '
            'WHERE minute>=? AND minute<?', (start, end)):
        if route == '/coolcode-intake/v1':
            group = 'Bridge'
        elif route == '@poll-refresh':
            group = 'Refresh'
        else:
            group = route if route in public[:3] else 'Other public'
            minutes[number(minute)] += number(calls)
        count(groups[group], method, code, calls, sg)
    if not groups and not complete and not partial:
        print('No recorded VPS samples here. Traffic is unknown.')
        return
    print(f'Public calls {sum(minutes.values()):,} · observed counts only, gaps may hide requests.')
    if minutes:
        print('Public peak  ' + peak(minutes))
    if best:
        n, second = best
        print(f'Busiest recorded second  {n:,} at {stamp(second//60)}:{second%60:02d} UTC')
    show_table(groups, public)
    bridge, refresh = groups['Bridge'], groups['Refresh']
    print(f"Separate bridge  POST {bridge['POST']:,} · health GET {bridge['GET']:,} · "
          f"4xx/5xx {bridge['4xx']+bridge['5xx']:,} · no reply {bridge['noReply']:,}")
    print(f"VPS poll refresh attempts to Worker {refresh['calls']:,} · "
          f"4xx/5xx {refresh['4xx']+refresh['5xx']:,} · no reply {refresh['noReply']:,}")
    print('Bridge calls include internal work. Poll refreshes can also appear in Worker samples.')
    print('VPS calls are timed at completion or disconnect. Requests stopping before Node are unseen.')


def legacy_detail(db, start, end):
    if not exists(db, 'worker_legacy_minutes'):
        print('The older address has no report-type breakdown here.')
        return
    details = Counter()
    for kind, calls in db.execute(
            'SELECT kind,sum(calls) FROM worker_legacy_minutes WHERE minute>=? AND minute<? GROUP BY kind',
            (start, end)):
        if kind != 'preflight':
            details[kind if kind in ('pageview','suggestion') else 'other'] += number(calls)
    if details:
        print(f"Older /event POST details · HTTP 204 sample  pageviews {details['pageview']:,} · "
              f"suggestions {details['suggestion']:,} · other {details['other']:,}")
        print('Type sampling started separately. A suggestion can be shown without a click.')
    else:
        print('No older POST details sampled.')


def by_host(db, start, end, total):
    print('\nWorker addresses · included in the route samples above')
    if not exists(db, 'worker_host_minutes'):
        print('Earlier records have no hostname information.')
        return
    rows = db.execute('''SELECT host,sum(calls),sum(sgSource),min(minute),max(minute),
        sum(CASE WHEN route='/event' AND method='POST' THEN calls ELSE 0 END),
        sum(CASE WHEN route='/event' AND method='OPTIONS' THEN calls ELSE 0 END),
        sum(CASE WHEN route='/event-backup' AND method='POST' THEN calls ELSE 0 END),
        sum(CASE WHEN route='/event-backup' AND method='OPTIONS' THEN calls ELSE 0 END),
        max(CASE WHEN route='/event' THEN minute END)
        FROM worker_host_minutes WHERE minute>=? AND minute<? AND host IN ('original','api','other')
        GROUP BY host''', (start, end))
    hosts = {host: values for host, *values in rows}
    measured = sum(number(v[0]) for v in hosts.values())
    print(f'Hostname recorded for {measured:,} of {total:,} samples. Missing samples remain unknown.')
    for host, label in [('api', 'api.coolcode.ca'), ('original', 'coolcode-visitor-api.jeffdyer.workers.dev'),
                        ('other', 'Other hostnames')]:
        if host not in hosts:
            if host != 'other':
                print(label + ' · no samples in this window')
            continue
        calls, sg, first, last, posts, checks, backups, pre, latest = hosts[host]
        print(f'{label} · calls {number(calls):,} · SG {number(sg):,} · first {stamp(number(first))} · last {stamp(number(last))} UTC')
        when = stamp(number(latest)) + ' UTC' if latest is not None else 'no sample'
        print(f'  /event POST {number(posts):,} OPTIONS {number(checks):,} · last /event {when}')
        print(f'  /event-backup POST {number(backups):,} OPTIONS {number(pre):,}')


def worker(db, start, end):
    print('\nVisitor Worker · sampled calls already reaching Cloudflare')
    if not exists(db, 'worker_route_minutes'):
        print('No Worker route meter installed in this snapshot.')
        return
    groups = defaultdict(Counter)
    labels = ('/event', '/event-backup', '/poll', 'Other Worker')
    minutes = Counter()
    for minute, route, method, code, calls, sg, sin in db.execute(
            'SELECT minute,route,method,status,calls,sgSource,singapore FROM worker_route_minutes '
            'WHERE minute>=? AND minute<?', (start, end)):
        count(groups[route if route in labels[:3] else 'Other Worker'], method, code, calls, sg, sin)
        minutes[number(minute)] += calls
    if not minutes:
        print('No Worker samples here. Traffic is unknown.')
        return
    total = sum(minutes.values())
    print(f'{total:,} samples across {len(minutes):,} of {end-start:,} minutes · coverage unknown')
    print('Sample peak  ' + peak(minutes))
    show_table(groups, labels, worker=True)
    older = groups['/event']['calls']
    if older:
        print(f'Older /event address including permission checks  {older:,} of {total:,} samples '
              f'({older/total:.1%})')
        legacy_detail(db, start, end)
    print('OPTIONS can check permission without sending a report. Emergency reports use POST /event-backup.')
    by_host(db, start, end, total)
    pace = total * DAY / (end - start)
    print(f'If these samples repeated for 24 h  {pace:,.0f} calls · account target {BUDGET:,}/day')
    print('This excludes other Workers and missed samples. A VPS firewall is downstream of these calls.')


def report(db, start, end):
    print(f'Private RobotWatch · {stamp(start)} to {stamp(end)} UTC · end exclusive')
    print('SG counts requests from addresses mapped to Singapore. SIN counts calls handled in Singapore. These columns overlap.')
    intake(db, start, end)
    worker(db, start, end)
    print('\nDo not add the two sections. Counts can overlap and exclude opt-outs. They do not identify visitors.')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--minutes', type=int, default=60, help='1 to 1440 completed minutes')
    parser.add_argument('--through', metavar='YYYY-MM-DDTHH:MMZ', help='Exclusive end in UTC')
    args = parser.parse_args()
    try:
        start, end = window(args.minutes, args.through, int(time.time() // 60))
    except (ValueError, OverflowError):
        parser.error('Use 1 to 1440 minutes ending at a past UTC minute.')
    owner = pwd.getpwnam('coolcode-reporting')
    if not owner.pw_uid:
        raise PermissionError()
    if os.geteuid() == 0:
        os.setgroups([])
        os.setgid(owner.pw_gid)
        os.setuid(owner.pw_uid)
    if os.geteuid() != owner.pw_uid:
        raise PermissionError()
    path = DATA/'reports.sqlite'
    for item, check in ((DATA,stat.S_ISDIR),(path,stat.S_ISREG)):
        info = item.lstat()
        if not check(info.st_mode) or info.st_uid != owner.pw_uid or info.st_mode & 0o077:
            raise PermissionError()
    # Keep the live WAL visible, and use the same snapshot for all counters.
    with closing(sqlite3.connect(path.as_uri()+'?mode=ro', uri=True, timeout=3)) as db:
        db.executescript('PRAGMA query_only=ON; PRAGMA trusted_schema=OFF; PRAGMA temp_store=MEMORY; BEGIN')
        report(db, start, end)


if __name__ == '__main__':
    try:
        main()
    except (OSError, sqlite3.Error, KeyError, TypeError, ValueError, OverflowError):
        sys.exit('RobotWatch unavailable. Check local reporting status and database ownership.')
