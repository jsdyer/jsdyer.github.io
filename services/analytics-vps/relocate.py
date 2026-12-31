#!/usr/bin/env python3
"""Move a stopped CoolCode SQLite replica between two VPS hosts running the same release.

Only the local database moves. No Cloudflare API calls, credentials or status files.
Keep both timers disabled until the destination verifies. The transfer contains
private short-lived aggregate detail, so use SSH and remove it after validation.
"""
import argparse
from contextlib import closing, contextmanager
from datetime import datetime, timezone
import fcntl
import hashlib
import os
from pathlib import Path
import shutil
import sqlite3
import stat
import subprocess
import sys
import tempfile

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
import history
import mirror
import verify as parity

UNIT = 'coolcode-analytics'
STATE = Path('/var/lib') / UNIT
SCRIPT = Path('/opt') / UNIT / 'relocate.py'
FILE = 'analytics.sqlite3'
CHECKSUM = FILE + '.sha256'


class Refused(Exception):
    pass


def require(condition, message):
    if not condition:
        raise Refused(message)


def digest(file):
    checksum = hashlib.sha256()
    with file.open('rb') as stream:
        for block in iter(lambda: stream.read(1024*1024), b''):
            checksum.update(block)
    return checksum.hexdigest()


def _schema(db):
    rows = db.execute("SELECT type,name,sql FROM sqlite_master WHERE name NOT GLOB 'sqlite_*'")
    return {(kind, name, ' '.join(sql.split())) for kind, name, sql in rows}


def _check(db, now):
    # The exact mirror schema includes the live pagination state, day budgets,
    # gap records, in-progress backfills and saved comparisons. Fail closed on
    # a different release, a raw D1 dump, extra tables, views or triggers.
    db.execute('PRAGMA trusted_schema=OFF')
    with closing(sqlite3.connect(':memory:')) as template:
        history.initialize(template)
        mirror.Meter(template, None, now)
        parity.check(template, now)
        require(_schema(db) == _schema(template), 'Unexpected schema. Use the same mirror release on both hosts.')
    require(db.execute('PRAGMA quick_check').fetchall() == [('ok',)], 'SQLite quick_check failed.')


def _standalone(db, now):
    _check(db, now)
    require(db.execute('PRAGMA journal_mode=DELETE').fetchone()[0] == 'delete',
            'Cannot seal the copy as a standalone database.')
    db.execute('PRAGMA secure_delete=ON')
    history.prune(db, now)
    # Rebuild the copy only, including after a long delay in transit.
    db.execute('VACUUM')
    _check(db, now)
    oldest = int(now.timestamp() // 60) - history.RETENTION
    for table in history.MINUTES:
        require(not db.execute(f'SELECT 1 FROM {table} WHERE minute<? LIMIT 1', (oldest,)).fetchone(),
                'Expired minute rows remain.')


def _sync_dir(directory):
    fd = os.open(directory, os.O_RDONLY | os.O_DIRECTORY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


@contextmanager
def _lock(state):
    fd = os.open(state/'lock', os.O_WRONLY | os.O_CREAT | os.O_NOFOLLOW, 0o600)
    try:
        fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        yield
    finally:
        os.close(fd)


def _send(state, stream, now):
    source = state/FILE
    with _lock(state):
        require(source.is_file() and not source.is_symlink(), 'Missing local mirror.')
        with tempfile.TemporaryDirectory(dir=state) as tmp:
            path = Path(tmp)/FILE
            # Ordinary read-only access includes committed pages in the WAL.
            # Never use immutable=1 or a plain filesystem copy for a live source.
            with closing(sqlite3.connect(source.as_uri()+'?mode=ro', uri=True)) as db, \
                    closing(sqlite3.connect(path)) as copy:
                db.backup(copy)
                _standalone(copy, now)
            with path.open('rb') as f:
                shutil.copyfileobj(f, stream)


def _receive(state, stream, expected, now):
    with _lock(state):
        require(all(entry.name == 'lock' for entry in state.iterdir()),
                'Destination state already exists. Refusing to replace anything.')
        with tempfile.TemporaryDirectory(dir=state) as tmp:
            path = Path(tmp)/FILE
            with path.open('xb') as f:
                os.fchmod(f.fileno(), 0o600)
                shutil.copyfileobj(stream, f)
            require(digest(path) == expected, 'Transfer checksum mismatch.')
            with closing(sqlite3.connect(path)) as db:
                _standalone(db, now)
                oldest = int(now.timestamp() // 60) - history.RETENTION
                expired = [name for name, through in db.execute('SELECT name,through FROM history_state')
                           if name in history.MINUTES and through < oldest]
                if expired:
                    print('Warning: %d minute series fell behind the 48-hour source window. '
                          'Check gaps after resuming. Keep D1 active.' % len(expired), file=sys.stderr)
            with path.open('rb') as f:
                os.fsync(f.fileno())
            require({e.name for e in state.iterdir()} == {'lock', Path(tmp).name},
                    'Destination changed during verification.')
            # The temporary file shares the target filesystem. A hard link
            # publishes it atomically and cannot replace an existing name.
            os.link(path, state/FILE)
            _sync_dir(state)


def _guard():
    require(os.geteuid() == 0, 'Use sudo for export or restore.')
    for suffix, prop, allowed in (
        ('timer', 'UnitFileState', ('disabled', 'masked')),
        ('timer', 'ActiveState', ('inactive',)),
        ('service', 'ActiveState', ('inactive', 'failed')),
    ):
        value = subprocess.check_output(['/usr/bin/systemctl', 'show', '--value', '-p', prop,
                                         UNIT+'.'+suffix], text=True).strip()
        require(value in allowed, 'Disable and stop the timer and let the mirror service finish first.')


def _run(action, checksum=None, **io):
    # systemd prepares its own private state directory with the correct mapping.
    # The transient unit gets no LoadCredential and cannot reach the network.
    command = ['/usr/bin/systemd-run', '--quiet', '--wait', '--collect', '--pipe',
               '--unit='+UNIT+'-relocate.service', '-p', 'DynamicUser=yes', '-p', 'User='+UNIT,
               '-p', 'StateDirectory='+UNIT, '-p', 'StateDirectoryMode=0700', '-p', 'UMask=0077',
               '-p', 'NoNewPrivileges=yes', '-p', 'PrivateNetwork=yes', '-p', 'ProtectHome=yes',
               '-p', 'ProtectSystem=strict', '/usr/bin/python3', '-I', '-B', str(SCRIPT), action]
    if checksum:
        command.append(checksum)
    subprocess.run(command, check=True, **io)


def _private(path, directory=False):
    item = path.lstat()
    kind = stat.S_ISDIR if directory else stat.S_ISREG
    require(kind(item.st_mode) and item.st_uid == os.geteuid() and item.st_mode & 0o077 == 0
            and (directory or item.st_nlink == 1), 'Expected a private, owner-only transfer directory and files.')


def verify(directory):
    _private(directory, True)
    require({p.name for p in directory.iterdir()} == {FILE, CHECKSUM},
            'Transfer must contain exactly the SQLite copy and its checksum.')
    path, sidecar = directory/FILE, directory/CHECKSUM
    _private(path)
    _private(sidecar)
    value = digest(path)
    require(sidecar.stat().st_size < 128 and sidecar.read_bytes() == f'{value}  {FILE}\n'.encode(),
            'Transfer checksum mismatch.')
    with closing(sqlite3.connect(path.as_uri()+'?mode=ro&immutable=1', uri=True)) as db:
        _check(db, datetime.now(timezone.utc))
        pages = db.execute('PRAGMA page_count').fetchone()[0]
        size = db.execute('PRAGMA page_size').fetchone()[0]
        require(pages*size == path.stat().st_size, 'Transfer is truncated or has extra bytes.')
        require(db.execute('PRAGMA journal_mode').fetchone()[0] == 'delete', 'Copy is not standalone.')
    return value


def export(directory):
    _guard()
    directory.mkdir(mode=0o700)
    path, sidecar = directory/FILE, directory/CHECKSUM
    with path.open('xb') as f:
        os.fchmod(f.fileno(), 0o600)
        _run('_send', stdin=subprocess.DEVNULL, stdout=f)
        f.flush()
        os.fsync(f.fileno())
    with sidecar.open('xb') as f:
        os.fchmod(f.fileno(), 0o600)
        f.write(f'{digest(path)}  {FILE}\n'.encode())
        f.flush()
        os.fsync(f.fileno())
    _sync_dir(directory)
    _sync_dir(directory.parent)
    return verify(directory)


def restore(directory):
    _guard()
    value = verify(directory)
    with (directory/FILE).open('rb') as f:
        _run('_receive', value, stdin=f)
    return value


def main():
    os.umask(0o077)
    if sys.argv[1:2] in (['_send'], ['_receive']):
        require(os.environ.get('STATE_DIRECTORY') == str(STATE) and os.geteuid() != 0,
                'Internal transfer requires systemd managed state.')
        now = datetime.now(timezone.utc)
        if sys.argv[1] == '_send':
            _send(STATE, sys.stdout.buffer, now)
        else:
            _receive(STATE, sys.stdin.buffer, sys.argv[2], now)
        return
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('action', choices=('export', 'verify', 'restore'))
    p.add_argument('directory', type=Path)
    args = p.parse_args()
    value = {'export': export, 'verify': verify, 'restore': restore}[args.action](args.directory.absolute())
    print(args.action, 'OK. Transfer SHA-256', value)
    if args.action == 'restore':
        print('Expired minutes pruned. Keep the old timer off. Only start the destination mirror.')


if __name__ == '__main__':
    try:
        main()
    except (Refused, OSError, sqlite3.Error, subprocess.SubprocessError, ValueError) as exc:
        sys.exit(str(exc) if isinstance(exc, Refused) else 'Relocation failed: '+type(exc).__name__)
