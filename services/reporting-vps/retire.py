#!/usr/bin/env python3
"""Migrate the remaining coolcode-reports operations into an independent database.

Run as root with python3 -I /opt/coolcode-reporting/retire.py ACTION.

check    Inspect D1 schema and emergency queue. No local copy or D1 writes.
prepare  Only with both operations writers paused and old requests drained.
         Read twice, verify, save a private baseline, then install a new file.
audit    Compare D1 with that baseline, including after the VPS takes over.
refresh  Before activation only, while still paused. Replace a pristine,
         unopened installation if late D1 writes appeared. Repeat audit.
backup   Take a consistent private online SQLite backup, including WAL changes.
         Use backup --daily for a scheduled once-per-UTC-day copy.
verify   Verify the newest completed operations backup (or --archive PATH).

Neither two reads nor an empty queue prevents future writes. Keep the old D1
and its reader until all writers are off that binding and the final audit passes.
This tool never opens reports.sqlite or inbox.sqlite and never replays events.
The private archive contains owner sessions, salts and issue descriptions.
Protect copies like credentials. Never commit, serve or paste archive contents.
Put this in root's crontab only after activation for daily local snapshots.

    17 3 * * * /usr/bin/python3 -I /opt/coolcode-reporting/retire.py backup --daily

Every completed snapshot in /var/backups/coolcode-reporting/operations is
verified. Keep an encrypted off-host copy and manage retention separately.
This command never prunes archives and reserves 128 MiB of disk headroom.
"""

import argparse
from contextlib import closing
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import sqlite3
import stat
import sys
import tempfile
import time
import uuid

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
import cutover
import maintenance
import seed
from seed import Refused, ensure

FILE = 'operations.sqlite'
MARKER = FILE + '.checked.json'
RESERVE = 128 * 1024**2
# Static, reviewed definitions. Never execute SQL from the D1 catalogue.
# Preserve the field order of older tables upgraded with ALTER TABLE.
OPERATIONS = """
CREATE TABLE api_error_tests ( id TEXT PRIMARY KEY, origin TEXT NOT NULL, route TEXT NOT NULL, status INTEGER NOT NULL, code TEXT NOT NULL, tested_at TEXT NOT NULL, recovered_at TEXT) WITHOUT ROWID;
CREATE TABLE api_lookup_daily ( day TEXT NOT NULL, route TEXT NOT NULL, sample INTEGER NOT NULL, status INTEGER NOT NULL, code TEXT NOT NULL, hits INTEGER NOT NULL, elapsed_ms INTEGER NOT NULL, first_at TEXT NOT NULL, PRIMARY KEY(day,route,sample,status,code)) WITHOUT ROWID;
CREATE TABLE api_outcomes ( day TEXT NOT NULL, route TEXT NOT NULL, status INTEGER NOT NULL, code TEXT NOT NULL, hits INTEGER NOT NULL, first_at TEXT NOT NULL, last_at TEXT NOT NULL, PRIMARY KEY(day,route,status,code)) WITHOUT ROWID;
CREATE TABLE community_ballots ( poll TEXT NOT NULL, ballot TEXT NOT NULL, choice TEXT NOT NULL, PRIMARY KEY(poll,ballot));
CREATE TABLE community_homepage (id INTEGER PRIMARY KEY, settings TEXT NOT NULL);
CREATE TABLE community_polls ( sequence INTEGER PRIMARY KEY, poll TEXT UNIQUE NOT NULL, title TEXT NOT NULL, options TEXT NOT NULL, manual TEXT NOT NULL, created TEXT NOT NULL, closed TEXT);
CREATE TABLE discovery_budget (id TEXT PRIMARY KEY,hits INTEGER NOT NULL,expiry INTEGER NOT NULL);
CREATE TABLE discovery_cache (id TEXT PRIMARY KEY,payload TEXT NOT NULL,expiry INTEGER NOT NULL);
CREATE TABLE edge_ai_sample_days ( day TEXT PRIMARY KEY, until_ms INTEGER NOT NULL, summary TEXT NOT NULL ) WITHOUT ROWID;
CREATE TABLE edge_behaviour_days ( day TEXT PRIMARY KEY, captured_ms INTEGER NOT NULL, packed TEXT NOT NULL, published TEXT ) WITHOUT ROWID;
CREATE TABLE edge_behaviour_private ( day TEXT PRIMARY KEY, captured_ms INTEGER NOT NULL, previous_ms INTEGER NOT NULL, summary TEXT NOT NULL ) WITHOUT ROWID;
CREATE TABLE edge_case_evidence ( day TEXT NOT NULL, study TEXT NOT NULL, packed TEXT NOT NULL, PRIMARY KEY (day,study) ) WITHOUT ROWID;
CREATE TABLE edge_catalogue_arrivals ( observed_ms INTEGER PRIMARY KEY, additions TEXT NOT NULL );
CREATE TABLE edge_clock (id INTEGER PRIMARY KEY CHECK(id=1), tick_ms INTEGER NOT NULL, result TEXT NOT NULL);
CREATE TABLE edge_comparisons ( day TEXT PRIMARY KEY, reviewed TEXT NOT NULL ) WITHOUT ROWID;
CREATE TABLE edge_days ( day TEXT PRIMARY KEY, until_ms INTEGER NOT NULL, limited INTEGER NOT NULL, packed TEXT NOT NULL, published TEXT , summary TEXT) WITHOUT ROWID;
CREATE TABLE edge_pattern_cases ( id TEXT PRIMARY KEY, day TEXT NOT NULL, reviewed TEXT NOT NULL ) WITHOUT ROWID;
CREATE TABLE edge_pattern_days ( day TEXT PRIMARY KEY, supplement TEXT, published TEXT ) WITHOUT ROWID;
CREATE TABLE edge_pattern_private (day TEXT PRIMARY KEY, captured_ms INTEGER NOT NULL, summary TEXT NOT NULL) WITHOUT ROWID;
CREATE TABLE edge_port_days ( day TEXT PRIMARY KEY, sampled INTEGER NOT NULL CHECK(sampled IN (0,1)), requests INTEGER NOT NULL CHECK(requests>=0), peak_distinct INTEGER NOT NULL CHECK(peak_distinct BETWEEN 0 AND requests), totals TEXT NOT NULL, published TEXT ) WITHOUT ROWID;
CREATE TABLE edge_repairs ( day TEXT PRIMARY KEY, until_ms INTEGER NOT NULL, packed TEXT NOT NULL ) WITHOUT ROWID;
CREATE TABLE edge_resource_days ( day TEXT PRIMARY KEY, captured_ms INTEGER NOT NULL, batches INTEGER, read_queries INTEGER, write_queries INTEGER, rows_read INTEGER, rows_written INTEGER, invocations INTEGER, subrequests INTEGER, CHECK (batches IS NOT NULL OR invocations IS NOT NULL) ) WITHOUT ROWID;
CREATE TABLE edge_sharing_days ( day TEXT PRIMARY KEY, until_ms INTEGER NOT NULL, summary TEXT NOT NULL ) WITHOUT ROWID;
CREATE TABLE edge_signal_state ( day TEXT PRIMARY KEY, through_ms INTEGER NOT NULL, checked_ms INTEGER NOT NULL, status TEXT NOT NULL ) WITHOUT ROWID;
CREATE TABLE edge_study_days ( day TEXT PRIMARY KEY, captured_ms INTEGER NOT NULL, packed TEXT NOT NULL, published TEXT ) WITHOUT ROWID;
CREATE TABLE edge_study_editions ( day TEXT PRIMARY KEY, first_ms INTEGER NOT NULL, checked_ms INTEGER NOT NULL, edition TEXT NOT NULL, changed INTEGER NOT NULL ) WITHOUT ROWID;
CREATE TABLE edge_study_sources ( day TEXT PRIMARY KEY, captured_ms INTEGER NOT NULL, packed TEXT NOT NULL, finished INTEGER NOT NULL ) WITHOUT ROWID;
CREATE TABLE edge_trails ( day TEXT PRIMARY KEY, runs TEXT, replay TEXT ) WITHOUT ROWID;
CREATE TABLE edge_worker_windows (day TEXT PRIMARY KEY,packet TEXT NOT NULL) WITHOUT ROWID;
CREATE TABLE gateway_budget (id TEXT PRIMARY KEY, hits INTEGER NOT NULL, expiry INTEGER NOT NULL);
CREATE TABLE gateway_cache (id TEXT PRIMARY KEY, payload TEXT NOT NULL, expiry INTEGER NOT NULL, touched INTEGER NOT NULL);
CREATE TABLE measure_budget (month TEXT PRIMARY KEY,hits INTEGER NOT NULL,day TEXT NOT NULL,day_hits INTEGER NOT NULL,expiry INTEGER NOT NULL);
CREATE TABLE owner_sessions (id TEXT PRIMARY KEY, expires INTEGER NOT NULL, iv TEXT NOT NULL, sealed TEXT NOT NULL) WITHOUT ROWID;
CREATE TABLE `reports` ( `id` text PRIMARY KEY NOT NULL, `tool` text NOT NULL, `category` text NOT NULL, `description` text NOT NULL, `created` text NOT NULL, `status` text NOT NULL );
CREATE INDEX `reports_created` ON `reports` (`created`,`id`);
CREATE TABLE screenplaces_budget(id TEXT PRIMARY KEY,hits INTEGER NOT NULL,expiry INTEGER NOT NULL);
CREATE TABLE screenplaces_cache(id TEXT PRIMARY KEY,payload TEXT NOT NULL,expiry INTEGER NOT NULL);
CREATE TABLE screenplaces_salts(day TEXT PRIMARY KEY,secret TEXT NOT NULL);
CREATE TABLE sharing_ai_counts ( day TEXT NOT NULL, code TEXT NOT NULL, service TEXT NOT NULL, signal TEXT NOT NULL, tool TEXT NOT NULL, path TEXT NOT NULL, country TEXT NOT NULL, opens INTEGER NOT NULL, eligible INTEGER NOT NULL, actions INTEGER NOT NULL, PRIMARY KEY(day,code) ) WITHOUT ROWID;
CREATE TABLE sharing_records ( day TEXT NOT NULL, code TEXT NOT NULL, domain TEXT, office INTEGER, views INTEGER NOT NULL, PRIMARY KEY(day,code) ) WITHOUT ROWID;
CREATE TABLE worker_route_status(id INTEGER PRIMARY KEY,sample TEXT);
CREATE TABLE vps_outage_days ( day TEXT PRIMARY KEY, admissions INTEGER NOT NULL, ticket TEXT NOT NULL) WITHOUT ROWID;
"""
OUTBOX = ('CREATE TABLE vps_event_outbox ( created INTEGER NOT NULL, id TEXT NOT NULL, '
          'iv BLOB NOT NULL, sealed BLOB NOT NULL, PRIMARY KEY(created,id)) WITHOUT ROWID')
# The public counters here are fallback snapshots only. Keep rate limit salts
# with their counters. The live event limiter and all trends stay in reports.
SHARED = seed.SNAPSHOTS | {
    'owner_traffic_exclusions', 'counter_snapshot', 'public_page_totals', 'event_limits',
}
SCHEMA = OPERATIONS + seed.EMPTY + ''.join(seed.SOURCE[name] + ';\n' for name in sorted(SHARED))
REQUIRED = {'counts', 'reports', 'limits', 'salts', 'owner_traffic_exclusions', 'crawler_lists',
            'edge_days', 'community_polls', 'community_homepage', 'public_page_totals',
            'counter_snapshot'}


def model():
    with closing(sqlite3.connect(':memory:')) as db:
        db.executescript(SCHEMA)
        return seed.schema(db)


LOCAL = model()
TABLES = tuple(sorted(name for name, sql in LOCAL.items() if sql.startswith('CREATE TABLE ')))
EXPECTED = {**seed.LOCAL, **LOCAL, 'vps_event_outbox': OUTBOX}


def inventory(query):
    rows = query("SELECT name,sql FROM sqlite_master WHERE name NOT GLOB 'sqlite_*' "
                 "AND name!='_cf_KV' ORDER BY name LIMIT 501")
    ensure(len(rows) <= 500, 'Unexpected D1 catalogue size.')
    observed = {r['name']: ' '.join(r['sql'].split()) for r in rows}
    ensure(len(observed) == len(rows) and REQUIRED <= observed.keys(), 'Missing required D1 schema.')
    for name, sql in observed.items():
        ensure(name in EXPECTED, 'Unreviewed D1 object. Inspect the schema before migration.')
        ensure(sql == EXPECTED[name], 'Changed D1 schema for ' + name)
    if 'vps_event_outbox' in observed:
        ensure(not query('SELECT 1 AS pending FROM vps_event_outbox LIMIT 1'),
               'Pending emergency deliveries. Let the Worker drain them before continuing.')
    else:
        ensure('vps_outage_days' not in observed, 'Outage ledger exists without an emergency queue.')
    return sorted(observed)


def layout(db, name):
    columns = db.execute(f'PRAGMA table_info("{name}")').fetchall()
    fields = [c[1] for c in columns]
    keys = [c[1] for c in sorted(columns, key=lambda c: c[5]) if c[5]]
    ensure(keys and all(re.fullmatch('[A-Za-z_][A-Za-z0-9_]*', c) for c in fields),
           'Unreviewed columns in ' + name)
    return fields, keys


def copy_table(db, query, name, compare):
    """Keyset pages avoid offset scans. Compare every key and value on pass two."""
    fields, keys = layout(db, name)
    order = ','.join(f'"{k}"' for k in keys)
    projection = ','.join(f'"{c}"' for c in fields)
    base = f'SELECT {projection} FROM "{name}"'
    insert = f'INSERT INTO "{name}" VALUES({",".join("?" for _ in fields)})'
    cursor = db.execute(f'{base} ORDER BY {order}') if compare else None
    size = 4 if name.startswith('edge_') or name.endswith('_cache') or name == 'crawler_lists' else seed.PAGE
    last = ()
    total = 0
    while True:
        where = f' WHERE ({order})>({",".join("?" for _ in keys)})' if last else ''
        rows = query(f'{base}{where} ORDER BY {order} LIMIT {size}', last)
        ensure(len(rows) <= size, 'Unexpected D1 page size for ' + name)
        for row in rows:
            ensure(row.keys() == set(fields), 'Unexpected D1 fields for ' + name)
            values = tuple(row[c] for c in fields)
            ensure(all(v is None or isinstance(v, str) or
                       (type(v) is int and abs(v) < 2**53) for v in values),
                   'Unexpected D1 type or unsafe integer in ' + name)
            key = tuple(row[c] for c in keys)
            ensure(None not in key and (not last or key > last), 'Invalid or unordered key in ' + name)
            last = key
            if compare:
                ensure(cursor.fetchone() == values, 'D1 differs from the frozen copy in ' + name)
            else:
                db.execute(insert, values)
            total += 1
        if len(rows) < size:
            break
    if compare:
        ensure(cursor.fetchone() is None, 'Rows missing from D1 in ' + name)
    return total


def transfer(db, query, names, compare=False):
    db.execute('PRAGMA trusted_schema=OFF')
    if compare:
        db.execute('PRAGMA query_only=ON')
    else:
        db.executescript(SCHEMA)
        db.execute('BEGIN IMMEDIATE')
    checked = {}
    for name in TABLES:
        if name == 'event_limits' or name not in names:
            ensure(not db.execute(f'SELECT 1 FROM "{name}" LIMIT 1').fetchone(),
                   'Unexpected data in empty local table ' + name)
        else:
            checked[name] = copy_table(db, query, name, compare)
    ensure(inventory(query) == names, 'D1 objects changed during copy. Keep operations paused.')
    if not compare:
        db.commit()
    return checked


def validate(db):
    db.execute('PRAGMA trusted_schema=OFF')
    ensure(seed.schema(db) == LOCAL, 'Unexpected operations schema.')
    ensure(db.execute('PRAGMA integrity_check').fetchall() == [('ok',)]
           and not db.execute('PRAGMA foreign_key_check').fetchone(),
           'Operations database integrity check failed.')


def space(path, size=0):
    free = shutil.disk_usage(path).free
    ensure(free >= RESERVE + size, 'Insufficient disk space. Keep at least 128 MiB free after copying.')
    return free - RESERVE


def protected(path):
    info = path.lstat()
    ensure(stat.S_ISREG(info.st_mode) and info.st_uid == cutover.state().st_uid
           and info.st_nlink == 1 and stat.S_IMODE(info.st_mode) == 0o600,
           'Unexpected file or permissions in reporting state.')
    return info


def read_marker():
    marker = cutover.DATA / MARKER
    ensure(protected(marker).st_size <= 4096, 'Invalid operations marker.')
    data = json.loads(marker.read_bytes())
    ensure(data.get('version') == 1 and data.get('verified') is True
           and data.get('tables') == len(TABLES)
           and all(re.fullmatch('[0-9a-f]{64}', data.get(k, '')) for k in ('sha256', 'source')) and
           re.fullmatch(r'frozen-[A-Za-z0-9_-]+', data.get('baseline', '')),
           'Invalid operations marker.')
    return data


def readonly(path):
    return closing(sqlite3.connect(path.as_uri() + '?mode=ro&immutable=1', uri=True))


def verify(archive):
    seed.private(archive, directory=True)
    path = archive / FILE
    seed.private(path)
    seed.clean(path)
    seed.private(archive / MARKER)
    receipt = json.loads((archive / MARKER).read_bytes())
    ensure(receipt['version'] == 1 and receipt['verified'] is True
           and receipt['tables'] == len(TABLES) and receipt['sha256'] == seed.digest(path),
           'Operations backup checksum or receipt failed.')
    with readonly(path) as db:
        validate(db)
    return receipt


def archive_root():
    root = cutover.ARCHIVE / 'operations'
    root.mkdir(mode=0o700, exist_ok=True)
    seed.private(root, directory=True)
    return root


def seal(folder, **extra):
    path = folder / FILE
    path.chmod(0o600)
    seed.clean(path)
    with readonly(path) as db:
        validate(db)
    seed.sync(path)
    receipt = dict(version=1, verified=True, checked=int(time.time()), tables=len(TABLES),
                   sha256=seed.digest(path), **extra)
    cutover.publish(folder, MARKER, json.dumps(receipt, sort_keys=True).encode('ascii') + b'\n')
    fd = os.open(folder.parent, os.O_RDONLY | os.O_DIRECTORY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)
    ensure(verify(folder) == receipt, 'Private operations archive did not verify.')
    return receipt


def fingerprint(names):
    return hashlib.sha256(json.dumps([(name, EXPECTED[name]) for name in names]).encode()).hexdigest()


def pristine(root):
    """Never replace a used database, including an uncheckpointed WAL."""
    path = cutover.DATA / FILE
    seed.clean(path)
    info = protected(path)
    digest = seed.digest(path)
    if os.path.lexists(cutover.DATA / MARKER):
        receipt = read_marker()
        ensure(digest == receipt['sha256'] and receipt == verify(root / receipt['baseline']),
               'Operations database changed. Do not refresh after activation.')
    else:
        # A power loss between file and marker installation is recoverable
        # only if an identical, verified root-owned baseline exists.
        ensure(any(verify(folder)['sha256'] == digest for folder in root.glob('frozen-*')
                   if (folder / MARKER).exists()), 'Unknown operations file without a marker.')
    seed.clean(path)
    ensure(os.path.samestat(info, protected(path)), 'Operations file changed during verification.')
    return digest


def install(folder, previous):
    data = cutover.DATA
    dest = data / FILE
    marker = data / MARKER
    src = folder / FILE
    space(data, src.stat().st_size)
    seed.clean(dest)
    if previous is None:
        ensure(not os.path.lexists(marker), 'Existing marker. Inspect operations before proceeding.')
        cutover.publish(data, FILE, src.read_bytes())
    else:
        staging = '.operations-' + uuid.uuid4().hex
        cutover.publish(data, staging, src.read_bytes())
        try:
            ensure(pristine(folder.parent) == previous, 'Operations changed. Refresh cancelled.')
            marker.unlink(missing_ok=True)
            os.replace(data / staging, dest)
        finally:
            (data / staging).unlink(missing_ok=True)
    protected(dest)
    ensure(seed.digest(dest) == seed.digest(src), 'Installed file differs. Leave operations paused.')
    cutover.publish(data, MARKER, (folder / MARKER).read_bytes())


def prepare(query, refresh=False):
    root = archive_root()
    dest = cutover.DATA / FILE
    if refresh:
        previous = pristine(root)
    else:
        ensure(not os.path.lexists(dest) and not os.path.lexists(cutover.DATA / MARKER),
               'Operations already installed. Keep the database and its WAL and SHM files. '
               'Do not repeat prepare or refresh on a live server.')
        seed.clean(dest)
        previous = None
    names = inventory(query)
    room = space(root, 2 * 1024**2)
    folder = Path(tempfile.mkdtemp(prefix='frozen-', dir=root))
    path = folder / FILE
    try:
        with closing(sqlite3.connect(path)) as db:
            db.execute('PRAGMA synchronous=FULL')
            page = db.execute('PRAGMA page_size').fetchone()[0]
            db.execute(f'PRAGMA max_page_count={min(room // 2, 512 * 1024**2) // page}')
            checked = transfer(db, query, names)
        seed.clean(path)
        with readonly(path) as db:
            ensure(transfer(db, query, names, compare=True) == checked, 'D1 row totals changed.')
        receipt = seal(folder, baseline=folder.name, source=fingerprint(names),
                       reads=query.reads, copied=len(checked), rows=sum(checked.values()))
    except BaseException:
        if not (folder / MARKER).exists():
            shutil.rmtree(folder)
        raise
    install(folder, previous)
    return receipt


def audit(query):
    protected(cutover.DATA / FILE)
    marker = read_marker()
    folder = archive_root() / marker['baseline']
    ensure(verify(folder) == marker, 'Operations marker and private baseline disagree.')
    names = inventory(query)
    ensure(marker['source'] == fingerprint(names), 'D1 catalogue changed after preparation.')
    with readonly(folder / FILE) as db:
        checked = transfer(db, query, names, compare=True)
    ensure(sum(checked.values()) == marker['rows'] and len(checked) == marker['copied'],
           'Unexpected audit totals.')
    return marker


def online_copy(path, target):
    """Pin a consistent read transaction before copying, even with live WAL writes."""
    info = protected(path)
    uid = os.geteuid()
    try:
        # If SQLite must create a shared-memory file, it belongs to Docker's
        # existing service user. Open the source without root privileges.
        os.seteuid(info.st_uid)
        src = sqlite3.connect(path.as_uri() + '?mode=ro', uri=True, timeout=5)
        try:
            src.execute('PRAGMA trusted_schema=OFF')
            src.execute('PRAGMA query_only=ON')
            src.execute('BEGIN')
            count = src.execute('PRAGMA page_count').fetchone()[0]
            page = src.execute('PRAGMA page_size').fetchone()[0]
        except BaseException:
            src.close()
            raise
    finally:
        os.seteuid(uid)
    with closing(src):
        ensure(os.path.samestat(info, protected(path)), 'Operations file changed during backup.')
        space(target.parent, count * page)
        deadline = time.monotonic() + 120

        def progress(*_):
            ensure(time.monotonic() < deadline, 'Operations backup timed out.')

        with closing(sqlite3.connect(target)) as dst:
            dst.execute('PRAGMA trusted_schema=OFF')
            src.backup(dst, pages=512, progress=progress)
            dst.execute('PRAGMA journal_mode=DELETE')
    ensure(os.path.samestat(info, protected(path)), 'Operations replaced during backup.')


def backups(root, pattern):
    return sorted((folder for folder in root.glob(pattern) if (folder / MARKER).is_file()),
                  key=lambda folder: (folder / MARKER).stat().st_mtime_ns, reverse=True)


def backup(daily=False):
    root = archive_root()
    today = datetime.now(timezone.utc).date().isoformat()
    prefix = ('daily-' if daily else 'backup-') + today + '-'
    if daily:
        complete = backups(root, prefix + '*')
        if complete:
            verify(complete[0])
            return complete[0]
    marker = read_marker()
    space(root, protected(cutover.DATA / FILE).st_size)
    folder = Path(tempfile.mkdtemp(prefix=prefix, dir=root))
    try:
        online_copy(cutover.DATA / FILE, folder / FILE)
        ensure(read_marker() == marker, 'Activation marker changed during backup.')
        seal(folder, baseline=marker['baseline'], source=marker['source'])
        return folder
    except BaseException:
        if not (folder / MARKER).exists():
            shutil.rmtree(folder)
        raise


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('action', choices=('check', 'prepare', 'refresh', 'audit', 'backup', 'verify'))
    parser.add_argument('--daily', action='store_true', help='backup only, reuse a verified UTC daily copy')
    parser.add_argument('--archive', type=Path, help='verify only, absolute private backup directory')
    args = parser.parse_args()
    ensure(os.geteuid() == 0, 'Run as root on the reporting VPS.')
    ensure(not args.daily or args.action == 'backup', '--daily is for backup only.')
    ensure(not args.archive or args.action == 'verify', '--archive is for verify only.')
    os.umask(0o077)
    if args.action == 'check':
        query = seed.Reader(cutover.reader())
        names = inventory(query)
        print('Reviewed D1 schema. Pending emergency deliveries 0.')
        missing = set(TABLES) - set(names) - {'event_limits', 'vps_outage_days'}
        if missing:
            print('Check these absent source tables before preparing. They will start empty.')
            print(', '.join(sorted(missing)))
        print(len((set(TABLES) & set(names)) - {'event_limits'}), 'source tables to copy.',
              len(TABLES), 'destination tables. D1 rows read', query.reads, 'writes 0.')
        return
    if args.action in ('prepare', 'refresh'):
        maintenance.live()
    with cutover.locked_archive(create=args.action in ('prepare', 'refresh', 'backup')):
        if args.action == 'backup':
            print('Verified private operations backup', backup(args.daily))
            return
        if args.action == 'verify':
            folder = args.archive
            if not folder:
                choices = backups(archive_root(), '*')
                ensure(choices, 'No completed operations backup found.')
                folder = choices[0]
            verify(folder.absolute())
            print('Verified operations integrity and checksum', folder)
            return
        query = seed.Reader(cutover.reader())
        if args.action == 'audit':
            receipt = audit(query)
            print('Frozen D1 operations match the private, pre-activation baseline.')
        else:
            receipt = prepare(query, refresh=args.action == 'refresh')
            print('Operations installed and verified twice. Keep operations paused until audit.')
        print(receipt['copied'], 'source tables,', receipt['rows'], 'rows.',
              'Pending emergency deliveries 0. D1 rows read', query.reads, 'writes 0.')


if __name__ == '__main__':
    try:
        main()
    except Refused as exc:
        sys.exit(str(exc))
    except Exception as exc:
        sys.exit(f'Operations check failed ({type(exc).__name__}). Keep D1 and inspect locally.')
