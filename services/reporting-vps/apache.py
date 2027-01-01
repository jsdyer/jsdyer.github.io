#!/usr/bin/env python3
"""Install HTTPS reverse-proxy routes on an existing AlmaLinux httpd host.

Run as root with python3 -I apache.py --install [--host fully.qualified.name].
The reporting server must already answer on loopback. No credentials are used.
A public health probe must pass normal certificate and hostname verification.
"""
import argparse
import fcntl
import http.client
import json
import os
from pathlib import Path
import re
import socket
import ssl
import stat
import subprocess
import tempfile
import time

INTAKE = 'intake.coolcode.ca'
ROUTES = Path('/etc/httpd/conf.d/coolcode-intake.routes')
DROP = Path('/etc/httpd/conf.d/zz-coolcode-intake.conf')
PATH = '/coolcode-intake/v1'
PORT = 18761
HEALTH = {'service': 'coolcode-reporting', 'version': 1}
HTTPD = '/usr/sbin/httpd'
SYSTEMCTL = '/usr/bin/systemctl'


class Refused(RuntimeError):
    pass


def hostname(name):
    name = name.lower()
    labels = name.split('.')
    if (len(name) > 253 or len(labels) < 2 or labels[-1].isdigit()
            or any(not re.fullmatch(r'[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?', label)
                   for label in labels)):
        raise Refused('Supply the existing HTTPS virtual host DNS name with --host.')
    return name


def route(host, path, methods, limit, public=False):
    # ProxyPassMatch without a backreference appends the matched path. Adding
    # PATH to the upstream URL too would proxy a doubled, nonexistent path.
    # Check the raw request line as well, before accepting a normalized alias.
    authentication = "" if public else """
        Require expr "%{REQUEST_METHOD} == 'GET' || (req('X-CC-Time') != '' && req('X-CC-Signature') != '')" """
    # A client may also submit X-CC-Peer. Replace it with the actual connection
    # address, unaffected by mod_remoteip. Only the Node allowlist is trusted.
    forwarded = """
    RequestHeader unset X-CC-Time
    RequestHeader unset X-CC-Signature
    RequestHeader unset X-CC-Peer
    RequestHeader set X-CC-Peer "expr=%{CONN_REMOTE_ADDR}" """ if public else """
    RequestHeader unset X-CC-Peer
    RequestHeader unset CF-Connecting-IP"""
    cache = '' if path == '/total' else '\n    Header always set Cache-Control "no-store"'
    options = "" if public else " connectiontimeout=3 timeout=30 retry=0"
    return f"""
<LocationMatch "^{path}$">
    <RequireAll>
        Require expr "%{{HTTPS}} == 'on' && %{{SERVER_PORT}} == '443'"
        Require expr "tolower(req('Host')) in {{ '{host}', '{host}:443' }} && tolower(ssl('SSL_TLS_SNI')) == '{host}'"
        Require expr "%{{THE_REQUEST}} =~ m#^({methods}) {path} HTTP/[0-9.]+$#"{authentication}
    </RequireAll>
    LimitRequestBody {limit}
    ProxyAddHeaders Off
    ProxyPreserveHost Off
    RequestHeader unset Authorization
    RequestHeader unset Proxy-Authorization
    RequestHeader unset Cookie
    RequestHeader unset X-API-Key
    RequestHeader unset X-Auth-Token
    RequestHeader unset X-Auth-Key
    RequestHeader unset X-Forwarded-User
    RequestHeader unset X-Forwarded-For
    RequestHeader unset X-Real-IP
    RequestHeader unset Forwarded
    RequestHeader unset CF-Access-Client-Id
    RequestHeader unset CF-Access-Client-Secret
    RequestHeader unset CF-Access-Jwt-Assertion
    RequestHeader unset CF-Access-Authenticated-User-Email
    RequestHeader unset Upgrade{forwarded}{cache}
    ProxyPassMatch http://127.0.0.1:{PORT}{options}
</LocationMatch>
"""


def configuration(host, *, poll=True):
    host = hostname(host)
    data = '# CoolCode direct reporting. Managed by reporting-vps/apache.py.'
    data += route(host, PATH, 'GET|POST', 1048576)
    if host == INTAKE:
        # This file is included only inside the dedicated TLS virtual host.
        data += route(host, '/event', 'POST|OPTIONS', 1024, public=True)
        data += route(host, '/total', 'GET|OPTIONS', 1024, public=True)
        if poll:
            data += route(host, '/poll', 'GET|OPTIONS', 1024, public=True)
    return data.encode('ascii')


def probe(host=None, *, vacant=False):
    # http.client ignores proxy environment variables and never follows Location.
    client = (http.client.HTTPSConnection(host, 443, timeout=7, context=ssl.create_default_context())
              if host else http.client.HTTPConnection('127.0.0.1', PORT, timeout=4))
    where = 'HTTPS' if host else 'Loopback'
    try:
        client.request('GET', PATH, headers={'Cache-Control': 'no-cache', 'Accept': 'application/json',
                                             'User-Agent': 'CoolCodeReporting/1.0 (+https://coolcode.ca/)'})
        response = client.getresponse()
        if vacant:
            if response.status not in (404, 410):
                raise Refused(f'Existing HTTPS path returned {response.status}. Check vhost routing before installation.')
            return
        if response.status != 200 or response.headers.get_content_type() != 'application/json':
            raise Refused(f'{where} health check failed with HTTP {response.status}.')
        data = response.read(1025)
        if len(data) > 1024:
            raise Refused(f'{where} health check returned an oversized response.')
        value = json.loads(data)
        if value != HEALTH or type(value['version']) is not int:
            raise Refused(f'{where} health response did not match the reporting server.')
    except (OSError, ValueError, http.client.HTTPException) as error:
        raise Refused(f'{where} probe failed ({type(error).__name__}). Check reachability and certificates.') from None
    finally:
        client.close()


def run(*args):
    subprocess.run(args, check=True, timeout=45, stdin=subprocess.DEVNULL)


def check_httpd():
    run(HTTPD, '-t')


def reload_httpd():
    run(SYSTEMCTL, 'reload', 'httpd.service')


def verify_https(host):
    for attempt in range(4):
        try:
            probe(host)
            return
        except Refused:
            if attempt == 3:
                raise
            time.sleep(1)


def replace_managed(target, expected, data):
    # The root-owned directory is locked by main. An exact byte match and an
    # inode check guard both upgrade and rollback against local changes.
    info = target.lstat()
    if not stat.S_ISREG(info.st_mode) or target.read_bytes() != expected:
        raise Refused('The managed routes changed. Inspect Apache before continuing.')
    with tempfile.NamedTemporaryFile(dir=target.parent, prefix='.cc-routes-', delete=False) as tmp:
        path = Path(tmp.name)
        try:
            tmp.write(data)
            tmp.flush()
            os.fchmod(tmp.fileno(), 0o644)
            os.fsync(tmp.fileno())
            if not os.path.samestat(info, target.lstat()) or target.read_bytes() != expected:
                raise Refused('The managed routes changed. Inspect Apache before continuing.')
            os.replace(path, target)
        finally:
            path.unlink(missing_ok=True)


def install(host):
    target = ROUTES if host == INTAKE else DROP
    data = configuration(host)
    run(SYSTEMCTL, 'is-active', '--quiet', 'httpd.service')
    check_httpd()
    probe()
    if target.is_symlink():
        raise Refused('Refusing to replace a symlink.')
    if target.exists():
        if not target.is_file():
            raise Refused('Expected a regular Apache configuration file.')
        original = target.read_bytes()
        if original != data:
            if host != INTAKE or original != configuration(host, poll=False):
                raise Refused('Existing configuration differs. The original has been left in place.')
            replace_managed(target, original, data)
            try:
                check_httpd()
                reload_httpd()
                verify_https(host)
            except BaseException:
                replace_managed(target, data, original)
                check_httpd()
                reload_httpd()
                raise
            return 'Managed public poll route added, reporting verified'
        verify_https(host)
        return 'Existing configuration verified'
    probe(host, vacant=True)
    # Publish the complete file exclusively. A simultaneous install or an
    # existing file wins the race and will never be overwritten or removed.
    reloading = False
    with tempfile.NamedTemporaryFile(dir=target.parent, prefix='.cc-intake-', mode='wb') as temporary:
        temporary.write(data)
        temporary.flush()
        os.fchmod(temporary.fileno(), 0o644)
        os.fsync(temporary.fileno())
        published = os.fstat(temporary.fileno())
        os.link(temporary.name, target)
        try:
            check_httpd()
            reloading = True
            reload_httpd()
            verify_https(host)
        except BaseException:
            if not os.path.samestat(target.lstat(), published) or target.read_bytes() != data:
                raise Refused('Configuration changed during verification. Check the file manually.') from None
            target.unlink()
            if reloading:
                try:
                    check_httpd()
                    reload_httpd()
                except (OSError, subprocess.SubprocessError):
                    raise Refused('New file removed. Previous configuration reload failed. Check httpd immediately.') from None
            print('New route removed. Previous configuration retained.')
            raise
    return 'New configuration verified'


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--install', action='store_true', required=True)
    parser.add_argument('--host', help='Existing public HTTPS hostname, default hostname -f')
    args = parser.parse_args()
    if os.geteuid() != 0:
        parser.error('Run as root.')
    try:
        host = hostname(args.host or socket.getfqdn())
        directory = os.open(DROP.parent, os.O_RDONLY | os.O_DIRECTORY)
        try:
            info = os.fstat(directory)
            if info.st_uid or info.st_mode & (stat.S_IWGRP | stat.S_IWOTH):
                raise Refused('Expected a root-controlled Apache configuration directory.')
            fcntl.flock(directory, fcntl.LOCK_EX | fcntl.LOCK_NB)
            print(install(host), f'https://{host}{PATH}')
        finally:
            os.close(directory)
    except (Refused, OSError, subprocess.SubprocessError) as error:
        print('Check httpd modules ssl, proxy, proxy_http, headers and authz_core, vhost rules, DNS and HTTPS.')
        print('If loopback works but Apache returns 503, review getenforce, getsebool httpd_can_network_connect')
        print('and ausearch -m AVC -ts recent before granting additional permissions. SELinux was not changed.')
        raise SystemExit(str(error)) from None


if __name__ == '__main__':
    main()
