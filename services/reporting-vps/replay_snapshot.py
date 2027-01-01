#!/usr/bin/env python3
"""Preserve the first blocked replay while the receiver continues accepting deliveries.

This is a recovery checkpoint, not a replacement for the current databases.
Run as root with python3 -I. Never open a live WAL database as immutable.
"""
from contextlib import closing
from hashlib import sha256
import json
import os
from pathlib import Path
import shutil
import sqlite3
import stat
import sys
import tempfile
import time

sys.dont_write_bytecode = True
if __name__ == '__main__':
    sys.path.insert(0, '/opt/coolcode-reporting')
import cutover as ct
from cutover import Refused, ensure


def blocked():
    current = ct.status()
    now = ct.millis()
    ensure(current['phase'] == 'replaying' and current['error'] is not None
           and current['applied'] == 0 and current['pending'] > 0
           and current['raw'] is not None and current['raw'] == current['seedRaw']
           and 0 < current['firstDelivery'] <= current['lastDelivery']
           and now - 30000 <= current['updated'] <= now + 5000,
           'Expected a fresh blocked first replay. Inspect status before proceeding.')
    return current


def service_file(path, uid):
    st = path.lstat()
    ensure(stat.S_ISREG(st.st_mode) and st.st_nlink == 1 and st.st_uid == uid
           and not st.st_mode & 0o077, 'Unexpected reporting file or sidecar ownership or permissions.')
    return st


def frozen_seed(uid):
    marker = ct.DATA / ct.MARKER
    ensure(service_file(marker, uid).st_size <= 4096, 'Invalid seed marker.')
    receipt = marker.read_bytes()
    ready = ct.DATA / ct.READY
    service_file(ready, uid)
    ct.seed.clean(ready)
    digest = ct.seed.digest(ready)
    ensure(json.loads(receipt)['sha256'] == digest, 'Staged seed digest mismatch.')
    for path in ct.ARCHIVE.glob('seed-*.sqlite.checked.json'):
        ct.seed.private(path)
        if path.read_bytes() == receipt:
            archive = Path(str(path).removesuffix('.checked.json'))
            ensure(ct.checked(archive) == receipt, 'Archived receipt mismatch.')
            with closing(sqlite3.connect(archive.as_uri() + '?mode=ro&immutable=1', uri=True)) as db:
                return receipt, pageviews(db)
    raise Refused('No verified root archive matches the receiver marker.')


def pageviews(db):
    return db.execute("SELECT coalesce(sum(total),0) FROM counts WHERE type='pageview'").fetchone()[0]


def online_copy(source, dest, uid):
    # Require both sidecars before opening, so a privileged reader does not
    # create root-owned WAL files in the running service directory.
    files = [source, Path(str(source) + '-wal'), Path(str(source) + '-shm')]
    before = [service_file(path, uid) for path in files]
    deadline = time.monotonic() + 30

    def progress(*_):
        ensure(time.monotonic() < deadline, 'SQLite snapshot timed out. Keep the receiver running.')

    with closing(sqlite3.connect(source.as_uri() + '?mode=ro', uri=True, timeout=3)) as src:
        src.executescript('PRAGMA query_only=ON; PRAGMA trusted_schema=OFF; BEGIN;')
        ensure(src.execute('PRAGMA journal_mode').fetchone() == ('wal',), 'Expected WAL mode.')
        # Pin a read view so continued arrivals cannot restart the backup indefinitely.
        src.execute('SELECT count(*) FROM sqlite_schema').fetchone()
        with closing(sqlite3.connect(dest)) as out:
            src.backup(out, pages=512, progress=progress)
    ensure(all(os.path.samestat(old, service_file(path, uid)) for old, path in zip(before, files)),
           'Live SQLite files changed during snapshot.')
    dest.chmod(0o600)
    ct.seed.clean(dest)
    ct.seed.sync(dest)


def verify(dest, initial, raw):
    key = ct.CONFIG / 'inbox'
    ct.seed.private(key)
    fingerprint = sha256(bytes.fromhex(key.read_text('ascii').strip())).hexdigest()
    for name in ('inbox.sqlite', 'reports.sqlite'):
        with closing(sqlite3.connect((dest / name).as_uri() + '?mode=ro&immutable=1', uri=True)) as db:
            db.executescript('PRAGMA trusted_schema=OFF; PRAGMA temp_store=MEMORY;')
            ensure(db.execute('PRAGMA quick_check').fetchall() == [('ok',)], 'Snapshot integrity failed.')
            if name == 'inbox.sqlite':
                ensure(db.execute('SELECT phase,fingerprint,firstDelivery,applied,seedRaw FROM state').fetchall()
                       == [('replaying', fingerprint, initial['firstDelivery'], 0, raw)],
                       'Inbox state, credentials or recording boundary mismatch.')
                count, valid = db.execute("""SELECT count(*),sum(typeof(payload)='blob' AND length(payload)>28)
                                            FROM inbox""").fetchone()
                ensure(count >= initial['pending'] and count == valid,
                       'Missing, cleared or invalid inbox deliveries.')
            else:
                ensure(not db.execute('SELECT 1 FROM _cc_receipts LIMIT 1').fetchone(),
                       'Replay has committed a receipt. Inspect the current receiver.')
                ensure(db.execute('SELECT total FROM _cc_base').fetchall() == [(raw,)] and pageviews(db) == raw,
                       'Snapshot totals differ from the verified seed.')


def snapshot():
    with ct.locked_archive():
        initial = blocked()
        uid = ct.state().st_uid
        receipt, raw = frozen_seed(uid)
        ensure(raw == initial['seedRaw'], 'Reporting boundary differs from the archived seed.')
        sources = [ct.DATA / name for name in ('inbox.sqlite', 'reports.sqlite')]
        size = sum(service_file(Path(str(src) + suffix), uid).st_size
                   for src in sources for suffix in ('', '-wal', '-shm'))
        ensure(shutil.disk_usage(ct.ARCHIVE).free >= size + 64 * 1024 * 1024, 'Insufficient snapshot space.')
        dest = Path(tempfile.mkdtemp(prefix='replay-', dir=ct.ARCHIVE))
        # Copy inbox first. A later reporting snapshot with zero receipts
        # still represents the baseline at that inbox boundary. Later
        # deliveries remain in the live inbox and must never be overwritten.
        for src in sources:
            online_copy(src, dest / src.name, uid)
        verify(dest, initial, raw)
        current = blocked()
        ensure(current['firstDelivery'] == initial['firstDelivery'] and current['seedRaw'] == raw
               and current['pending'] >= initial['pending'], 'Replay changed during snapshot.')
        ct.publish(dest, ct.MARKER, receipt)
        ct.publish(dest, 'complete', b'ok\n')
        return dest


if __name__ == '__main__':
    try:
        ensure(os.geteuid() == 0 and len(sys.argv) == 1, 'Run replay_snapshot.py as root without arguments.')
        os.umask(0o077)
        print(snapshot())
    except Refused as error:
        sys.exit(str(error))
    except Exception as error:
        sys.exit(f'Replay snapshot failed ({type(error).__name__}). Keep the receiver running.')
