#!/usr/bin/env python3
"""Install the active TOOL_REACH_KEY once, after a matching signed proof.

This command enables local processing only. It never changes the browser URL.
"""
import errno
import getpass
import hashlib
import hmac
import os
from pathlib import Path
import re
import stat
import sys
import tempfile
import warnings

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
import cutover
from cutover import CONFIG, DATA, Refused, ensure


def proof():
    ensure(cutover.healthy()['phase'] == 'live', 'Wait for live reporting before enabling direct intake.')
    path = DATA / 'reach.sha256'
    ensure(path.exists(), 'Waiting for a signed Worker key fingerprint.')
    with os.fdopen(os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK), 'rb') as file:
        info = os.fstat(file.fileno())
        ensure(stat.S_ISREG(info.st_mode) and info.st_uid == cutover.state().st_uid and info.st_size <= 65,
               'Unexpected Worker fingerprint file.')
        digest = file.read(66).removesuffix(b'\n')
    ensure(re.fullmatch(b'[a-f0-9]{64}', digest), 'Invalid Worker fingerprint.')
    return digest


def install():
    runtime = CONFIG / 'runtime'
    target = runtime / 'reach'
    ensure(not target.is_symlink() and not target.exists(), 'Direct key already exists. No changes made.')
    reference = runtime / 'visitor'
    owner = reference.lstat()
    ensure(stat.S_ISREG(owner.st_mode) and stat.S_IMODE(owner.st_mode) == 0o400
           and stat.S_ISDIR(runtime.lstat().st_mode) and stat.S_ISDIR(CONFIG.lstat().st_mode)
           and (owner.st_uid, owner.st_gid) == (runtime.stat().st_uid, runtime.stat().st_gid),
           'Unexpected runtime configuration. Check ownership and permissions.')
    expected = proof()
    # Fail closed on noninteractive terminals rather than falling back to echoed input.
    with warnings.catch_warnings():
        warnings.simplefilter('error', getpass.GetPassWarning)
        value = getpass.getpass('Current TOOL_REACH_KEY (hidden): ').encode('utf-8')
    ensure(value and value == value.strip() and hmac.compare_digest(hashlib.sha256(value).hexdigest().encode(), expected),
           'Value differs from the last signed fingerprint. Check the saved value and the next quarter-hour review.')
    for name in ('visitor', 'robot', 'inbox'):
        other = (CONFIG / name).read_bytes().rstrip(b'\n').split(b'#')[-1]
        ensure(not hmac.compare_digest(value, other), 'The reach key must be independent of all three reporting keys.')
    with tempfile.NamedTemporaryFile(dir=runtime, mode='wb') as file:
        file.write(value)
        file.flush()
        os.fchown(file.fileno(), owner.st_uid, owner.st_gid)
        os.fchmod(file.fileno(), 0o400)
        # Docker already applied :Z. Match the running container's SELinux
        # label so a restart and a policy change are both unnecessary.
        try:
            label = os.getxattr(reference, 'security.selinux')
        except OSError as error:
            if error.errno not in (errno.ENODATA, errno.ENOTSUP):
                raise
        else:
            if os.getxattr(file.fileno(), 'security.selinux') != label:
                os.setxattr(file.fileno(), 'security.selinux', label)
        os.fsync(file.fileno())
        ensure(proof() == expected, 'Worker fingerprint changed. Recheck the deployment.')
        os.link(file.name, target)


if __name__ == '__main__':
    if os.geteuid() or len(sys.argv) != 1:
        sys.exit('Run python3 -I /opt/coolcode-reporting/direct.py as root, with no arguments.')
    try:
        install()
    except (OSError, Refused, EOFError, getpass.GetPassWarning) as error:
        sys.exit(str(error))
    print('Direct key installed. Browser destinations are unchanged.')
