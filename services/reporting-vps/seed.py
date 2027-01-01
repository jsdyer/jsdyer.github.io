#!/usr/bin/env python3
"""Create a private, one-time SQLite seed for direct reporting.

Run only while event writers and traffic maintenance are fenced. Ordinary
SELECTs do not constitute a transactional snapshot. Verify again under that
same fence before promotion. Never open the original mirror file for writing.
"""
import argparse
from contextlib import closing
import hashlib
import json
import os
from pathlib import Path
import re
import sqlite3
import stat
import sys
import tempfile
import time

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE / 'analytics-vps' if (HERE / 'analytics-vps' / 'mirror.py').is_file()
                       else HERE.parent / 'analytics-vps'))
import mirror

CONFIG = Path('/etc/coolcode-analytics/cloudflare')
ROW_LIMIT = 240000
PAGE = 500

# Reviewed, space-normalized sqlite_master definitions are both the allowlist
# and local schema. No dynamically discovered SQL is ever executed. A changed
# definition requires review, even if the new column would otherwise fit.
SCHEMA = """
CREATE TABLE `counts` ( `day` text NOT NULL, `tool` text NOT NULL, `experiment` text NOT NULL, `variant` text NOT NULL, `type` text NOT NULL, `total` integer NOT NULL, screened INTEGER NOT NULL DEFAULT 0, included INTEGER NOT NULL DEFAULT 0, known INTEGER NOT NULL DEFAULT 0, opened INTEGER NOT NULL DEFAULT 0, refreshed INTEGER NOT NULL DEFAULT 0, PRIMARY KEY(`day`, `tool`, `experiment`, `variant`, `type`) );
CREATE TABLE action_days(day TEXT NOT NULL,tool TEXT NOT NULL, opens INTEGER NOT NULL,measured INTEGER NOT NULL,PRIMARY KEY(day,tool)) WITHOUT ROWID;
CREATE TABLE action_reach_minutes( minute INTEGER NOT NULL,tool TEXT NOT NULL,opens INTEGER NOT NULL DEFAULT 0, measured INTEGER NOT NULL DEFAULT 0,a TEXT NOT NULL DEFAULT '{}', b TEXT NOT NULL DEFAULT '{}',c TEXT NOT NULL DEFAULT '{}', PRIMARY KEY(minute,tool)) WITHOUT ROWID;
CREATE TABLE action_reach_start(id INTEGER PRIMARY KEY,first_minute INTEGER NOT NULL);
CREATE TABLE action_upgrade(id INTEGER PRIMARY KEY,first_minute INTEGER NOT NULL);
CREATE TABLE action_week_marks(day TEXT NOT NULL,tool TEXT NOT NULL, measured INTEGER NOT NULL,bits TEXT NOT NULL,PRIMARY KEY(day,tool)) WITHOUT ROWID;
CREATE TABLE agent_days ( day TEXT NOT NULL, label TEXT NOT NULL, raw INTEGER NOT NULL, clear INTEGER NOT NULL, opens INTEGER NOT NULL, reloads INTEGER NOT NULL DEFAULT 0, PRIMARY KEY(day,label)) WITHOUT ROWID;
CREATE TABLE agent_minutes ( minute INTEGER NOT NULL, tool TEXT NOT NULL, label TEXT NOT NULL, raw INTEGER NOT NULL, clear INTEGER NOT NULL, opens INTEGER NOT NULL, reloads INTEGER NOT NULL DEFAULT 0, PRIMARY KEY(minute,tool,label)) WITHOUT ROWID;
CREATE TABLE agent_start (id INTEGER PRIMARY KEY, first_minute INTEGER NOT NULL);
CREATE TABLE ai_referral_days( day TEXT NOT NULL, service TEXT NOT NULL, signal TEXT NOT NULL, opens INTEGER NOT NULL, automated INTEGER NOT NULL, PRIMARY KEY(day,service,signal)) WITHOUT ROWID;
CREATE TABLE asn_days ( day TEXT NOT NULL, asn INTEGER NOT NULL, raw INTEGER NOT NULL, clear INTEGER NOT NULL, opens INTEGER NOT NULL, reloads INTEGER NOT NULL DEFAULT 0, PRIMARY KEY(day,asn)) WITHOUT ROWID;
CREATE TABLE audience_clock (id INTEGER PRIMARY KEY, day TEXT NOT NULL);
CREATE TABLE audience_days ( day TEXT NOT NULL, segment TEXT NOT NULL, views INTEGER NOT NULL, occupied INTEGER NOT NULL, marks TEXT, PRIMARY KEY(day,segment)) WITHOUT ROWID;
CREATE TABLE audience_rollups ( day TEXT PRIMARY KEY, measured INTEGER NOT NULL, live INTEGER NOT NULL, clear_views INTEGER NOT NULL DEFAULT 0,clear_occupied INTEGER NOT NULL DEFAULT 0,clear_marks TEXT,access_views INTEGER NOT NULL DEFAULT 0,access_occupied INTEGER NOT NULL DEFAULT 0,access_marks TEXT,canada_views INTEGER NOT NULL DEFAULT 0,canada_occupied INTEGER NOT NULL DEFAULT 0,canada_marks TEXT,canadaAccess_views INTEGER NOT NULL DEFAULT 0,canadaAccess_occupied INTEGER NOT NULL DEFAULT 0,canadaAccess_marks TEXT) WITHOUT ROWID;
CREATE TABLE automation_days ( day TEXT PRIMARY KEY, measured INTEGER NOT NULL, checked INTEGER NOT NULL, verified INTEGER NOT NULL, declared INTEGER NOT NULL, automated INTEGER NOT NULL) WITHOUT ROWID;
CREATE TABLE automation_minutes ( minute INTEGER PRIMARY KEY, measured INTEGER NOT NULL, checked INTEGER NOT NULL, verified INTEGER NOT NULL, declared INTEGER NOT NULL, automated INTEGER NOT NULL, a TEXT NOT NULL, b TEXT NOT NULL, c TEXT NOT NULL);
CREATE TABLE bot_days ( day TEXT NOT NULL, family TEXT NOT NULL, views INTEGER NOT NULL, verified INTEGER NOT NULL, PRIMARY KEY(day,family)) WITHOUT ROWID;
CREATE TABLE count_coverage (id INTEGER PRIMARY KEY, first_minute INTEGER NOT NULL);
CREATE TABLE count_minutes ( minute INTEGER NOT NULL, tool TEXT NOT NULL, experiment TEXT NOT NULL, variant TEXT NOT NULL, type TEXT NOT NULL, total INTEGER NOT NULL, screened INTEGER NOT NULL DEFAULT 0, included INTEGER NOT NULL DEFAULT 0, known INTEGER NOT NULL DEFAULT 0, opened INTEGER NOT NULL DEFAULT 0, refreshed INTEGER NOT NULL DEFAULT 0, PRIMARY KEY(minute,tool,experiment,variant,type)) WITHOUT ROWID;
CREATE TABLE counter_days( day TEXT PRIMARY KEY,checked INTEGER NOT NULL,sealed INTEGER NOT NULL, eligible INTEGER NOT NULL, toolShort INTEGER NOT NULL, toolDistributed INTEGER NOT NULL, siteShort INTEGER NOT NULL,siteDistributed INTEGER NOT NULL) WITHOUT ROWID;
CREATE TABLE counter_snapshot( id INTEGER PRIMARY KEY CHECK(id=1), checked INTEGER NOT NULL, first TEXT NOT NULL,last TEXT NOT NULL, eligible INTEGER NOT NULL,toolShort INTEGER NOT NULL,toolDistributed INTEGER NOT NULL, siteShort INTEGER NOT NULL,siteDistributed INTEGER NOT NULL,kept INTEGER NOT NULL);
CREATE TABLE country_days ( day TEXT NOT NULL, bucket TEXT NOT NULL, label TEXT NOT NULL, total INTEGER NOT NULL, PRIMARY KEY(day,bucket)) WITHOUT ROWID;
CREATE TABLE crawler_days (day TEXT NOT NULL,family TEXT NOT NULL, status TEXT NOT NULL,views INTEGER NOT NULL,PRIMARY KEY(day,family,status)) WITHOUT ROWID;
CREATE TABLE crawler_history_import(id INTEGER PRIMARY KEY,completed INTEGER NOT NULL);
CREATE TABLE crawler_lists (source TEXT PRIMARY KEY,fetched INTEGER NOT NULL,edition TEXT NOT NULL,prefixes TEXT NOT NULL) WITHOUT ROWID;
CREATE TABLE crawler_minutes (minute INTEGER NOT NULL,tool TEXT NOT NULL, family TEXT NOT NULL,status TEXT NOT NULL,views INTEGER NOT NULL, PRIMARY KEY(minute,tool,family,status)) WITHOUT ROWID;
CREATE TABLE crawler_refresh (source TEXT PRIMARY KEY,attempt INTEGER NOT NULL,outcome TEXT NOT NULL) WITHOUT ROWID;
CREATE TABLE crawler_rollups ( day TEXT NOT NULL, tool TEXT NOT NULL, family TEXT NOT NULL, status TEXT NOT NULL, views INTEGER NOT NULL, PRIMARY KEY(day,tool,family,status)) WITHOUT ROWID;
CREATE TABLE crawler_start(id INTEGER PRIMARY KEY,first_minute INTEGER NOT NULL);
CREATE TABLE crawler_tool_days( day TEXT NOT NULL,tool TEXT NOT NULL,family TEXT NOT NULL,status TEXT NOT NULL, views INTEGER NOT NULL,PRIMARY KEY(day,tool,family,status)) WITHOUT ROWID;
CREATE TABLE crawler_tool_start(id INTEGER PRIMARY KEY,first_minute INTEGER NOT NULL);
CREATE TABLE d1_budget_days( day TEXT PRIMARY KEY, checked INTEGER, rowsRead INTEGER, rowsWritten INTEGER, mode TEXT NOT NULL DEFAULT 'normal', lowAt INTEGER, reserveAt INTEGER, burstAt INTEGER, lastProbe INTEGER) WITHOUT ROWID;
CREATE TABLE detail_minutes ( minute INTEGER NOT NULL, tool TEXT NOT NULL, asn INTEGER NOT NULL, browser TEXT NOT NULL, reason TEXT NOT NULL, nav TEXT NOT NULL, views INTEGER NOT NULL, PRIMARY KEY(minute,tool,asn,browser,reason,nav)) WITHOUT ROWID;
CREATE TABLE detail_start (id INTEGER PRIMARY KEY, first_minute INTEGER NOT NULL);
CREATE TABLE distributed_reviews( day TEXT PRIMARY KEY, checked INTEGER NOT NULL, sealed INTEGER NOT NULL, report TEXT NOT NULL, evidence TEXT, overlay INTEGER NOT NULL ) WITHOUT ROWID;
CREATE TABLE event_limits ( bucket INTEGER NOT NULL,kind TEXT NOT NULL,client TEXT NOT NULL,hits INTEGER NOT NULL, PRIMARY KEY(bucket,kind,client)) WITHOUT ROWID;
CREATE TABLE growth_history( day TEXT PRIMARY KEY, summary TEXT NOT NULL) WITHOUT ROWID;
CREATE TABLE growth_tool_history( day TEXT PRIMARY KEY, summary TEXT NOT NULL) WITHOUT ROWID;
CREATE TABLE network_days ( day TEXT NOT NULL, code TEXT NOT NULL, views INTEGER NOT NULL, PRIMARY KEY(day,code)) WITHOUT ROWID;
CREATE TABLE old_web_daily ( day TEXT NOT NULL, experience TEXT NOT NULL CHECK(experience IN ('explorer','canada','evening')), dimension TEXT NOT NULL CHECK(dimension IN ('open','year','city')), value TEXT NOT NULL, total INTEGER NOT NULL CHECK(total > 0), PRIMARY KEY(day,experience,dimension,value) ) WITHOUT ROWID;
CREATE TABLE open_days ( day TEXT NOT NULL, tool TEXT NOT NULL, experiment TEXT NOT NULL, measured INTEGER NOT NULL, total INTEGER NOT NULL, flagged INTEGER NOT NULL, reloads INTEGER NOT NULL, PRIMARY KEY(day,tool,experiment)) WITHOUT ROWID;
CREATE TABLE open_minutes ( minute INTEGER NOT NULL, tool TEXT NOT NULL, experiment TEXT NOT NULL, measured INTEGER NOT NULL, total INTEGER NOT NULL, flagged INTEGER NOT NULL, reloads INTEGER NOT NULL, PRIMARY KEY(minute,tool,experiment)) WITHOUT ROWID;
CREATE TABLE open_reach_minutes ( minute INTEGER NOT NULL, tool TEXT NOT NULL, measured INTEGER NOT NULL, a TEXT NOT NULL, b TEXT NOT NULL, c TEXT NOT NULL, PRIMARY KEY(minute,tool)) WITHOUT ROWID;
CREATE TABLE open_start (id INTEGER PRIMARY KEY, first_minute INTEGER NOT NULL);
CREATE TABLE owner_counter_days( day TEXT PRIMARY KEY,summary TEXT NOT NULL) WITHOUT ROWID;
CREATE TABLE owner_counter_minutes( minute INTEGER NOT NULL,tool TEXT NOT NULL,opens INTEGER NOT NULL,actions INTEGER NOT NULL, PRIMARY KEY(minute,tool)) WITHOUT ROWID;
CREATE TABLE owner_past_checks( code TEXT PRIMARY KEY,expires INTEGER NOT NULL) WITHOUT ROWID;
CREATE TABLE owner_past_totals( day TEXT NOT NULL,tool TEXT NOT NULL,opens INTEGER NOT NULL,actions INTEGER NOT NULL, covered INTEGER NOT NULL,separate INTEGER NOT NULL,PRIMARY KEY(day,tool)) WITHOUT ROWID;
CREATE TABLE owner_tracking_start(id INTEGER PRIMARY KEY,minute INTEGER NOT NULL);
CREATE TABLE owner_traffic_exclusions( id TEXT PRIMARY KEY, digest TEXT UNIQUE NOT NULL, family INTEGER NOT NULL, created INTEGER NOT NULL, expires INTEGER NOT NULL) WITHOUT ROWID;
CREATE TABLE public_page_totals( id INTEGER PRIMARY KEY CHECK(id=1), stamp INTEGER NOT NULL, split TEXT NOT NULL, past INTEGER NOT NULL, pastIncluded INTEGER NOT NULL, first TEXT NOT NULL,last TEXT NOT NULL,views INTEGER NOT NULL, fFirst TEXT,fLast TEXT,fViews INTEGER);
CREATE TABLE question_days( day TEXT NOT NULL,tool TEXT NOT NULL,target TEXT NOT NULL, shown INTEGER NOT NULL,followed INTEGER NOT NULL,PRIMARY KEY(day,tool,target)) WITHOUT ROWID;
CREATE TABLE ranking_history( period TEXT NOT NULL,day TEXT NOT NULL,summary TEXT NOT NULL, PRIMARY KEY(period,day)) WITHOUT ROWID;
CREATE TABLE reach_minutes ( minute INTEGER NOT NULL, tool TEXT NOT NULL, measured INTEGER NOT NULL, a TEXT NOT NULL, b TEXT NOT NULL, c TEXT NOT NULL, PRIMARY KEY(minute,tool)) WITHOUT ROWID;
CREATE TABLE recording_health( day TEXT NOT NULL,stage TEXT NOT NULL,failures INTEGER NOT NULL,last_at TEXT NOT NULL, PRIMARY KEY(day,stage)) WITHOUT ROWID;
CREATE TABLE region_days ( day TEXT NOT NULL, bucket TEXT NOT NULL, label TEXT NOT NULL, raw INTEGER NOT NULL, clear INTEGER NOT NULL, opens INTEGER NOT NULL, reloads INTEGER NOT NULL DEFAULT 0, PRIMARY KEY(day,bucket)) WITHOUT ROWID;
CREATE TABLE region_minutes ( minute INTEGER NOT NULL, bucket TEXT NOT NULL, label TEXT NOT NULL, raw INTEGER NOT NULL, clear INTEGER NOT NULL, opens INTEGER NOT NULL, reloads INTEGER NOT NULL DEFAULT 0, PRIMARY KEY(minute,bucket)) WITHOUT ROWID;
CREATE TABLE review_days( day TEXT PRIMARY KEY,counts TEXT NOT NULL) WITHOUT ROWID;
CREATE TABLE review_marks( minute INTEGER NOT NULL,tool TEXT NOT NULL, v TEXT NOT NULL DEFAULT '{}',a TEXT NOT NULL DEFAULT '{}', PRIMARY KEY(minute,tool)) WITHOUT ROWID;
CREATE TABLE screened_days ( day TEXT NOT NULL, tool TEXT NOT NULL, experiment TEXT NOT NULL, measured INTEGER NOT NULL, total INTEGER NOT NULL, PRIMARY KEY(day,tool,experiment)) WITHOUT ROWID;
CREATE TABLE screened_minutes ( minute INTEGER NOT NULL, tool TEXT NOT NULL, experiment TEXT NOT NULL, measured INTEGER NOT NULL, total INTEGER NOT NULL, PRIMARY KEY(minute,tool,experiment)) WITHOUT ROWID;
CREATE TABLE screened_reach_minutes ( minute INTEGER NOT NULL, tool TEXT NOT NULL, measured INTEGER NOT NULL, a TEXT NOT NULL, b TEXT NOT NULL, c TEXT NOT NULL, PRIMARY KEY(minute,tool)) WITHOUT ROWID;
CREATE TABLE screening_start (id INTEGER PRIMARY KEY, first_minute INTEGER NOT NULL);
CREATE TABLE search_referral_days ( day TEXT NOT NULL, source TEXT NOT NULL, total INTEGER NOT NULL, opens INTEGER NOT NULL, actions INTEGER NOT NULL, PRIMARY KEY(day,source)) WITHOUT ROWID;
CREATE TABLE source_days ( day TEXT NOT NULL, code TEXT NOT NULL, site TEXT NOT NULL, total INTEGER NOT NULL, PRIMARY KEY(day,code)) WITHOUT ROWID;
CREATE TABLE tool_activity_daily ( day TEXT NOT NULL, tool TEXT NOT NULL, dimension TEXT NOT NULL CHECK (dimension IN ('open','use','feature','choice')), feature TEXT NOT NULL DEFAULT '', value TEXT NOT NULL DEFAULT '', total INTEGER NOT NULL CHECK(total>0), PRIMARY KEY(day,tool,dimension,feature,value) ) WITHOUT ROWID;
CREATE TABLE traffic_archive_state( id INTEGER PRIMARY KEY, first INTEGER NOT NULL, through INTEGER NOT NULL, checked INTEGER NOT NULL, gaps INTEGER NOT NULL);
CREATE TABLE traffic_incidents( id TEXT PRIMARY KEY, first INTEGER NOT NULL, summary TEXT NOT NULL, minutes TEXT NOT NULL ) WITHOUT ROWID;
CREATE TABLE unusual_days ( day TEXT NOT NULL,kind TEXT NOT NULL,views INTEGER NOT NULL, PRIMARY KEY(day,kind)) WITHOUT ROWID;
CREATE TABLE unusual_minutes (minute INTEGER NOT NULL,kind TEXT NOT NULL, views INTEGER NOT NULL, PRIMARY KEY(minute,kind)) WITHOUT ROWID;
CREATE TABLE unusual_start (id INTEGER PRIMARY KEY, first_minute INTEGER NOT NULL);
CREATE TABLE use_days ( day TEXT NOT NULL, tool TEXT NOT NULL, views INTEGER NOT NULL, PRIMARY KEY(day,tool)) WITHOUT ROWID;
CREATE TABLE use_minutes ( minute INTEGER NOT NULL, tool TEXT NOT NULL, views INTEGER NOT NULL, PRIMARY KEY(minute,tool)) WITHOUT ROWID;
CREATE TABLE view_week_days(day TEXT NOT NULL,tool TEXT NOT NULL, started INTEGER NOT NULL,bits TEXT NOT NULL,PRIMARY KEY(day,tool)) WITHOUT ROWID;
CREATE TABLE visit_days( day TEXT PRIMARY KEY,first_seen INTEGER NOT NULL,return_seen INTEGER NOT NULL,google_starts INTEGER NOT NULL,google_seconds INTEGER NOT NULL,googleOther_starts INTEGER NOT NULL,googleOther_seconds INTEGER NOT NULL,duckduckgo_starts INTEGER NOT NULL,duckduckgo_seconds INTEGER NOT NULL,bing_starts INTEGER NOT NULL,bing_seconds INTEGER NOT NULL,other_starts INTEGER NOT NULL,other_seconds INTEGER NOT NULL) WITHOUT ROWID;
CREATE INDEX current_audience_marks ON audience_days(day) WHERE marks IS NOT NULL;
CREATE INDEX live_audience_rollups ON audience_rollups(day) WHERE live=1;
CREATE VIEW traffic_open_days AS SELECT day,tool,experiment,measured,total,flagged,reloads FROM open_days UNION ALL SELECT day,tool,experiment,known,opened,known-opened-refreshed,refreshed FROM counts WHERE type='pageview' AND known>0;
CREATE VIEW traffic_open_minutes AS SELECT minute,tool,experiment,measured,total,flagged,reloads FROM open_minutes UNION ALL SELECT minute,tool,experiment,known,opened,known-opened-refreshed,refreshed FROM count_minutes WHERE type='pageview' AND known>0;
CREATE VIEW traffic_screened_days AS SELECT day,tool,experiment,measured,total FROM screened_days UNION ALL SELECT day,tool,experiment,screened,included FROM counts WHERE type='pageview' AND screened>0;
CREATE VIEW traffic_screened_minutes AS SELECT minute,tool,experiment,measured,total FROM screened_minutes UNION ALL SELECT minute,tool,experiment,screened,included FROM count_minutes WHERE type='pageview' AND screened>0;
"""
# Bootstrap the limiter without importing any D1 secret or unrelated client.
EMPTY = """
CREATE TABLE `salts` ( `day` text PRIMARY KEY NOT NULL, `secret` text NOT NULL );
CREATE TABLE `limits` ( `bucket` integer NOT NULL, `kind` text NOT NULL, `client` text NOT NULL, `hits` integer NOT NULL, `expiry` integer NOT NULL, PRIMARY KEY(`bucket`, `kind`, `client`) );
CREATE INDEX `limits_expiry` ON `limits` (`expiry`);
"""

# The edge still owns these snapshots. They may advance during copying.
SNAPSHOTS = frozenset({
    'recording_health', 'unusual_days', 'unusual_minutes', 'unusual_start',
    'd1_budget_days', 'crawler_lists', 'crawler_refresh',
})
# Compare these during bootstrap. D1 may refresh cached summaries or update
# the owner's exclusion settings after promotion. Do not audit mutable settings
# against a historical copy, or recreate deleted rules from that old copy.
AUDIT_SNAPSHOTS = SNAPSHOTS | {'public_page_totals', 'counter_snapshot', 'owner_traffic_exclusions', 'event_limits'}
# Check arrivals independently of ordered page boundaries before and after
# each pass. The second pass also compares every key and value, not just sums.
DAY_CHECKS = {
    'counts': 'total screened included known opened refreshed',
    'action_days': 'opens measured',
    'use_days': 'views',
    'tool_activity_daily': 'total',
    'old_web_daily': 'total',
    'question_days': 'shown followed',
    'search_referral_days': 'total opens actions',
    'counter_days': 'eligible toolShort toolDistributed siteShort siteDistributed',
}
SMALL_PAGES = {'distributed_reviews', 'growth_history', 'growth_tool_history',
               'traffic_incidents', 'ranking_history', 'crawler_lists',
               'owner_counter_days', 'review_days'}


class Refused(Exception):
    """Only fixed diagnostics and allowlisted table names may be shown."""


def ensure(value, message):
    if not value:
        raise Refused(message)


def schema(db):
    return {name: ' '.join(sql.split()) for name, sql in db.execute(
        "SELECT name,sql FROM sqlite_master WHERE name NOT GLOB 'sqlite_*'")}


def reviewed():
    with closing(sqlite3.connect(':memory:')) as model:
        model.executescript(SCHEMA)
        source = schema(model)
        model.executescript(EMPTY)
        return source, schema(model)


SOURCE, LOCAL = reviewed()
TABLES = tuple(name for name, sql in SOURCE.items() if sql.startswith('CREATE TABLE '))


class Reader:
    """Only use static SELECT templates and names taken from the reviewed schema."""
    def __init__(self, request):
        self.request = request
        self.reads = 0

    def __call__(self, sql, args=()):
        ensure(sql.startswith('SELECT ') and ';' not in sql, 'Only one SELECT is allowed.')
        ensure(self.reads + 1000 <= ROW_LIMIT, 'Read allowance reached. Keep intake buffered.')
        result = self.request(sql, list(args))
        meta = result.get('meta', {})
        scanned = meta.get('rows_read')
        rows = result.get('results')
        ensure(result.get('success') is True and type(scanned) is int and scanned >= 0
               and meta.get('rows_written') == 0 and isinstance(rows, list),
               'Read-only result metadata failed validation.')
        self.reads += scanned
        # D1 returns cost after execution. Stop even on the final page if
        # a statement exceeded its allowance. No automatic retries.
        ensure(self.reads <= ROW_LIMIT, 'Read allowance exceeded. Keep intake buffered.')
        return rows


def inventory(query):
    slots = ','.join('?' for _ in SOURCE)
    entries = query(f'SELECT name,sql FROM sqlite_master WHERE name IN ({slots})', list(SOURCE))
    observed = {row['name']: ' '.join(row['sql'].split()) for row in entries}
    ensure(observed == SOURCE, 'Missing or changed reporting schema. Review before copying.')


def boundary(query):
    result = {}
    for name, fields in DAY_CHECKS.items():
        columns = ['day', 'items', *fields.split()]
        totals = ','.join(f'sum({field}) AS {field}' for field in columns[2:])
        sql = f'SELECT day,count(*) AS items,{totals} FROM {name} GROUP BY day ORDER BY day LIMIT 10001'
        rows = query(sql)
        ensure(len(rows) < 10001, 'Day range exceeds the verification window.')
        result[name] = [tuple(row[c] for c in columns) for row in rows]
    ensure(result['counts'] and result['counter_days'], 'Missing reporting history.')
    return result


def source_rows(db, query, name, check):
    ensure(name in TABLES, 'Unexpected reporting table.')
    columns = db.execute(f'PRAGMA table_info("{name}")').fetchall()
    names = [r[1] for r in columns]
    keys = [r[1] for r in sorted(columns, key=lambda r: r[5]) if r[5]]
    ensure(keys and all(re.fullmatch('[a-zA-Z_][a-zA-Z_0-9]*', c) for c in names),
           'Unsupported key or column in ' + name)
    fields = ','.join(f'"{c}"' for c in names)
    order = ','.join(f'"{k}"' for k in keys)
    base = f'SELECT {fields} FROM "{name}"'
    cursor = db.execute(f'{base} ORDER BY {order}') if check else None
    insert = f'INSERT INTO "{name}" ({fields}) VALUES ({",".join("?" for _ in names)})'
    size = min(PAGE, 4) if name in SMALL_PAGES else PAGE
    args = ()
    while True:
        where = f' WHERE ({order})>({",".join("?" for _ in keys)})' if args else ''
        rows = query(f'{base}{where} ORDER BY {order} LIMIT {size}', args)
        ensure(len(rows) <= size, 'Invalid page length for ' + name)
        for row in rows:
            ensure(row.keys() == set(names), 'Projection changed for ' + name)
            key = tuple(row[c] for c in keys)
            ensure(not args or key > args, 'Non-advancing key in ' + name)
            args = key
            values = tuple(row[c] for c in names)
            ensure(all(x is None or isinstance(x, str) or
                       (type(x) is int and abs(x) < 2**53) for x in values),
                   'Unexpected storage type or unsafe integer in ' + name)
            if cursor is None:
                db.execute(insert, values)
            else:
                ensure(values == cursor.fetchone(), 'Frozen source differs in ' + name)
        if len(rows) < size:
            break
    if cursor is not None:
        ensure(cursor.fetchone() is None, 'Extra local rows in ' + name)


def validate(db):
    ensure(schema(db) == LOCAL, 'Unexpected local schema or index.')
    ensure(db.execute('PRAGMA integrity_check').fetchall() == [('ok',)]
           and not db.execute('PRAGMA foreign_key_check').fetchone(), 'SQLite integrity check failed.')
    for name in ('salts', 'limits'):
        ensure(not db.execute(f'SELECT 1 FROM {name} LIMIT 1').fetchone(), 'Seed already in use.')
    for name in ('counter_snapshot', 'public_page_totals'):
        ensure(db.execute(f'SELECT 1 FROM {name} WHERE id=1').fetchone(), 'Missing ' + name)
    ensure(db.execute('SELECT kept = eligible - toolShort - toolDistributed '
                      '- siteShort - siteDistributed FROM counter_snapshot WHERE id=1').fetchone()[0] == 1,
           'Inconsistent public counter snapshot.')


def transfer(db, query, check, *, audit=False):
    db.execute('PRAGMA trusted_schema=OFF')
    db.execute('PRAGMA temp_store=MEMORY')
    db.row_factory = None
    if check:
        db.execute('PRAGMA query_only=ON')
        validate(db)
    else:
        db.execute('PRAGMA synchronous=FULL')
        db.executescript(SCHEMA + EMPTY)
        db.execute('BEGIN IMMEDIATE')
    inventory(query)
    before = boundary(query)
    for name in TABLES:
        if not check or name not in (AUDIT_SNAPSHOTS if audit else SNAPSHOTS):
            source_rows(db, query, name, check)
    def local(sql):
        cursor = db.execute(sql)
        columns = [c[0] for c in cursor.description]
        return [dict(zip(columns, row)) for row in cursor]
    ensure(boundary(local) == before, 'Local daily totals differ. Keep intake buffered.')
    inventory(query)
    ensure(boundary(query) == before, 'Reporting source changed. Keep intake buffered.')
    if not check:
        db.commit()
        validate(db)


def digest(path):
    value = hashlib.sha256()
    with path.open('rb') as src:
        for block in iter(lambda: src.read(1048576), b''):
            value.update(block)
    return value.hexdigest()


def private(path, directory=False):
    info = path.lstat()
    kind = stat.S_ISDIR if directory else stat.S_ISREG
    ensure(kind(info.st_mode) and info.st_uid == os.geteuid() and not info.st_mode & 0o077
           and (directory or info.st_nlink == 1), 'Use a private owner-only path and file.')


def clean(path):
    ensure(not any(os.path.lexists(str(path) + suffix) for suffix in ('-journal', '-wal', '-shm')),
           'Seed has SQLite sidecars. Preserve them and use a fresh destination.')


def sync(path):
    with path.open('rb') as file:
        os.fsync(file.fileno())


def publish(path, request, check=False):
    path = path.absolute()
    ensure(path.suffix == '.sqlite', 'Destination must end in .sqlite.')
    private(path.parent, directory=True)
    receipt = Path(str(path) + '.checked.json')
    query = Reader(request)
    if check:
        if os.path.lexists(receipt):
            private(receipt)
            receipt.unlink()
        private(path)
    else:
        ensure(not os.path.lexists(path) and not os.path.lexists(receipt), 'Destination already exists.')
    clean(path)
    with tempfile.TemporaryDirectory(dir=path.parent) as tmp:
        candidate = Path(tmp) / 'seed.sqlite'
        if check:
            expected = digest(path)
            with closing(sqlite3.connect(path.as_uri() + '?mode=ro&immutable=1', uri=True)) as db:
                transfer(db, query, True)
            clean(path)
            ensure(digest(path) == expected, 'Local copy changed during verification.')
            target = receipt
            metadata = dict(version=1, verified=True, tables=len(TABLES), sha256=expected,
                            checked=int(time.time()), reads=query.reads)
            candidate.write_text(json.dumps(metadata) + '\n')
        else:
            with closing(sqlite3.connect(candidate)) as db:
                transfer(db, query, False)
            clean(candidate)
            target = path
        candidate.chmod(0o600)
        sync(candidate)
        os.link(candidate, target)
        candidate.unlink()
    fd = os.open(path.parent, os.O_RDONLY | os.O_DIRECTORY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)
    return query.reads


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('destination', type=Path)
    parser.add_argument('--check', action='store_true', help='Compare a frozen seed against D1')
    args = parser.parse_args()
    ensure(os.geteuid() == 0, 'Run the seed tool as root.')
    os.umask(0o077)
    private(CONFIG)
    query = mirror.reader(json.loads(CONFIG.read_text()))
    reads = publish(args.destination, query, args.check)
    print('Verified frozen reporting data.' if args.check else 'Seed copied. Run --check before promotion.')
    print(f'{len(TABLES)} reporting tables, {len(SNAPSHOTS)} snapshot-only. D1 rows read {reads:,}. Writes 0.')


if __name__ == '__main__':
    try:
        main()
    except Refused as e:
        sys.exit(str(e))
    except Exception as e:
        # Never emit private parameters, signed headers, SQL values or raw response bodies.
        sys.exit('Seed failed (' + type(e).__name__ + '). Keep intake buffered and review locally.')
