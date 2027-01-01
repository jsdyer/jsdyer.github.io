"""Private installation helpers. Do not print key material or put it in Docker metadata."""
import os
from pathlib import Path
import re
import secrets
import stat
import sys
import tempfile

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
from apache import PATH, Refused, hostname

CONFIG = Path('/etc/coolcode-reporting')
STATE = Path('/var/lib/coolcode-reporting')
ADMIN = (0, 0)
KEYS = ('visitor', 'robot', 'inbox')


def private_dir(directory, uid, gid):
    if not directory.is_symlink() and not directory.exists():
        directory.mkdir(mode=0o700)
        os.chown(directory, uid, gid)
    info = directory.lstat()
    if (not stat.S_ISDIR(info.st_mode) or info.st_uid != uid or info.st_gid != gid
            or stat.S_IMODE(info.st_mode) != 0o700):
        raise Refused(f'Check {directory} ownership, directory type and mode 0700.')


def present(path):
    return path.exists() or path.is_symlink()


def key_file(path, uid, gid, mode, value=None):
    if not present(path) and value is not None:
        with tempfile.NamedTemporaryFile(dir=path.parent, mode='wb') as tmp:
            tmp.write(value)
            tmp.flush()
            os.fchown(tmp.fileno(), uid, gid)
            os.fchmod(tmp.fileno(), mode)
            os.fsync(tmp.fileno())
            os.link(tmp.name, path)
    info = path.lstat()
    if (not stat.S_ISREG(info.st_mode) or info.st_uid != uid or info.st_gid != gid
            or stat.S_IMODE(info.st_mode) != mode or info.st_nlink != 1 or info.st_size > 512):
        raise Refused(f'Unexpected permissions or file type for {path}.')
    data = path.read_bytes()
    if value is not None and data != value:
        raise Refused(f'Inconsistent key in {path}. Restore the original credentials.')
    return data


def provision(host, uid, gid, *, existing=False):
    prefix = f'https://{hostname(host)}{PATH}#'.encode('ascii')
    runtime = CONFIG / 'runtime'
    private_dir(CONFIG, *ADMIN)
    private_dir(STATE, uid, gid)
    private_dir(runtime, uid, gid)
    complete = all(present(CONFIG / name) for name in KEYS)
    if not complete and (existing or any(STATE.iterdir()) or any(runtime.iterdir())):
        raise Refused('Existing deployment without complete keys. Restore /etc/coolcode-reporting first.')
    seen = set()
    for name in KEYS:
        path = CONFIG / name
        start = b'' if name == 'inbox' else prefix
        new = None if present(path) else start + secrets.token_hex(32).encode() + b'\n'
        data = key_file(path, *ADMIN, 0o600, new)
        key = data.removesuffix(b'\n').removeprefix(start)
        if not data.startswith(start) or not re.fullmatch(b'[a-f0-9]{64}', key) or key in seen:
            raise Refused(f'Unexpected endpoint, duplicated or invalid value in {path}. Left unchanged.')
        seen.add(key)
    # Container sees only this read-only directory. The root-only parent
    # keeps the host service account away from the mounted copies.
    for name in KEYS:
        key_file(runtime / name, uid, gid, 0o400, (CONFIG / name).read_bytes())


if __name__ == '__main__':
    if os.geteuid() or len(sys.argv) != 5:
        sys.exit('Use install.sh as root.')
    try:
        provision(sys.argv[1], int(sys.argv[2]), int(sys.argv[3]), existing=sys.argv[4] == 'yes')
    except (Refused, OSError) as error:
        sys.exit(str(error))
