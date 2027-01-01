#!/usr/bin/env python3
"""Publish a small host summary for the local reporting receiver, once as root.

The reporting container needs neither the Docker socket nor host credentials.
Timer activity indicates scheduling only. Backup time is the latest verified
local live archive marker, not confirmation of an off-host copy.
"""
from contextlib import contextmanager
import errno
import json
import os
from pathlib import Path
import pwd
import stat
import subprocess
import sys
import time

DATA = Path('/var/lib/coolcode-reporting')
ARCHIVE = Path('/var/backups/coolcode-reporting')
UNITS = dict(apache='httpd.service', docker='docker.service', watchdog='coolcode-watchdog.timer',
             sources='coolcode-source-checks.timer')
DIR_FLAGS = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW


@contextmanager
def directory(path):
    # Pin every component, including the mount, without following symlinks.
    if not path.is_absolute() or '..' in path.parts:
        raise ValueError('Expected an absolute installation path')
    fd = os.open('/', DIR_FLAGS)
    try:
        for part in path.parts[1:]:
            child = os.open(part, DIR_FLAGS, dir_fd=fd)
            os.close(fd)
            fd = child
        yield fd
    finally:
        os.close(fd)


def active(unit):
    try:
        result = subprocess.run(['/usr/bin/systemctl', 'show', '--no-pager',
                                 '--property=LoadState,ActiveState', unit],
                                env={'LC_ALL': 'C'}, stdin=subprocess.DEVNULL,
                                stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                                text=True, timeout=3, check=True)
        values = dict(line.split('=', 1) for line in result.stdout.splitlines() if '=' in line)
    except (OSError, subprocess.SubprocessError, UnicodeError):
        return None
    if values.get('LoadState') not in ('loaded', 'masked'):
        return None
    state = values.get('ActiveState')
    if state in ('active', 'reloading', 'refreshing'):
        return True
    if state in ('inactive', 'failed', 'activating', 'deactivating', 'maintenance'):
        return False
    return None


def archive_time(root, name):
    fd = os.open(name, DIR_FLAGS, dir_fd=root)
    try:
        info = os.fstat(fd)
        if info.st_uid != os.geteuid() or info.st_mode & 0o077:
            return None
        for item in ('inbox.sqlite', 'reports.sqlite', 'ready.sqlite.checked.json', 'complete'):
            info = os.stat(item, dir_fd=fd, follow_symlinks=False)
            if (not stat.S_ISREG(info.st_mode) or info.st_nlink != 1 or not info.st_size
                    or info.st_uid != os.geteuid() or info.st_mode & 0o077):
                return None
        # maintenance.py publishes this marker only after verifying both files.
        marker = os.open('complete', os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=fd)
        with os.fdopen(marker, 'rb') as f:
            if f.read(4) == b'ok\n':
                return os.fstat(f.fileno()).st_mtime_ns // 1000000
    finally:
        os.close(fd)


def last_backup():
    latest = None
    try:
        with directory(ARCHIVE) as root:
            info = os.fstat(root)
            if info.st_uid != os.geteuid() or info.st_mode & 0o077:
                return None
            for name in os.listdir(root):
                if name.startswith('upgrade-'):
                    try:
                        stamp = archive_time(root, name)
                    except OSError:
                        continue
                    if stamp and (latest is None or stamp > latest):
                        latest = stamp
    except OSError:
        return None
    return latest


def collect():
    services = {key: active(unit) for key, unit in UNITS.items()}
    backup = last_backup()
    ram = {}
    for line in Path('/proc/meminfo').read_text().splitlines():
        key, _, value = line.partition(':')
        if key in ('MemTotal', 'MemAvailable'):
            n, unit = value.split()
            if unit != 'kB':
                raise ValueError('Unexpected memory unit')
            ram[key] = int(n) * 1024
    return dict(at=time.time_ns()//1000000, uptime=int(time.clock_gettime(time.CLOCK_BOOTTIME)),
                load=os.getloadavg()[0], cores=os.cpu_count(), ramTotal=ram['MemTotal'],
                ramFree=ram['MemAvailable'], backup=backup, services=services)


def publish(data):
    account = pwd.getpwnam('coolcode-reporting')
    with directory(DATA) as fd:
        owner = os.fstat(fd)
        if (not owner.st_uid or owner.st_uid != account.pw_uid or owner.st_gid != account.pw_gid
                or stat.S_IMODE(owner.st_mode) != 0o700):
            raise PermissionError('Unexpected reporting state directory')
        item = '.health-' + os.urandom(16).hex()
        out = os.open(item, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600, dir_fd=fd)
        try:
            with os.fdopen(out, 'wb') as f:
                f.write((json.dumps(data, allow_nan=False) + '\n').encode())
                f.flush()
                # Preserve the Docker :Z mount label, including its MCS range.
                try:
                    label = os.getxattr(fd, 'security.selinux')
                except OSError as exc:
                    if exc.errno not in (errno.ENODATA, errno.ENOTSUP):
                        raise
                else:
                    if os.getxattr(f.fileno(), 'security.selinux') != label:
                        os.setxattr(f.fileno(), 'security.selinux', label)
                os.fchown(f.fileno(), owner.st_uid, owner.st_gid)
                os.fsync(f.fileno())
                if not os.path.samestat(os.fstat(f.fileno()), os.stat(item, dir_fd=fd, follow_symlinks=False)):
                    raise PermissionError('Changed temporary file')
                os.replace(item, 'host-health.json', src_dir_fd=fd, dst_dir_fd=fd)
        except BaseException:
            try:
                os.unlink(item, dir_fd=fd)
            except FileNotFoundError:
                pass
            raise
        os.fsync(fd)


if __name__ == '__main__':
    if os.geteuid() or len(sys.argv) != 1:
        sys.exit('Run host_health.py as root without arguments.')
    os.umask(0o077)
    try:
        publish(collect())
    except Exception:
        sys.exit('Could not update the private reporting host summary.')
