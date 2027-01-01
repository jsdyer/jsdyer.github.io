#!/usr/bin/env python3
"""Sample the local CoolCode reporting container twice without opening SQLite."""
import argparse
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import re
import shutil
import stat
import subprocess
import time

ROOT = Path('/var/lib/coolcode-reporting')
FILES = ('reports.sqlite', 'reports.sqlite-wal', 'inbox.sqlite', 'inbox.sqlite-wal')
UNKNOWN = 'unavailable'


def number(n):
    return n if type(n) is int and n >= 0 else None


def status(path, now_ms):
    """Return only allowlisted, typed fields. Never print an error payload."""
    try:
        with os.fdopen(os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK), 'rb') as stream:
            info = os.fstat(stream.fileno())
            if not stat.S_ISREG(info.st_mode) or info.st_size > 131072:
                return {}
            data = json.loads(stream.read(131073))
        if not isinstance(data, dict):
            return {}
        updated = number(data.get('updated'))
        return dict(phase=data.get('phase') if data.get('phase') in ('capture', 'replaying', 'live') else None,
                    pending=number(data.get('pending')), applied=number(data.get('applied')),
                    age=(now_ms - updated) / 1000 if updated else None,
                    error=data['error'] is not None if 'error' in data else None,
                    review=data.get('reviewError') if type(data.get('reviewError')) is bool else None)
    except (OSError, ValueError, RecursionError):
        return {}


def container(proc, groups):
    """Pin the Docker CLI to the local socket. Ignore remote Docker contexts."""
    result = subprocess.run(['/usr/bin/docker', '--host', 'unix:///var/run/docker.sock',
                             'container', 'inspect', '--format', '{{.State.Pid}} {{.Id}}',
                             'coolcode-reporting'], env={'PATH': '/usr/bin:/bin'}, check=True,
                            timeout=4, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                            stderr=subprocess.DEVNULL, text=True)
    pid, identifier = result.stdout.split()
    if not re.fullmatch(r'[1-9][0-9]*', pid) or not re.fullmatch(r'[a-f0-9]{64}', identifier):
        raise ValueError()
    for line in (proc / pid / 'cgroup').read_text().splitlines():
        if line.startswith('0::/'):
            suffix = Path(line[4:])
            if (suffix.is_absolute() or '..' in suffix.parts or
                    suffix.name not in (identifier, 'docker-' + identifier + '.scope')):
                raise ValueError()
            path = groups / suffix
            return path, (identifier, pid, path.stat().st_ino)
    raise ValueError()


def read_stat(path):
    try:
        return path.read_text().splitlines()
    except (OSError, ValueError):
        return []


def field(lines, name, separator=' '):
    for line in lines:
        left, _, right = line.partition(separator)
        if left == name and right.isdecimal():
            return int(right)
    return None


def stalled(path):
    for line in read_stat(path):
        if line.startswith('some '):
            return field(line.split(), 'total', '=')
    return None


def written(lines):
    """An empty or incomplete controller report cannot establish zero I/O."""
    values = {}
    for line in lines:
        parts = line.split()
        if not parts or not re.fullmatch(r'\d+:\d+', parts[0]) or parts[0] in values:
            return None
        value = field(parts[1:], 'wbytes', '=')
        if value is None:
            return None
        values[parts[0]] = value
    return values or None


def sample(root=ROOT, proc=Path('/proc'), groups=Path('/sys/fs/cgroup')):
    data = {}
    try:
        path, data['identity'] = container(proc, groups)
        cpu = read_stat(path / 'cpu.stat')
        data.update(cpu=field(cpu, 'usage_usec'), writes=written(read_stat(path / 'io.stat')),
                    cpuWait=stalled(path / 'cpu.pressure'), ioWait=stalled(path / 'io.pressure'))
    except (OSError, ValueError, subprocess.SubprocessError):
        pass
    data['time'] = time.monotonic()
    data['at'] = time.time_ns() // 1_000_000
    data['status'] = {}
    try:
        if not stat.S_ISDIR(root.lstat().st_mode):
            return data
    except OSError:
        return data
    data['status'] = status(root / 'status.json', data['at'])
    try:
        data['free'] = shutil.disk_usage(root).free
    except OSError:
        pass
    for name in FILES:
        try:
            info = (root / name).lstat()
            if stat.S_ISREG(info.st_mode):
                data[name] = info.st_size
        except OSError:
            pass
    return data


def rates(start, end):
    seconds = end['time'] - start['time']
    if seconds <= 0 or not start.get('identity') or start['identity'] != end.get('identity'):
        return {}
    result = {}
    for label in ('cpu', 'cpuWait', 'ioWait'):
        a, b = start.get(label), end.get(label)
        if a is not None and b is not None and b >= a:
            result[label] = 100 * (b - a) / (seconds * 1_000_000)
    a, b = start.get('writes'), end.get('writes')
    if a and b and a.keys() == b.keys() and all(b[k] >= a[k] for k in a):
        result['writes'] = sum(b[k] - a[k] for k in a)
    return result


def report(start, end):
    seconds = end['time'] - start['time']
    stats = rates(start, end)
    def percent(key):
        return f'{stats[key]:.2f}%' if key in stats else UNKNOWN
    def size(value, unit):
        return f'{value / unit:,.3f}' if value is not None else UNKNOWN
    stamp = datetime.fromtimestamp(end['at'] / 1000, timezone.utc).strftime('%Y-%m-%d %H:%M:%S UTC')
    print(f'Reporting · {seconds:.2f} s ending {stamp}')
    print('Container CPU', percent('cpu'), '(100% = one logical CPU)')
    print('Container time with work waiting for CPU', percent('cpuWait'), '· I/O', percent('ioWait'))
    if 'writes' in stats:
        print(f"Kernel writes charged to container {stats['writes']:,} bytes · "
              f"{stats['writes'] / seconds / 1024:,.2f} KiB/s")
    else:
        print('Kernel writes charged to container', UNKNOWN)
    if not stats:
        print('Check local Docker access, cgroup v2 support or container replacement.')
    for name in ('free', *FILES):
        label = 'Filesystem free' if name == 'free' else name
        scale, unit = (2**30, 'GiB') if name == 'free' else (2**20, 'MiB')
        a, b = start.get(name), end.get(name)
        delta = f'{b - a:+,} bytes' if a is not None and b is not None else UNKNOWN
        print(f'{label:20} {size(a, scale)} → {size(b, scale)} {unit} · change {delta}')
    for label, reading in [('Start', start), ('End', end)]:
        row = reading['status']
        def value(key):
            return row[key] if row.get(key) is not None else UNKNOWN
        age = row.get('age')
        heartbeat = UNKNOWN if age is None else f'{age:.1f}s' + (' (check clock or heartbeat)' if age < -5 or age > 30 else '')
        print(label, value('phase'), '· heartbeat age', heartbeat, '· queue pending', value('pending'),
              '· applied', value('applied'), '· receiver error', value('error'), '· review error', value('review'))
    print('File sizes can stay flat during writes. These readings cannot measure SQLite lock waits or physical SSD wear.')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--seconds', type=int, default=10, help='Seconds between snapshots (default 10)')
    args = parser.parse_args()
    if args.seconds < 1:
        parser.error('Choose a positive interval in seconds.')
    start = sample()
    time.sleep(args.seconds)
    report(start, sample())


if __name__ == '__main__':
    main()
