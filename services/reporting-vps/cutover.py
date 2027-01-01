#!/usr/bin/env python3
"""Promote one verified reporting seed while live deliveries wait in the VPS inbox.

Run finish only after switching all traffic writers and maintenance off D1.
The signed probes test the VPS route. They cannot prove that every Worker
deployment has changed. No command here switches event routing back to D1.
"""
import argparse
from contextlib import closing, contextmanager
import errno
import fcntl
import hashlib
import hmac
import json
import os
from pathlib import Path
import re
import sqlite3
import stat
import subprocess
import sys
import time
from urllib.error import HTTPError
from urllib.request import Request, ProxyHandler, build_opener
import uuid

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
import seed
from seed import ensure, Refused

CONFIG = Path('/etc/coolcode-reporting')
DATA = Path('/var/lib/coolcode-reporting')
ARCHIVE = Path('/var/backups/coolcode-reporting')
READY = 'ready.sqlite'
MARKER = READY + '.checked.json'
MIRROR = 'coolcode-analytics'
FIELDS = ('firstDelivery', 'lastDelivery', 'applied', 'pending', 'duplicates', 'seedRaw', 'raw')
USER_AGENT = 'CoolCodeReporting/1.0 (+https://coolcode.ca/)'


def open_probe(opener, request, stage):
    """Identify the operator client. Report failure location without private request or response data."""
    request.add_header('User-Agent', USER_AGENT)
    request.add_header('Accept', 'application/json')
    request.add_header('Cache-Control', 'no-cache')
    try:
        return opener.open(request, timeout=15)
    except HTTPError as error:
        with error:
            ray = (error.headers or {}).get('CF-Ray', '')
            trace = ' (Cloudflare Ray ' + ray + ')' if re.fullmatch(r'[a-fA-F0-9]{12,32}(?:-[A-Z]{3})?', ray) else ''
            raise Refused(f'{stage} returned HTTP {error.code}{trace}. Check the proxy and receiver. '
                          'Keep routing and keys unchanged.') from None


def millis():
    return time.time_ns() // 1_000_000


def state():
    info = DATA.lstat()
    ensure(stat.S_ISDIR(info.st_mode) and not info.st_mode & 0o077,
           'Expected a private reporting state directory.')
    return info


def status():
    info = state()
    with os.fdopen(os.open(DATA / 'status.json', os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK), 'rb') as f:
        st = os.fstat(f.fileno())
        ensure(stat.S_ISREG(st.st_mode) and st.st_uid == info.st_uid and st.st_size <= 16384,
               'Unexpected reporting status file.')
        data = json.loads(f.read(16385))
    ensure(data['phase'] in ('capture', 'replaying', 'live'), 'Unknown reporting phase.')
    for field in FIELDS:
        if field in ('seedRaw', 'raw') and data[field] is None and data['phase'] != 'live':
            continue
        ensure(type(data[field]) is int and data[field] >= 0, 'Invalid reporting status.')
    ensure(data['error'] is None or isinstance(data['error'], str), 'Invalid error status.')
    return data


def show(data):
    print('Phase', data['phase'], ' '.join(f'{k}={data[k]}' for k in FIELDS),
          'error=' + ('none' if data['error'] is None else 'present. Inspect the service locally.'),
          flush=True)
    if data.get('updated'):
        print('Status age in seconds', max(0, (millis()-data['updated'])//1000),
              'lastReviewUtcMs', data.get('lastReview', 0), 'reviewError', data.get('reviewError', False))


def healthy():
    data = status()
    ensure(data['error'] is None, 'Receiver reports an error. Inspect the service locally.')
    return data


def probe():
    targets = []
    for role in ('visitor', 'robot'):
        path = CONFIG / role
        seed.private(path)
        url, _, key = path.read_text(encoding='ascii').strip().partition('#')
        ensure(re.fullmatch(r'https://[A-Za-z0-9.-]+/coolcode-intake/v1', url)
               and re.fullmatch('[0-9a-fA-F]{64}', key), 'Check the private ' + role + ' configuration.')
        targets.append((url, key))
    ensure(targets[0][0] == targets[1][0] and targets[0][1] != targets[1][1],
           'Use one intake URL and two distinct keys.')
    opener = build_opener(ProxyHandler({}), seed.mirror.NoRedirect())
    with open_probe(opener, Request(targets[0][0]), 'Receiver health GET') as response:
        ensure(response.status == 200, 'Receiver health check failed.')
        health = json.loads(response.read(1025))
        ensure(health == {'service': 'coolcode-reporting', 'version': 1}
               and type(health['version']) is int, 'Unexpected receiver health response.')
    for role, (url, key) in zip(('Visitor', 'RobotWatch'), targets):
        body = json.dumps(dict(v=1, op='probe', id=str(uuid.uuid4())), separators=(',', ':')).encode()
        for duplicate in (False, True):
            stamp = str(millis())
            signature = hmac.digest(key.encode('ascii'), stamp.encode() + b'\n' + body, 'sha256').hex()
            req = Request(url, data=body, headers={'Content-Type': 'application/json',
                          'X-CC-Time': stamp, 'X-CC-Signature': signature})
            with open_probe(opener, req, role + (' repeat POST' if duplicate else ' first POST')) as response:
                ensure(response.status == 200, 'HTTPS receiver probe failed.')
                raw = response.read(16385)
            ensure(len(raw) <= 16384, 'Oversized receiver response.')
            answer = json.loads(raw)
            ensure(answer.get('ok') is True and answer.get('duplicate') is duplicate,
                   'Signed probe failed acceptance or deduplication.')
    healthy()
    print('Visitor and RobotWatch probes passed. Both retries were deduplicated.', flush=True)


def capture(first=None):
    data = healthy()
    ensure(data['phase'] == 'capture' and data['pending'] > 0 and 0 < data['firstDelivery'] <= millis(),
           'Need capture with a real queued delivery. Check status and the Worker route.')
    ensure(first is None or first == data['firstDelivery'], 'The recording boundary changed. Check the inbox.')
    return data['firstDelivery']


def drain(first):
    deadline = time.monotonic() + 180
    while (remaining := first + 150000 - millis()) > 0:
        ensure(time.monotonic() < deadline, 'Clock changed during drain. Check time before retrying.')
        time.sleep(min(remaining / 1000, 3))
        capture(first)


def systemctl(*args):
    return subprocess.run(['/usr/bin/systemctl', *args], check=True, text=True, timeout=30,
                          stdout=subprocess.PIPE, stderr=subprocess.PIPE).stdout.strip()


def stop_mirror():
    timer = MIRROR + '.timer'
    systemctl('disable', '--now', timer)
    ensure(systemctl('show', '-p', 'ActiveState', '--value', timer) == 'inactive' and
           systemctl('show', '-p', 'UnitFileState', '--value', timer) == 'disabled',
           'Mirror timer is still enabled or running.')
    deadline = time.monotonic() + 780
    while True:
        current = systemctl('show', '-p', 'ActiveState', '--value', MIRROR + '.service')
        if current in ('inactive', 'failed'):
            return
        ensure(current in ('active', 'activating', 'deactivating') and time.monotonic() < deadline,
               'Could not confirm mirror completion.')
        time.sleep(3)


def reader():
    seed.private(seed.CONFIG)
    return seed.mirror.reader(json.loads(seed.CONFIG.read_text()))


@contextmanager
def locked_archive(create=False):
    if create:
        ARCHIVE.mkdir(mode=0o700, parents=True, exist_ok=True)
    seed.private(ARCHIVE, directory=True)
    fd = os.open(ARCHIVE, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        yield
    finally:
        os.close(fd)


def publish(directory, name, content):
    """Atomic create without clobbering an existing file, even a dangling link."""
    item = '.tmp-' + uuid.uuid4().hex
    fd = os.open(directory, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        owner = os.fstat(fd)
        out = os.open(item, os.O_CREAT | os.O_EXCL | os.O_WRONLY | os.O_NOFOLLOW, 0o600, dir_fd=fd)
        try:
            with os.fdopen(out, 'wb') as f:
                f.write(content)
                f.flush()
                os.fchown(f.fileno(), owner.st_uid, owner.st_gid)
                # Docker :Z labels the bind mount for this specific container.
                # A host-created file must be readable under the same policy.
                try:
                    label = os.getxattr(fd, 'security.selinux')
                except OSError as error:
                    if error.errno not in (errno.ENODATA, errno.ENOTSUP):
                        raise
                else:
                    if os.getxattr(f.fileno(), 'security.selinux') != label:
                        os.setxattr(f.fileno(), 'security.selinux', label)
                os.fsync(f.fileno())
            os.link(item, name, src_dir_fd=fd, dst_dir_fd=fd, follow_symlinks=False)
        finally:
            os.unlink(item, dir_fd=fd)
        os.fsync(fd)
    finally:
        os.close(fd)


def checked(path):
    seed.private(path)
    seed.clean(path)
    receipt = Path(str(path) + '.checked.json')
    seed.private(receipt)
    contents = receipt.read_bytes()
    meta = json.loads(contents)
    ensure(meta['version'] == 1 and meta['verified'] is True and meta['tables'] == len(seed.TABLES)
           and meta['sha256'] == seed.digest(path), 'Frozen seed receipt or checksum failed.')
    return contents


def staged_digest():
    """Recognize only the interrupted step between publishing the two files."""
    for filename in (MARKER, 'reports.sqlite'):
        ensure(not os.path.lexists(DATA / filename),
               'Reporting files already exist. Inspect status. No files will be overwritten.')
        seed.clean(DATA / filename)
    path = DATA / READY
    seed.clean(path)
    if not os.path.lexists(path):
        return None
    info = path.lstat()
    ensure(stat.S_ISREG(info.st_mode) and info.st_uid == state().st_uid and info.st_nlink == 1
           and stat.S_IMODE(info.st_mode) == 0o600, 'Unexpected reporting files already exist.')
    with os.fdopen(os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK), 'rb') as f:
        ensure(os.path.samestat(info, os.fstat(f.fileno())), 'Staged seed changed.')
        sha = hashlib.sha256()
        for block in iter(lambda: f.read(1048576), b''):
            sha.update(block)
    return sha.hexdigest()


def archived_copy(digest):
    for receipt in sorted(ARCHIVE.glob('seed-*.sqlite.checked.json')):
        seed.private(receipt)
        if json.loads(receipt.read_text())['sha256'] == digest:
            path = Path(str(receipt).removesuffix('.checked.json'))
            checked(path)
            return path
    raise Refused('No verified archive matches the staged seed. No files will be overwritten.')


def compare(path, request, *, audit=False):
    # Never update the archived receipt, even if the source has drifted.
    receipt = checked(path)
    query = seed.Reader(request)
    with closing(sqlite3.connect(path.as_uri() + '?mode=ro&immutable=1', uri=True)) as db:
        seed.transfer(db, query, True, audit=audit)
    ensure(checked(path) == receipt, 'Frozen seed changed during comparison.')
    return query.reads


def finish():
    with locked_archive(create=True):
        first = capture()
        staged = staged_digest()
        path = archived_copy(staged) if staged else None
        probe()
        print('Waiting for the 150-second drain from the first delivery.', flush=True)
        drain(first)
        capture(first)
        request = reader()
        stop_mirror()
        capture(first)
        if path is None:
            print('Mirror timer disabled. Copying then independently checking D1.', flush=True)
            path = ARCHIVE / ('seed-' + uuid.uuid4().hex + '.sqlite')
            reads = seed.publish(path, request)
            reads += seed.publish(path, request, True)
        else:
            print('Resuming interrupted release. Rechecking the frozen seed against D1.', flush=True)
            reads = compare(path, request)
        receipt = checked(path)
        print(f'Verified {path}. D1 rows read {reads:,}. Writes 0.', flush=True)
        probe()
        capture(first)
        if not staged:
            # The frozen seed and receipt remain root-only.
            ensure(staged_digest() is None, 'A staged seed already exists.')
            publish(DATA, READY, path.read_bytes())
        ensure(staged_digest() == json.loads(receipt)['sha256'], 'Staged seed changed during verification.')
        capture(first)
        publish(DATA, MARKER, receipt)
        print('Verified seed released. Waiting for the queue to drain.', flush=True)
        deadline = time.monotonic() + 600
        while True:
            data = healthy()
            ensure(data['firstDelivery'] == first, 'The reporting boundary changed during replay.')
            if data['phase'] == 'live' and data['pending'] == 0:
                show(data)
                return
            ensure(time.monotonic() < deadline, 'Replay still pending. Check status. Keep routing to the VPS.')
            time.sleep(2)


def audit():
    """Compare D1 to the archived seed, never to the changing live database."""
    with locked_archive():
        data = healthy()
        ensure(data['phase'] == 'live', 'Wait for live before auditing.')
        with os.fdopen(os.open(DATA / MARKER, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK), 'rb') as f:
            ensure(stat.S_ISREG(os.fstat(f.fileno()).st_mode), 'Invalid release marker.')
            marker = f.read(4096)
        paths = [p for p in ARCHIVE.glob('seed-*.sqlite.checked.json') if p.read_bytes() == marker]
        ensure(len(paths) == 1, 'Cannot identify the original frozen seed from the release marker.')
        path = Path(str(paths[0]).removesuffix('.checked.json'))
        ensure(checked(path) == marker, 'The published marker differs from the archive.')
        reads = compare(path, reader(), audit=True)
        print(f'D1 matches {path} for {len(seed.TABLES) - len(seed.AUDIT_SNAPSHOTS)} frozen tables. '
              f'{len(seed.AUDIT_SNAPSHOTS)} mutable snapshots excluded. Rows read {reads:,}. Writes 0.')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=('probe', 'status', 'finish', 'audit'))
    args = parser.parse_args()
    ensure(os.geteuid() == 0, 'Run as root.')
    os.umask(0o077)
    if args.action == 'status':
        show(status())
    else:
        {'probe': probe, 'finish': finish, 'audit': audit}[args.action]()


if __name__ == '__main__':
    try:
        main()
    except Refused as exc:
        sys.exit(str(exc))
    except Exception as exc:
        # Never print service responses, SQL, request headers or credential details.
        sys.exit(f'Command failed ({type(exc).__name__}). Inspect status before retrying. '
                 'No automatic routing reversal.')
