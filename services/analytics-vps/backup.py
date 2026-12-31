#!/usr/bin/env python3
"""One-off CoolCode D1 migration backup. Run on the VPS with Python 3.9+ and GnuPG 2.
No installation, schedule, Cloudflare restore, database write, or mirror cutover.
Only --export starts an export. Cloudflare blocks D1 queries during export.
Use a temporary D1 Edit token for the reporting account. Revoke it after use.
Keep the separate GPG passphrase in a password manager. Keep this raw backup
private, outside the web root, and delete it after migration verification.
"""
import argparse
import datetime
import getpass
import hashlib
import json
import os
import re
import warnings
from pathlib import Path
import shutil
import sqlite3
import subprocess
import sys
import tempfile
import time
import urllib.parse
import urllib.request

def endpoint(account, database):
    require(re.fullmatch('[a-f0-9]{32}', account or '') and
            re.fullmatch('[a-f0-9]{8}(-[a-f0-9]{4}){3}-[a-f0-9]{12}', database or ''),
            'Supply the reporting account and database IDs with --account and --database.')
    return f'https://api.cloudflare.com/client/v4/accounts/{account}/d1/database/{database}'

DB_NAME = 'coolcode-reports'
MAX = 256 * 1024 * 1024

class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args):
        return None

def require(ok, message):
    if not ok:
        raise RuntimeError(message)

def get_bytes(request, size, timeout):
    with urllib.request.build_opener(NoRedirect()).open(request,timeout=timeout) as response:
        b = response.read(size+1)
        require(len(b) <= size, 'Response exceeds the safety limit.')
        if response.headers.get('Content-Length'):
            require(len(b)==int(response.headers['Content-Length']), 'Incomplete response.')
        return b

def api(base, token, path='', payload=None):
    require(path in ('', '/query', '/export'), 'Unsupported endpoint.')
    req = urllib.request.Request(base+path,
        data=None if payload is None else json.dumps(payload).encode(),
        headers={'Authorization':'Bearer '+token, 'Content-Type':'application/json',
                 'User-Agent':'CoolCodeMigrationBackup/1'})
    data=json.loads(get_bytes(req, 2*1024*1024, 45))
    require(data.get('success') is True, 'Cloudflare did not confirm the request.')
    return data['result']

def table_names():
    return ("SELECT name,upper(sql) LIKE 'CREATE VIRTUAL TABLE%' AS is_virtual FROM sqlite_master WHERE type='table' "
            "AND name NOT GLOB 'sqlite_*' AND name NOT GLOB '_cf_*' ORDER BY name")

def obtain(base,token):
    db=api(base,token)
    require(db['name']==DB_NAME, 'Unexpected database. Nothing exported.')
    inventory=api(base,token,'/query',{'sql':table_names()})[0]
    require(inventory.get('success') and inventory['meta']['rows_written']==0, 'No inventory.')
    require(all(x.get('is_virtual')==0 for x in inventory['results']),
            'Virtual table or unexpected schema. Review export compatibility before proceeding.')
    names=[x['name'] for x in inventory['results']]
    require('counter_snapshot' in names and 'counts' in names and len(names)>=110,
            'Unexpected reporting schema. Nothing exported.')
    print('Requesting one native export of',DB_NAME,'with',len(names),'application tables.', flush=True)
    started=datetime.datetime.now(datetime.timezone.utc).isoformat()
    params={'output_format':'polling'}
    deadline=time.monotonic()+600
    while True:
        progress=api(base,token,'/export',params)
        require(progress.get('success') is not False, 'Cloudflare reported an unsuccessful export.')
        if progress.get('status')=='complete':
            break
        require(progress.get('status')=='active' and progress.get('at_bookmark'),
                'Cloudflare could not complete the export.')
        require(time.monotonic()<deadline,'Export timeout. No automatic restart.')
        params['current_bookmark']=progress['at_bookmark']
        time.sleep(1)
    print('Cloudflare export finished. Downloading the private SQL file.',flush=True)
    url=progress['result']['signed_url']
    parsed=urllib.parse.urlsplit(url)
    require(parsed.scheme=='https' and parsed.hostname and not parsed.username, 'Invalid download URL.')
    # This request must never carry the Cloudflare API credential.
    return get_bytes(urllib.request.Request(url),MAX,120), dict(
        started=started, finished=datetime.datetime.now(datetime.timezone.utc).isoformat(),
        bookmark=progress.get('at_bookmark',params.get('current_bookmark')), tables=names)

def crypt(secret, data, decrypt=False):
    r,w=os.pipe()
    try:
        with os.fdopen(w,'wb') as stream:
            stream.write(secret.encode('utf-8')+b'\n')
        with tempfile.TemporaryDirectory(prefix='coolcode-key-') as home:
            opts=['/usr/bin/gpg','--no-options','--homedir',home,'--batch','--no-tty',
                  '--no-symkey-cache','--pinentry-mode','loopback','--passphrase-fd',str(r),'--output','-']
            opts+=['--decrypt'] if decrypt else ['--symmetric','--s2k-count','65011712','--cipher-algo','AES256']
            task=subprocess.run(opts,pass_fds=(r,),input=data,stdout=subprocess.PIPE,
                                stderr=subprocess.DEVNULL,timeout=240)
            require(task.returncode==0 and task.stdout, 'GPG failed. Check the passphrase and GnuPG.')
            return task.stdout
    finally:
        os.close(r)

def trial_restore(sql,expected=None):
    db=sqlite3.connect(':memory:')
    try:
        db.execute('PRAGMA temp_store=MEMORY')
        db.execute('PRAGMA trusted_schema=OFF')
        def authorize(code, arg1, arg2, base, trigger):
            if code in (sqlite3.SQLITE_ATTACH,sqlite3.SQLITE_DETACH):
                return sqlite3.SQLITE_DENY
            if code==sqlite3.SQLITE_FUNCTION and str(arg2).lower() in ('load_extension','writefile','readfile'):
                return sqlite3.SQLITE_DENY
            return sqlite3.SQLITE_OK
        db.set_authorizer(authorize)
        db.executescript(sql.decode('utf-8-sig'))
        require(db.execute('PRAGMA integrity_check').fetchall()==[('ok',)], 'SQLite integrity check failed.')
        require(not db.execute('PRAGMA foreign_key_check').fetchone(), 'Foreign key check failed.')
        tables=[r[0] for r in db.execute(table_names())]
        if expected is not None:
            require(set(expected).issubset(tables),'The restored copy is missing source tables.')
        require(len(tables)>=110, 'Incomplete database inventory.')
        counts=db.execute("SELECT min(day),max(day),sum(total) FROM counts WHERE type='pageview'").fetchone()
        snapshot=db.execute('SELECT eligible,toolShort,toolDistributed,siteShort,siteDistributed,kept FROM counter_snapshot WHERE id=1').fetchone()
        require(counts[0] and counts[2] and snapshot and snapshot[0]-sum(snapshot[1:5])==snapshot[5],
                'The historical counter check failed.')
        print('Restored in memory. Integrity and foreign keys OK.')
        print('Tables',len(tables),'| Coverage',counts[0],'to',counts[1],'| Raw',counts[2],'| Reviewed',snapshot[5])
    finally:
        db.close()

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--account',help='Cloudflare account ID for --export')
    p.add_argument('--database',help='coolcode-reports database UUID for --export')
    choice=p.add_mutually_exclusive_group(required=True)
    choice.add_argument('--export',action='store_true',help='Start a blocking one-off D1 SQL export')
    choice.add_argument('--verify',type=Path,help='Offline restore test of a local .sql.gpg file')
    args=p.parse_args()
    os.umask(0o077)
    require(sys.stdin.isatty() and os.path.isfile('/usr/bin/gpg'), 'Use an interactive terminal with GnuPG installed.')
    warnings.simplefilter('error',getpass.GetPassWarning)
    if args.export:
        base=endpoint(args.account,args.database)
        print('This export blocks queries on coolcode-reports. No event buffer is installed by this script.')
    secret=getpass.getpass('Backup passphrase (hidden, separate from Cloudflare): ')
    require(0<len(secret.encode())<=512, 'Invalid passphrase length.')
    if args.verify:
        require(args.verify.is_file() and args.verify.stat().st_size <= MAX+2*1024*1024, 'Invalid archive.')
        encrypted=args.verify.read_bytes()
        digest=hashlib.sha256(encrypted).hexdigest()
        meta=Path(str(args.verify)+'.json')
        expected=None
        if meta.exists():
            receipt=json.loads(meta.read_text())
            require(receipt['sha256']==digest,'Archive differs from the backup receipt.')
            expected=receipt['tables']
        else:
            print('Original inventory unavailable. Checking the archive only.')
        trial_restore(crypt(secret,encrypted,True),expected)
        return
    require(len(secret)>=16 and secret==getpass.getpass('Confirm backup passphrase: '),
            'Use a unique passphrase of at least 16 characters. Entries must match.')
    require(crypt(secret,crypt(secret,b'check'),True)==b'check','GPG preflight failed.')
    work=Path.home()/'private-coolcode-backups'
    work.mkdir(mode=0o700,exist_ok=True)
    require(not work.is_symlink() and work.stat().st_uid==os.getuid() and work.stat().st_mode&0o077==0,
            'Backup directory must be private and owned by the current user.')
    require(shutil.disk_usage(work).free>MAX,'Insufficient free disk space.')
    print('D1 queries will pause during export. Use a quiet period. The active mirror is untouched.')
    token=getpass.getpass('Temporary Cloudflare D1 Edit token (hidden): ').strip()
    require(token and token!=secret,'Invalid credential.')
    sql,receipt=obtain(base,token)
    del token
    stamp=datetime.datetime.now(datetime.timezone.utc).strftime('%Y%m%dT%H%M%SZ')
    name=work/(DB_NAME+'-'+stamp+'.sql.gpg')
    encrypted=crypt(secret,sql)
    with name.open('xb') as fh:
        fh.write(encrypted)
        fh.flush()
        os.fsync(fh.fileno())
    print('Encrypted archive',name)
    filebytes=name.read_bytes()
    require(crypt(secret,filebytes,True)==sql,'Encrypted file round trip failed.')
    trial_restore(sql,receipt['tables'])
    digest=hashlib.sha256(filebytes).hexdigest()
    # Private evidence of the export boundary, not a replication cursor.
    with Path(str(name)+'.json').open('x') as fh:
        json.dump(dict(receipt,sha256=digest,verified=True),fh,indent=2)
        fh.flush()
        os.fsync(fh.fileno())
    with Path(str(name)+'.sha256').open('x') as fh:
        fh.write(digest+'  '+name.name+'\n')
    print('Verified backup. Save the passphrase separately. Revoke the temporary Edit token.')

if __name__=='__main__':
    try:
        main()
    except RuntimeError as e:
        sys.exit(str(e))
    except KeyboardInterrupt:
        sys.exit('Interrupted. Check for an existing archive before retrying.')
    except Exception as e:
        # SQL, signed URLs, HTTP bodies and credentials must never appear in diagnostics.
        sys.exit('Backup unverified. '+type(e).__name__+' '+str(getattr(e,'code',''))+
                 '. Keep D1 active. Check any existing archive before retrying.')
