#!/usr/bin/env python3
"""Pull aggregate traffic series into a private WAL database. No inbound service."""
import fcntl
import json
import os
from pathlib import Path
import re
import sqlite3
import sys
from datetime import datetime, timezone
from urllib.error import HTTPError, URLError
from urllib.request import Request, HTTPRedirectHandler, build_opener

sys.path.insert(0, str(Path(__file__).resolve().parent))
import history
import verify

BUDGET = 90000
RESERVE = 42000
PAGE_RESERVE = 1000
MAX_RESP = 16 * 1024 * 1024


class Pause(Exception):
    pass


class Failure(Exception):
    pass


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args):
        return None


def reader(config):
    account, database, token = (config[k].strip() for k in ('account', 'database', 'token'))
    if not (re.fullmatch('[a-f0-9]{32}', account) and
            re.fullmatch('[a-f0-9]{8}(-[a-f0-9]{4}){3}-[a-f0-9]{12}', database)
            and re.fullmatch('[a-zA-Z0-9._~-]{20,512}', token)):
        raise Failure('Check the account, database ID and D1 Read token')
    url = f'https://api.cloudflare.com/client/v4/accounts/{account}/d1/database/{database}/query'
    opener = build_opener(NoRedirect())

    def request(sql, args):
        payload = json.dumps(dict(sql=sql, params=args)).encode()
        req = Request(url, data=payload, headers={'Authorization': 'Bearer ' + token,
                      'Content-Type': 'application/json', 'User-Agent': 'CoolCodeSQLiteMirror/1.0'})
        try:
            with opener.open(req, timeout=40) as r:
                raw = r.read(MAX_RESP + 1)
        except HTTPError as exc:
            if exc.code == 400 and b'no such table' in exc.read(4096):
                raise LookupError('Missing D1 table') from None
            raise Failure(f'Cloudflare returned HTTP {exc.code}. Check D1 Read scope or retry later.') from None
        except (URLError, OSError):
            raise Failure('Cloudflare unavailable, keeping the local checkpoint') from None
        if len(raw) > MAX_RESP:
            raise Failure('Response too large')
        data = json.loads(raw)
        if not data.get('success') or len(data.get('result', [])) != 1:
            if 'no such table' in str(data.get('errors', '')):
                raise LookupError('Missing D1 table')
            raise Failure('Cloudflare query failed')
        return data['result'][0]
    return request


class Meter:
    """Account locally before each call, including a cushion for interrupted requests."""
    def __init__(self, db, request, now):
        self.db, self.request, self.now = db, request, now
        self.day = now.date().isoformat()
        self.backfill = False
        self.table = ''
        with db:
            db.execute('CREATE TABLE IF NOT EXISTS vps_usage(day TEXT PRIMARY KEY,reads INTEGER,calls INTEGER)')
            db.execute('INSERT OR IGNORE INTO vps_usage VALUES(?,0,0)', (self.day,))

    def set_backfill(self, enabled):
        self.backfill = enabled

    def used(self):
        return self.db.execute('SELECT reads,calls FROM vps_usage WHERE day=?', (self.day,)).fetchone()

    def __call__(self, sql, params):
        table = re.search(r' FROM ([a-z0-9_]+) ', sql)
        if not (sql.startswith('SELECT ') and table and table[1] in (*history.TABLES, 'd1_budget_days')
                and not re.search(r';|--|/\*|\b(JOIN|UNION|ATTACH|PRAGMA)\b', sql, re.I)
                and sql.count('SELECT ') == 1):
            raise Failure('Unexpected statement')
        self.table = table[1]
        limit = BUDGET
        if self.backfill:
            limit -= RESERVE * (1440 - self.now.hour * 60 - self.now.minute) // 1440
        if self.used()[0] + PAGE_RESERVE > limit:
            raise Pause('Waiting for more backfill allowance' if self.backfill else 'Daily mirror read allowance reached')
        if datetime.now(timezone.utc).date() != self.now.date():
            raise Pause('UTC day changed')
        with self.db:
            self.db.execute('UPDATE vps_usage SET reads=reads+?, calls=calls+1 WHERE day=?',
                            (PAGE_RESERVE, self.day))
        try:
            result = self.request(sql, params)
        except LookupError:
            with self.db:
                self.db.execute('UPDATE vps_usage SET reads=reads-? WHERE day=?', (PAGE_RESERVE-1, self.day))
            raise
        meta = result.get('meta', {})
        n = meta.get('rows_read')
        if (not result.get('success') or type(n) is not int or n < 0 or meta.get('rows_written') != 0
                or not isinstance(result.get('results'), list)):
            raise Failure('Missing query metadata or unexpected write')
        with self.db:
            self.db.execute('UPDATE vps_usage SET reads=reads+? WHERE day=?', (n - PAGE_RESERVE, self.day))
        return result['results']


def baseline(db, sync):
    """Compare only the sealed prefix, never two asynchronously moving totals."""
    needed = {'public_page_totals', 'counts', 'screened_days', 'open_days', 'counter_days'}
    if needed.intersection(sync['pending']):
        return dict(status='waiting')
    saved = db.execute('SELECT split,past,pastIncluded FROM public_page_totals WHERE id=1').fetchone()
    if not saved:
        return dict(status='waiting')
    split = saved[0]
    if db.execute("SELECT count(*) FROM counter_days WHERE day<? AND sealed=0", (split,)).fetchone()[0]:
        return dict(status='waiting')
    def sum_before(table, field='total', suffix=''):
        statement = f'SELECT coalesce(sum({field}),0) FROM {table} WHERE day<?' + suffix
        return db.execute(statement,(split,)).fetchone()[0]
    actual = [sum_before('counts', suffix=" AND type='pageview'"),
              sum_before('traffic_screened_days'),sum_before('traffic_open_days')]
    expected = [saved[1], saved[2], sum_before('counter_days','eligible')]
    return dict(before=split, status='match' if actual == expected else 'mismatch',
                local=actual, d1=expected)


def collect(db, request, now):
    history.prune(db, now)
    q = Meter(db, request, now)
    result = dict(at=now.isoformat(), state='ok', dailyMirrorBudget=BUDGET)
    try:
        budget = q('SELECT mode,rowsRead,rowsWritten,checked FROM d1_budget_days WHERE day=? LIMIT 1', [q.day])
        if not budget:
            raise Pause('Waiting for the new UTC account usage sample')
        sample = budget[0]
        if (not all(type(sample.get(k)) is int for k in ('checked','rowsRead','rowsWritten'))
                or abs(sample['checked'] - now.timestamp()*1000) > 30*60*1000):
            raise Pause('Waiting for a current account usage sample')
        if sample['mode'] != 'normal' or sample['rowsRead'] >= 4400000 or sample['rowsWritten'] >= 88000:
            raise Pause('Account in savings mode. Retry automatically after UTC reset')
        result['sync'] = history.sync(db, q, now)
    except Pause as e:
        result.update(state='paused', reason=str(e))
    except (Failure, LookupError, ValueError, OSError, sqlite3.Error) as e:
        result.update(state='error', table=q.table, reason=str(e) if isinstance(e, Failure) else type(e).__name__)
    result.setdefault('sync', history.status(db))
    result['baseline'] = baseline(db, result['sync'])
    result['mirrorReads'], result['calls'] = q.used()
    with db:
        result['comparison'] = verify.check(db, now)
    return result


def main():
    os.umask(0o077)
    state = Path(os.environ['STATE_DIRECTORY'])
    with (state/'lock').open('a') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        credential = Path(os.environ['CREDENTIALS_DIRECTORY'])/'cloudflare'
        db = sqlite3.connect(state/'analytics.sqlite3', timeout=10)
        try:
            db.execute('PRAGMA journal_mode=WAL')
            db.execute('PRAGMA synchronous=FULL')
            db.execute('PRAGMA secure_delete=ON')
            report = collect(db, reader(json.loads(credential.read_text())), datetime.now(timezone.utc))
            db.execute('PRAGMA wal_checkpoint(TRUNCATE)')
        finally:
            db.close()
        temp = state/'status.tmp'
        temp.write_text(json.dumps(report, indent=2)+'\n')
        temp.replace(state/'status.json')
        print(report['state'], report.get('reason', ''), report.get('table',''),
              report['comparison']['status'], 'estimated mirror reads today', report['mirrorReads'])
        return int(report['state']=='error')


if __name__ == '__main__':
    try:
        sys.exit(main())
    except Exception as exc:
        print('Mirror failed:',type(exc).__name__,file=sys.stderr)
        sys.exit(1)
