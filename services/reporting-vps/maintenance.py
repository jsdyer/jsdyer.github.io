#!/usr/bin/env python3
"""Offline upgrade guards for the managed Docker installation."""
from contextlib import closing
from hashlib import sha256
import json
import os
from pathlib import Path
import re
import shutil
import sqlite3
import stat
import sys
import tempfile

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
import cutover
from cutover import CONFIG, DATA, ARCHIVE, Refused, ensure


def live(since=0):
    current = cutover.healthy()
    ensure(current['phase'] == 'live' and current['pending'] == 0, 'Wait for a healthy, drained live receiver.')
    ensure(max(since, cutover.millis() - 30000) <= current['updated'] <= cutover.millis() + 5000,
           'Stale reporting status. Inspect the receiver before upgrading.')


def verify(directory):
    marker = json.loads((directory / cutover.MARKER).read_bytes())
    ensure(marker['version'] == 1 and marker['verified'] is True, 'Invalid seed marker.')
    fingerprint = sha256(bytes.fromhex((CONFIG / 'inbox').read_text().strip())).hexdigest()
    operations = (directory / 'operations.sqlite').exists()
    ensure(operations == (directory / 'operations.sqlite.checked.json').exists(), 'Partial operations backup.')
    if operations:
        imported = json.loads((directory / 'operations.sqlite.checked.json').read_bytes())
        ensure(imported['verified'] is True and imported['version'] == 1, 'Operations import marker invalid.')
    for filename in ['inbox.sqlite', 'reports.sqlite'] + (['operations.sqlite'] if operations else []):
        uri = (directory / filename).as_uri() + '?mode=ro&immutable=1'
        with closing(sqlite3.connect(uri, uri=True)) as db:
            db.execute('PRAGMA trusted_schema=OFF')
            ensure(db.execute('PRAGMA quick_check').fetchall() == [('ok',)], 'Backup integrity failed.')
            if filename == 'inbox.sqlite':
                ensure(db.execute('SELECT phase,fingerprint FROM state').fetchall() == [('live', fingerprint)],
                       'Inbox backup does not match these credentials or is not live.')
                ensure(not db.execute('SELECT 1 FROM inbox WHERE payload IS NOT NULL LIMIT 1').fetchone(),
                       'Backup contains unapplied deliveries.')
            elif filename == 'operations.sqlite':
                db.execute('SELECT 1 FROM edge_days, reports, limits, salts, crawler_lists LIMIT 0')
            else:
                ensure(db.execute('SELECT count(*) FROM _cc_base').fetchone() == (1,), 'Missing baseline.')
    reach = CONFIG / 'runtime' / 'reach'
    if reach.exists():
        ensure(sha256(reach.read_bytes().strip()).hexdigest() == (directory / 'reach.sha256').read_text().strip(),
               'Direct key does not match the backup.')


def archive(source):
    ensure(re.fullmatch(r'/data/backup-[0-9]{13}', source), 'Unexpected snapshot location.')
    uid = cutover.state().st_uid
    fd = os.open(DATA / Path(source).name, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        ensure(os.fstat(fd).st_uid == uid, 'Unexpected snapshot owner.')
        with cutover.locked_archive(create=True):
            dest = Path(tempfile.mkdtemp(prefix='upgrade-', dir=ARCHIVE))
            for filename in ('complete', 'inbox.sqlite', 'reports.sqlite', cutover.MARKER, 'reach.sha256',
                             'operations.sqlite', 'operations.sqlite.checked.json'):
                try:
                    item = os.open(filename, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=fd)
                except FileNotFoundError:
                    if filename == 'reach.sha256' or (filename.startswith('operations.') and not (DATA / 'operations.sqlite.checked.json').exists()):
                        continue
                    raise
                with os.fdopen(item, 'rb') as src:
                    info = os.fstat(src.fileno())
                    ensure(stat.S_ISREG(info.st_mode) and info.st_uid == uid and info.st_nlink == 1,
                           'Unexpected backup file.')
                    if filename == 'complete':
                        ensure(src.read(4) == b'ok\n', 'Incomplete backup.')
                        continue
                    with (dest / filename).open('xb') as out:
                        shutil.copyfileobj(src, out)
                        out.flush()
                        os.fsync(out.fileno())
            verify(dest)
            cutover.publish(dest, 'complete', b'ok\n')
            print('Verified private snapshot', dest)
    finally:
        os.close(fd)


if __name__ == '__main__':
    if os.geteuid() or len(sys.argv) not in (2, 3):
        sys.exit('Run upgrade.sh as root.')
    os.umask(0o077)
    try:
        if sys.argv[1] == 'live':
            live(int(sys.argv[2]) if len(sys.argv) == 3 else 0)
        elif sys.argv[1] == 'archive':
            archive(sys.argv[2])
        elif sys.argv[1] == 'verify':
            root = Path(sys.argv[2]).absolute()
            cutover.seed.private(root, directory=True)
            ensure((root / 'complete').read_bytes() == b'ok\n', 'Missing snapshot completion marker.')
            verify(root)
            print('Checked database integrity and key fingerprints.')
        else:
            sys.exit('Unknown action.')
    except Refused as error:
        sys.exit(str(error))
    except Exception as error:
        sys.exit(f'Upgrade check failed ({type(error).__name__}). Inspect the existing installation.')
