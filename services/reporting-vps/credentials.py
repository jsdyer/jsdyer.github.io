"""Private installation helpers. Do not print key material or put it in Docker metadata."""
import getpass
import os
from pathlib import Path
import re
import stat
import sys
import tempfile
import warnings

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
from apache import PATH, Refused, hostname

CONFIG = Path('/etc/coolcode-reporting')
STATE = Path('/var/lib/coolcode-reporting')
ADMIN = (0, 0)
KEYS = ('visitor', 'robot', 'inbox')
PROMPTS = {
    'visitor': '1/3 Visitor REPORTING_VPS (URL#key, hidden): ',
    'robot': '2/3 RobotWatch REPORTING_VPS (URL#key, hidden): ',
    'inbox': '3/3 VPS inbox (64 lowercase hex characters, hidden): ',
}


def supplied(name, start):
    # Never fall back to echoed input, command-line arguments, or generation.
    with warnings.catch_warnings():
        warnings.simplefilter('error', getpass.GetPassWarning)
        try:
            value = getpass.getpass(PROMPTS[name]).encode('ascii')
        except (UnicodeError, EOFError, getpass.GetPassWarning, KeyboardInterrupt):
            raise Refused('Input cancelled or unavailable. Use a private interactive terminal.') from None
    if not value.startswith(start) or not re.fullmatch(b'[0-9a-f]{64}', value[len(start):]):
        raise Refused(f'Invalid {name} value. Check its format and hostname, then rerun.')
    return value + b'\n'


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
    values = {}
    for name in KEYS:
        path = CONFIG / name
        start = b'' if name == 'inbox' else prefix
        data = key_file(path, *ADMIN, 0o600) if present(path) else supplied(name, start)
        key = data.removesuffix(b'\n').removeprefix(start)
        if not data.startswith(start) or not re.fullmatch(b'[a-f0-9]{64}', key) or key in seen:
            raise Refused(f'Unexpected endpoint, duplicated or invalid value in {path}. Left unchanged.')
        seen.add(key)
        values[name] = data
    # Validate the entire set before persisting any input. Never overwrite
    # stored values when reinstalling, upgrading or resuming after a crash.
    for name, data in values.items():
        key_file(CONFIG / name, *ADMIN, 0o600, data)
    # Container sees only this read-only directory. The root-only parent
    # keeps the host service account away from the mounted copies.
    for name in KEYS:
        key_file(runtime / name, uid, gid, 0o400, values[name])


if __name__ == '__main__':
    if os.geteuid() or len(sys.argv) != 5:
        sys.exit('Use install.sh as root.')
    try:
        provision(sys.argv[1], int(sys.argv[2]), int(sys.argv[3]), existing=sys.argv[4] == 'yes')
    except (Refused, OSError) as error:
        sys.exit(str(error))
