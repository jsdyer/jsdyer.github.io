#!/usr/bin/env python3
"""Publish a verified restore point or pull its ciphertext on a separate host."""
import argparse
from datetime import datetime, timezone
import grp
from hashlib import sha256
import io
import json
import os
from pathlib import Path
import re
import stat
import subprocess
import sys
import tarfile
import tempfile

SPOOL = Path('/var/lib/coolcode-export')
PUBLIC_KEY = Path('/etc/coolcode-export/recipient.pem')
HEADER = rb'CC1 ([0-9]{8}T[0-9]{6}Z) ([a-f0-9]{64})\n'
STAMP = '%Y%m%dT%H%M%SZ'


def digest(src, dest=None):
    result = sha256()
    while chunk := src.read(1024 * 1024):
        result.update(chunk)
        if dest is not None:
            dest.write(chunk)
    return result.hexdigest()


def pack(entries, revision, when, recipient, spool, group):
    # Reserve the fixed-length checksum header. Only ciphertext reaches disk.
    prefix = ('CC1 ' + when + ' ').encode('ascii')
    with tempfile.TemporaryDirectory(dir=spool) as tmp:
        stage = Path(tmp) / 'packet'
        with stage.open('x+b') as packet:
            packet.write(prefix + b'0'*64 + b'\n')
            packet.flush()
            cmd = ['openssl', 'cms', '-encrypt', '-stream', '-binary', '-aes-256-gcm',
                   '-outform', 'DER', '-recip', str(recipient), '-keyopt', 'rsa_padding_mode:oaep',
                   '-keyopt', 'rsa_oaep_md:sha256']
            with subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=packet) as proc:
                with proc.stdin, tarfile.open(mode='w|', fileobj=proc.stdin) as archive:
                    info = tarfile.TarInfo('RELEASE')
                    content = (revision + '\n').encode('ascii')
                    info.size = len(content)
                    archive.addfile(info, io.BytesIO(content))
                    for path, name in entries:
                        if not stat.S_ISREG(path.lstat().st_mode):
                            raise ValueError('Unexpected file type')
                        archive.add(path, arcname=name, recursive=False)
                if proc.wait():
                    raise ValueError('Encryption failed. Check the public recipient key.')
            packet.seek(len(prefix) + 65)
            checksum = digest(packet)
            if checksum == sha256().hexdigest():
                raise ValueError('Empty encrypted output')
            packet.seek(len(prefix))
            packet.write(checksum.encode('ascii'))
            packet.flush()
            os.fchown(packet.fileno(), -1, group)
            os.fchmod(packet.fileno(), 0o640)
            os.fsync(packet.fileno())
        os.replace(stage, spool / 'latest')
    print('Published', when, 'SHA256', checksum)


def snapshot_entries(snapshot, c, maintenance):
    c.seed.private(snapshot, directory=True)
    complete = snapshot / 'complete'
    c.ensure(complete.read_bytes() == b'ok\n', 'Incomplete snapshot.')
    # An older maintenance module accepts a two-file snapshot. Check
    # both the selected snapshot and the installed state before publishing.
    ops = ['operations.sqlite', 'operations.sqlite.checked.json']
    includes_ops = any(os.path.lexists(folder / name)
                       for folder in (c.DATA, snapshot) for name in ops)
    if includes_ops:
        c.ensure(all((snapshot / name).is_file() for name in ops),
                 'A complete operations snapshot and receipt are required.')
        for name in ops:
            c.seed.private(snapshot / name)
        c.seed.clean(snapshot / ops[0])
    maintenance.verify(snapshot)
    marker = (snapshot / c.MARKER).read_bytes()
    matches = [p for p in c.ARCHIVE.glob('seed-*.sqlite.checked.json') if p.read_bytes() == marker]
    c.ensure(len(matches) == 1, 'Cannot match the frozen seed to the snapshot.')
    seed = matches[0].with_suffix('').with_suffix('')
    c.ensure(c.checked(seed) == marker, 'Frozen seed verification failed.')
    names = ['complete', c.MARKER, 'reports.sqlite', 'inbox.sqlite']
    if includes_ops:
        names.extend(ops)
    keys = ['inbox', 'visitor', 'robot']
    for key in keys:
        c.ensure((c.CONFIG / key).read_bytes() == (c.CONFIG / 'runtime' / key).read_bytes(),
                 'Credential mismatch.')
    if (snapshot / 'reach.sha256').exists():
        names.append('reach.sha256')
        keys.append('reach')
    entries = [(snapshot / name, 'reporting-snapshot/' + name) for name in names]
    entries += [(p, 'audit/' + p.name) for p in (seed, matches[0])]
    if includes_ops:
        import retire
        receipt = retire.read_marker()
        c.ensure(json.loads((snapshot / retire.MARKER).read_bytes()) == receipt,
                 'The operations snapshot belongs to a different import.')
        # The receipt hashes the immutable import. Never compare it to
        # the live snapshot, which includes changes since activation.
        root = c.ARCHIVE / 'operations'
        baseline = root / receipt['baseline']
        if os.path.lexists(baseline):
            c.seed.private(root, directory=True)
            c.ensure(retire.verify(baseline) == receipt, 'Wrong operations baseline.')
            c.seed.clean(baseline / retire.FILE)
            entries.extend((baseline / name, f'audit/operations/{baseline.name}/{name}')
                           for name in ops)
        else:
            print('Missing frozen operations baseline. Preserve a separate verified audit copy.',
                  file=sys.stderr)
    for name in keys:
        if name != 'reach':
            entries.append((c.CONFIG / name, 'config/' + name))
        entries.append((c.CONFIG / 'runtime' / name, 'config/runtime/' + name))
    when = datetime.fromtimestamp(complete.stat().st_mtime, timezone.utc).strftime(STAMP)
    return entries, when


def publish(snapshot, revision):
    if os.geteuid() or not re.fullmatch('[0-9a-f]{40}', revision):
        raise ValueError('Run as root with the installed reporting release commit.')
    sys.path.insert(0, '/opt/coolcode-reporting')
    import maintenance
    import cutover as c
    group = grp.getgrnam('coolcode-fetch').gr_gid
    info = SPOOL.lstat()
    c.ensure((info.st_uid, info.st_gid, info.st_mode) == (0, group, stat.S_IFDIR | 0o750),
             'Check the export directory.')
    c.seed.private(PUBLIC_KEY)
    c.ensure(snapshot.parent == c.ARCHIVE and snapshot.name.startswith('upgrade-'),
             'Supply a private upgrade snapshot from maintenance.py archive.')
    with c.locked_archive():
        entries, when = snapshot_entries(snapshot, c, maintenance)
        pack(entries, revision, when, PUBLIC_KEY, SPOOL, group)


def pull(command, directory):
    info = directory.lstat()
    if not stat.S_ISDIR(info.st_mode) or info.st_uid != os.geteuid() or info.st_mode & 0o077:
        raise ValueError('Choose a private directory you own with mode 0700.')
    with tempfile.TemporaryDirectory(dir=directory) as tmp:
        stage = Path(tmp) / 'incoming'
        with subprocess.Popen(command, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE) as proc:
            with proc.stdout, stage.open('xb') as out:
                match = re.fullmatch(HEADER, proc.stdout.readline(100))
                if not match:
                    raise ValueError('Missing or invalid export header.')
                stamp, expected = (field.decode('ascii') for field in match.groups())
                datetime.strptime(stamp, STAMP)
                actual = digest(proc.stdout, out)
                out.flush()
                os.fsync(out.fileno())
            if proc.wait() or not stage.stat().st_size or expected != actual:
                raise ValueError('Transfer failed or checksum mismatch.')
        dest = directory / f'reporting-{stamp}-{actual}.tar.cms'
        try:
            os.link(stage, dest)
        except FileExistsError:
            with dest.open('rb') as previous:
                if digest(previous) != actual:
                    raise ValueError('Local copy damaged. Preserve it and pull into a fresh directory.')
            print('Already verified', dest)
        else:
            print('Saved and verified', dest)


if __name__ == '__main__':
    os.umask(0o077)
    parser = argparse.ArgumentParser(description=__doc__)
    actions = parser.add_subparsers(dest='action', required=True)
    export = actions.add_parser('publish')
    export.add_argument('snapshot', type=Path)
    export.add_argument('revision')
    fetch = actions.add_parser('pull')
    fetch.add_argument('ssh_config', type=Path)
    fetch.add_argument('directory', type=Path)
    args = parser.parse_args()
    if args.action == 'publish':
        publish(args.snapshot, args.revision)
    else:
        pull(['ssh', '-F', str(args.ssh_config), '-T', '-oBatchMode=yes',
              '-oStrictHostKeyChecking=yes', '-oClearAllForwardings=yes', 'coolcode-export'], args.directory)
