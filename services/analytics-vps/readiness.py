#!/usr/bin/env python3
"""Offline checks for a CoolCode pull replica. Never authorizes a cutover."""
import argparse
import fcntl
import json
import sqlite3
import sys
from contextlib import closing
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
import history
import mirror
import verify

STATE = Path('/var/lib/coolcode-analytics')
NOTICE = ('Keep D1 active. These checks use D1-derived data. Independent delivery, '
          'retry deduplication and the final handoff remain unverified.')


class MirrorBusy(BlockingIOError):
    """A writer owns the lock. No SQLite files were inspected."""


def _freshness(name):
    """Allow a missed quarter-hour poll plus jitter beyond normal cadence."""
    if name in history.MINUTES:
        return (30 if name in history.CORE else 90) + history.SETTLE
    if name in history.REVIEW or name in (
            'counter_snapshot', 'public_page_totals', 'traffic_incidents', 'traffic_archive_state'):
        return 90
    if name in ('counts', 'action_days', 'use_days'):
        return 390
    return 1470


def _closed_day(db, day, minute):
    # The underlying minute detail expires in 48 hours. Recheck the saved
    # comparison against the durable originals to detect late corrections.
    saved = db.execute('SELECT status,checked,details FROM vps_parity WHERE day=?', (day,)).fetchone()
    if not saved:
        return 'waiting'
    stamp = int(datetime.fromisoformat(day).replace(tzinfo=timezone.utc).timestamp() // 60)
    if saved[0] != 'match' or not stamp + 1440 <= saved[1] <= minute:
        return 'mismatch'
    proof = json.loads(saved[2])
    if (proof.get('day') != day or proof.get('status') != 'match' or
            proof.get('snapshot') != 'match' or proof.get('differences') != []):
        return 'mismatch'
    row = db.execute('SELECT ' + ','.join(verify.COUNTER) +
                     ' FROM counter_days WHERE day=? AND sealed=1', (day,)).fetchone()
    if not row:
        return 'waiting'
    sums = ','.join('sum(' + field + ')' for field in verify.MEASURES)
    raw = db.execute('SELECT ' + sums + " FROM counts WHERE day=? AND type='pageview'", (day,)).fetchone()
    expected = dict(zip(verify.COUNTER, row))
    totals = dict(zip(verify.TOTALS, raw))
    if (not totals['raw'] or expected['eligible'] != totals['eligible']
            or proof.get('d1') != expected):
        return 'mismatch'
    totals.update(expected)
    totals['kept'] = expected['eligible'] - sum(row[1:])
    if min(totals.values()) < 0 or proof.get('local') != totals:
        return 'mismatch'
    return 'match'


def _audit(db, last, now, days):
    now = now.astimezone(timezone.utc)
    minute = int(now.timestamp() // 60)
    day = now.date()
    problems = []
    attempt = datetime.fromisoformat(last['at'])
    if attempt.utcoffset() is None:
        raise ValueError('Invalid time')
    attempt = attempt.astimezone(timezone.utc)
    state = last.get('state')
    if state not in ('ok', 'paused', 'error'):
        state = 'unknown'
    if state != 'ok':
        problems.append('Last sync was incomplete. Check status.py and the service journal.')
    if not timedelta(0) <= now - attempt <= timedelta(minutes=30):
        problems.append('Last sync timestamp is stale or in the future. Check the timer and UTC clock.')
    if db.execute('PRAGMA quick_check').fetchone()[0] != 'ok':
        problems.append('SQLite quick check failed. Preserve the copy for investigation.')
    sync = history.status(db)
    tables = {r[0] for r in db.execute("SELECT name FROM sqlite_master WHERE type='table'")}
    checkpoints = dict(db.execute('SELECT name,through FROM history_state'))
    missing = (set(history.TABLES) - tables) | set(sync['missing'])
    stale = sum(not 0 <= minute - checkpoints[name] <= _freshness(name)
                for name in history.TABLES if name in checkpoints)
    if sync['pending'] or missing:
        problems.append('History transfer is incomplete. Wait for all pages and tables.')
    if sync['gaps']:
        problems.append('Minute gaps recorded. Reconcile them against retained history.')
    if stale:
        problems.append('Some series are outside their refresh windows.')
    through = sync['through']
    if (through != last.get('sync', {}).get('through') or
            through != int(attempt.timestamp() // 60) - history.SETTLE):
        problems.append('Core minute checkpoints do not align with the latest sync.')
    prefix = mirror.baseline(db, sync)
    if (prefix.get('status') != 'match' or prefix.get('before') != day.isoformat()
            or prefix != last.get('baseline')):
        problems.append('Historical raw, screened or eligible totals are incomplete or differ.')
    for table, stamp, limit in [('public_page_totals', 'stamp', 90), ('counter_snapshot', 'checked', 150)]:
        row = db.execute(f'SELECT {stamp} FROM {table} WHERE id=1').fetchone()
        if not row or not 0 <= minute - row[0] <= limit:
            problems.append('Saved public totals are missing or stale.')
            break
    # _compare replays yesterday without verify.check's writes to vps_parity.
    replay = verify._compare(db, now)
    if (replay['status'] != 'match' or last.get('comparison', {}).get('status') != 'match'
            or last.get('comparison', {}).get('day') != replay['day']):
        problems.append('Yesterday needs a complete sealed comparison and fresh replay.')
    window = {(day - timedelta(days=i)).isoformat(): None for i in range(1, days+1)}
    mismatches = db.execute("SELECT count(*) FROM vps_parity WHERE status='mismatch'").fetchone()[0]
    if mismatches:
        problems.append('Saved daily mismatches need investigation.')
    for key in window:
        window[key] = _closed_day(db, key, minute)
    if any(value != 'match' for value in window.values()):
        problems.append('The requested run of consecutive closed UTC matches is incomplete.')
    return {
        'mirror': 'hold' if problems else 'matched', 'independentDelivery': 'unverified',
        'lastAttempt': attempt.isoformat(), 'lastState': state,
        'lastSuccessfulRun': attempt.isoformat() if state == 'ok' else None,
        'coreBefore': datetime.fromtimestamp(through*60, timezone.utc).isoformat() if through else None,
        'pending': len(sync['pending']), 'missing': len(missing), 'gaps': sync['gaps'], 'stale': stale,
        'history': prefix['status'], 'replay': replay['status'], 'savedMismatches': mismatches,
        'closed': window, 'problems': problems, 'notice': NOTICE,
    }


def audit(root, now, days=3):
    if now.utcoffset() is None or not 1 <= days <= 365:
        raise ValueError('Invalid audit window')
    path = root / 'analytics.sqlite3'
    # The mirror takes an exclusive lock until status.json is published.
    # immutable=1 prevents creation of WAL/SHM sidecars. It must NEVER be
    # used to ignore a pending journal, including after a crashed sync.
    with (root / 'lock').open('rb') as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_SH | fcntl.LOCK_NB)
        except BlockingIOError as exc:
            raise MirrorBusy from exc
        for suffix in ('-wal', '-journal'):
            sidecar = path.with_name(path.name + suffix)
            if sidecar.exists() and sidecar.stat().st_size:
                raise BlockingIOError('Waiting for a clean checkpoint')
        last = json.loads((root / 'status.json').read_text())
        with closing(sqlite3.connect(path.resolve().as_uri() + '?mode=ro&immutable=1', uri=True)) as db:
            db.execute('PRAGMA query_only=ON')
            db.execute('PRAGMA trusted_schema=OFF')
            db.execute('PRAGMA temp_store=MEMORY')
            return _audit(db, last, now, days)


def summary(r):
    lines = [f"Mirror result  {r['mirror']}"]
    if 'lastAttempt' in r:
        lines += [
            f"Last run  {r['lastAttempt']}  {r['lastState']}",
            f"Last successful run  {r['lastSuccessfulRun'] or 'unknown from latest report'}",
            f"Core minutes before  {r['coreBefore'] or 'waiting'}",
            f"Pending {r['pending']}   Missing {r['missing']}   Stale {r['stale']}   Gaps {r['gaps']}",
            f"Historical totals {r['history']}   Yesterday replay {r['replay']}   Saved mismatches {r['savedMismatches']}",
        ]
        lines += [f"{key} UTC  {state}" for key, state in r['closed'].items()]
    return '\n'.join(lines + r['problems'] + [r['notice']])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--days', type=int, default=3, help='Consecutive closed UTC dates to check (1-365)')
    parser.add_argument('--json', action='store_true')
    args = parser.parse_args()
    if not 1 <= args.days <= 365:
        parser.error('Choose a window from 1 through 365')
    try:
        report = audit(STATE, datetime.now(timezone.utc), args.days)
    except MirrorBusy:
        # Preserve the existing machine-readable state and exit code.
        report = {'mirror': 'unavailable', 'independentDelivery': 'unverified', 'notice': NOTICE,
                  'problems': ['Sync or transfer in progress. Let it finish, then check again.']}
        if not args.json:
            print('Mirror check deferred. ' + report['problems'][0])
            return 2
    except BlockingIOError:
        report = {'mirror': 'unavailable', 'independentDelivery': 'unverified', 'notice': NOTICE,
                  'problems': ['SQLite has a pending journal. Leave it intact. Check the service log and retry after a clean sync.']}
    except (OSError, sqlite3.Error, ValueError, TypeError, KeyError, AttributeError, OverflowError):
        report = {'mirror': 'unavailable', 'independentDelivery': 'unverified', 'notice': NOTICE,
                  'problems': ['Check the local database, permissions and first complete sync.']}
    print(json.dumps(report, indent=2) if args.json else summary(report))
    return {'matched': 0, 'hold': 1, 'unavailable': 2}[report['mirror']]


if __name__ == '__main__':
    sys.exit(main())
