#!/usr/bin/env python3
"""Optional dedicated Apache host for intake.coolcode.ca. Run before install.sh.

Requires DNS pointing at this server, ports 80/443, an existing Certbot account,
and an HTTPS default vhost. Uses webroot, never the Apache configuration editor.
"""
import argparse
import fcntl
from fnmatch import fnmatchcase
import http.client
import os
from pathlib import Path
import re
import secrets
import ssl
import stat
import subprocess
import sys
import tempfile
import time

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
import apache
from apache import INTAKE, Refused, HTTPD, SYSTEMCTL, ROUTES

ROOT = Path('/var/www/coolcode-intake')
CERT = Path('/etc/letsencrypt/live') / INTAKE
CHALLENGE = ROUTES.parent / 'zzzz-coolcode-intake-http.conf'
HTTPS = ROUTES.parent / 'zzzz-coolcode-intake-https.conf'


def virtualhost(tls):
    settings = f"""
    SSLEngine on
    SSLCertificateFile "{CERT}/fullchain.pem"
    SSLCertificateKeyFile "{CERT}/privkey.pem"
    IncludeOptional "{ROUTES}" """ if tls else ''
    # Own CustomLog prevents inherited common access logs. No request,
    # headers, address or event bodies in these dedicated host logs.
    return f"""# Managed by reporting-vps/tls.py.
<VirtualHost *:{443 if tls else 80}>
    ServerName {INTAKE}
    CustomLog /dev/null "%>s"
    ErrorLog /dev/null
    ProxyPassInherit Off
    DocumentRoot "{ROOT}"
    <Directory "{ROOT}">
        Options None
        AllowOverride None
        Require all granted
    </Directory>{settings}
</VirtualHost>
""".encode('ascii')


def survey():
    raw = subprocess.check_output([HTTPD, '-S'], stderr=subprocess.STDOUT,
                                  text=True, timeout=30, stdin=subprocess.DEVNULL)
    defaults = {}
    root = None
    for line in raw.splitlines():
        main = re.match(r'^Main DocumentRoot: "(/[^"]+)"', line)
        if main:
            root = Path(main.group(1))
        group = re.match(r'^\*:(80|443)\s+(.+)$', line)
        if group:
            port, name = group.groups()
            if name != 'is a NameVirtualHost':
                defaults[port] = name
            else:
                defaults[port] = ''
            continue
        if not line.startswith(' '):
            continue
        default = re.match(r'^\s+default server (.+)$', line)
        if default and defaults and defaults[port] == '':
            defaults[port] = default.group(1)
        alias = re.match(r'^\s+(?:wild )?alias (\S+)', line)
        if alias and fnmatchcase(INTAKE, alias.group(1).lower().rstrip('.')):
            raise Refused('Existing Apache alias already matches the intake host.')
    if not defaults.get('443') or not all(defaults.values()):
        raise Refused('Expected an existing Apache *:443 default virtual host. Check httpd -S.')
    for line in raw.splitlines():
        if re.search(r'\s' + re.escape(INTAKE) + r'\.?\s', line, re.I):
            if not any(f'({path}:' in line for path in (HTTPS, CHALLENGE)):
                raise Refused('Existing Apache virtual host already matches the intake host.')
    return defaults, root


def webroot(directory):
    if directory is None or not directory.is_absolute():
        raise Refused('Cannot determine the HTTP challenge root from httpd -S.')
    for path in (directory, directory / '.well-known', directory / '.well-known/acme-challenge'):
        if not path.exists():
            if path == ROOT or path != directory:
                path.mkdir()
                path.chmod(0o755)
            else:
                raise Refused('Missing main DocumentRoot.')
        info = path.lstat()
        if (not stat.S_ISDIR(info.st_mode) or info.st_uid or info.st_mode & 0o022
                or path.resolve() != path):
            raise Refused(f'Expected root-controlled webroot. Inspect {path}.')
    return path


def verify(directory, tls):
    token = secrets.token_hex(32).encode('ascii')
    with tempfile.NamedTemporaryFile(dir=webroot(directory), prefix='cc-', mode='wb') as tmp:
        tmp.write(token)
        tmp.flush()
        os.fchmod(tmp.fileno(), 0o644)
        target = '/.well-known/acme-challenge/' + Path(tmp.name).name
        for attempt in range(4):
            conn = (http.client.HTTPSConnection(INTAKE, 443, context=ssl.create_default_context(), timeout=8)
                    if tls else http.client.HTTPConnection(INTAKE, 80, timeout=8))
            try:
                conn.request('GET', target, headers={'Cache-Control': 'no-cache'})
                response = conn.getresponse()
                if response.status == 200 and response.read(len(token) + 1) == token:
                    return
            except (OSError, http.client.HTTPException):
                pass
            finally:
                conn.close()
            if attempt < 3:
                time.sleep(1)
    scheme = 'HTTPS' if tls else 'HTTP'
    raise Refused(f'{scheme} challenge failed. Check A/AAAA, proxy mode, redirects, firewall and vhosts.')


def publish(path, data, created, before):
    if path.is_symlink():
        raise Refused(f'Unexpected symlink at {path}.')
    if path.exists():
        if not path.is_file() or path.read_bytes() != data:
            raise Refused(f'{path} already exists and differs. Inspect it before continuing.')
        return
    with tempfile.NamedTemporaryFile(dir=path.parent, prefix='.cc-', mode='wb') as tmp:
        tmp.write(data)
        tmp.flush()
        os.fchmod(tmp.fileno(), 0o644)
        os.fsync(tmp.fileno())
        os.link(tmp.name, path)
        created.append((path, data, os.fstat(tmp.fileno())))
    apache.check_httpd()
    if survey()[0] != before:
        raise Refused('The new virtual host would change a default site.')
    apache.reload_httpd()


def install():
    apache.run(SYSTEMCTL, 'is-active', '--quiet', 'httpd.service')
    apache.check_httpd()
    defaults, main = survey()
    if ROUTES.is_symlink() or (ROUTES.exists() and ROUTES.read_bytes() not in (
            apache.configuration(INTAKE), apache.configuration(INTAKE, poll=False))):
        raise Refused('Review the existing route file before enabling the vhost.')
    webroot(ROOT)
    for directory, permitted in ((ROOT, '.well-known'), (ROOT / '.well-known', 'acme-challenge')):
        if any(path.name != permitted for path in directory.iterdir()):
            raise Refused('Dedicated webroot is occupied. Inspect /var/www/coolcode-intake.')
    created = []
    try:
        if '80' in defaults:
            publish(CHALLENGE, virtualhost(False), created, defaults)
            directory = ROOT
        else:
            # Introducing the first *:80 would silently replace the main host.
            directory = main
        verify(directory, False)
        subprocess.run(['/usr/bin/certbot', 'certonly', '--webroot', '--webroot-path', str(directory),
                        '--cert-name', INTAKE, '--domains', INTAKE, '--non-interactive',
                        '--keep-until-expiring', '--deploy-hook',
                        f'{HTTPD} -t && {SYSTEMCTL} reload httpd.service'],
                       check=True, timeout=240, stdin=subprocess.DEVNULL)
        publish(HTTPS, virtualhost(True), created, defaults)
        verify(ROOT, True)
    except BaseException:
        for path, data, info in reversed(created):
            if not os.path.samestat(path.lstat(), info) or path.read_bytes() != data:
                raise Refused('New file changed while verifying. Review httpd manually.') from None
            path.unlink()
        if created:
            apache.check_httpd()
            apache.reload_httpd()
            print('Removed only the newly created vhosts. Any issued certificate remains with Certbot.')
        raise


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--install', required=True, action='store_true')
    parser.parse_args()
    if os.geteuid():
        parser.error('Run as root.')
    os.umask(0o022)
    try:
        lock = os.open(ROUTES.parent, os.O_RDONLY | os.O_DIRECTORY)
        try:
            info = os.fstat(lock)
            if info.st_uid or info.st_mode & 0o022:
                raise Refused('Expected a root-controlled Apache configuration directory.')
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            install()
        finally:
            os.close(lock)
        print(f'Verified https://{INTAKE}. Check systemctl status certbot-renew.timer after installation.')
    except (OSError, subprocess.SubprocessError, Refused) as error:
        sys.exit(str(error))


if __name__ == '__main__':
    main()
