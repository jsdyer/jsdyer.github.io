#!/usr/bin/env python3
"""Repair the initial read-only Docker release blocked at the first SQLite spill.

Uses only the existing local image, bind mounts and keys. Run with the matching
replay_snapshot.py in a private directory. Does not re-import or reroute.
"""
import fcntl
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import time

sys.dont_write_bytecode = True
if __name__ == '__main__':
    sys.path[:0] = [str(Path(__file__).resolve().parent), '/opt/coolcode-reporting']
import replay_snapshot as snap
from cutover import Refused, ensure
import cutover as ct

NAME = 'coolcode-reporting'
RELEASE = '0cb08e4cf9cca894cbd127792eca16c4672b26b90a910d861f0d03aa5b4d55c8'
IMAGE = NAME + ':' + RELEASE
OLD = NAME + '-before-temp'
NEW = NAME + '-with-temp'
LABEL = 'ca.coolcode.reporting.release'
CLI = '/opt/coolcode-reporting/cutover.py'

# Exercise the actual installed code without an HTTP listener or any network.
# Only a disposable copy and the inbox key are mounted by the rehearsal.
TRIAL = """
import {Store} from './store.mjs';
import {readFileSync} from 'node:fs';
process.umask(0o077);
let store;
try {
  store=new Store('/data',readFileSync('/config/inbox','utf8').trim());
  const n=store.pending();
  if(!n||store.state().phase!=='replaying'||store.state().applied!==0)throw Error();
  for(let i=0;i<n;i+=50)await store.pump();
  if(!store.ready()||store.state().applied!==n||store.total()!==store.publish().raw||
     store.db.prepare('SELECT count(*) n FROM _cc_receipts').get().n!==n)throw Error();
  console.log(n,store.total());
}catch{process.exitCode=1;}finally{store?.close();}
"""
CHECK = """
import {DatabaseSync} from 'node:sqlite';
try {
  const inbox=new DatabaseSync('/data/inbox.sqlite',{readOnly:true});
  const db=new DatabaseSync('/data/reports.sqlite',{readOnly:true});
  for(const conn of [inbox,db])conn.exec('PRAGMA query_only=ON; PRAGMA trusted_schema=OFF; BEGIN');
  const state=inbox.prepare('SELECT phase,applied FROM state').get();
  const receipts=db.prepare('SELECT 1 FROM _cc_receipts WHERE id=?');
  let n=0;
  for(const row of inbox.prepare('SELECT id FROM inbox WHERE payload IS NULL').iterate()){
    if(!receipts.get(row.id))throw Error();
    n++;
  }
  const actual=db.prepare("SELECT coalesce(sum(total),0) n FROM counts WHERE type='pageview'").get().n;
  if(state.phase!=='live'||n!==state.applied||actual!==db.prepare('SELECT total FROM _cc_base').get().total)throw Error();
  console.log(n,actual);
  db.close();inbox.close();
}catch{process.exitCode=1;}
"""


def docker(*args, code=None, timeout=45):
    return subprocess.run(['docker', '--host', 'unix:///var/run/docker.sock', *args],
                          check=True, text=True, timeout=timeout, input=code,
                          stdout=subprocess.PIPE, stderr=subprocess.PIPE).stdout.strip()


def inspect(item):
    return json.loads(docker('container', 'inspect', item))[0]


def options(old):
    uid, gid = ct.state().st_uid, ct.state().st_gid
    user = f'{uid}:{gid}'
    mounts = {m['Destination']: (m['Type'], m['Source'], m['RW']) for m in old['Mounts']}
    ensure(uid and gid and old['Name'] == '/' + NAME and old['State']['Running']
           and old['Config']['Labels'].get(LABEL) == RELEASE and old['Config']['Image'] == IMAGE
           and old['Config']['User'] == user and old['HostConfig']['ReadonlyRootfs']
           and old['HostConfig']['NetworkMode'] == NAME and mounts == {
               '/data': ('bind', str(ct.DATA), True), '/config': ('bind', str(ct.CONFIG / 'runtime'), False)},
           'Expected the first managed reporting release with standard mounts.')
    ensure(not any(v.startswith('SQLITE_TMPDIR=') for v in old['Config']['Env']),
           'Temporary directory already configured. Check status.')
    ensure(docker('image', 'inspect', '-f', '{{.Id}}', IMAGE) == old['Image'],
           'Local image differs from the running receiver.')
    ensure(docker('network', 'inspect', '-f', '{{index .Labels "ca.coolcode.reporting.network"}}:{{len .Containers}}',
                  NAME) == 'yes:1', 'Unexpected reporting network.')
    common = ['--pull=never', '--user', user, '--read-only', '--cap-drop', 'ALL',
              '--security-opt', 'no-new-privileges', '--pids-limit', '256', '-e', 'SQLITE_TMPDIR=/data']
    if old['ProcessLabel']:
        level = re.fullmatch(r'[^:]+:[^:]+:[^:]+:(s0:c[0-9]+,c[0-9]+)', old['ProcessLabel'])
        ensure(level, 'Unexpected SELinux context.')
        common += ['--security-opt', 'label=level:' + level[1]]
    return common


def totals(output):
    ensure(re.fullmatch(r'[0-9]+ [0-9]+', output), 'Unexpected local check output.')
    return tuple(map(int, output.split()))


def rehearse(dest, common):
    files = ('inbox.sqlite', 'reports.sqlite')
    ensure(shutil.disk_usage(dest).free > 3 * sum((dest / f).stat().st_size for f in files) + 67108864,
           'Insufficient space for the disposable replay.')
    owner = ct.state()
    with tempfile.TemporaryDirectory(dir=ct.ARCHIVE, prefix='.trial-') as folder:
        for name in files:
            copy = Path(folder) / name
            shutil.copyfile(dest / name, copy)
            copy.chmod(0o600)
            os.chown(copy, owner.st_uid, owner.st_gid)
        os.chown(folder, owner.st_uid, owner.st_gid)
        # Only the scratch copy gets :Z. Keep live SELinux labels unchanged.
        result = docker('run', '--rm', '-i', '--network', 'none', *common,
                        '-v', folder + ':/data:Z', '-v', str(ct.CONFIG / 'runtime' / 'inbox') + ':/config/inbox:ro',
                        IMAGE, 'node', '--input-type=module', code=TRIAL, timeout=240)
        return totals(result)


def replace(old_id, new_id):
    # The candidate is created before the short port handoff. Keep both
    # containers on the same data and never start them at the same time.
    try:
        docker('stop', '--timeout', '20', old_id)
        docker('rename', old_id, OLD)
        docker('rename', new_id, NAME)
        since = ct.millis()
        docker('start', new_id)
        import apache
        for _ in range(30):
            try:
                apache.probe()
                if ct.status()['updated'] >= since:
                    return
            except (apache.Refused, Refused, OSError):
                pass
            time.sleep(1)
        raise Refused('Replacement failed its startup check.')
    except BaseException:
        print('Startup interrupted. Restoring the previous process on current files.', flush=True)
        if inspect(new_id)['State']['Running']:
            docker('stop', '--timeout', '20', new_id)
        if inspect(new_id)['Name'] == '/' + NAME:
            docker('rename', new_id, NEW)
        if inspect(old_id)['Name'] == '/' + OLD:
            docker('rename', old_id, NAME)
        if not inspect(old_id)['State']['Running']:
            docker('start', old_id)
        raise


def wait_live(before, count, raw):
    deadline = time.monotonic() + 300
    previous = None
    while time.monotonic() < deadline:
        state = ct.status()
        ensure(state['firstDelivery'] == before['firstDelivery'] and state['seedRaw'] == before['seedRaw'],
               'Unexpected recording boundary. Keep current files.')
        if state['applied'] != previous:
            ct.show(state)
            previous = state['applied']
        ensure(state['error'] is None, 'Replay error. Keep the updated receiver running and check status.')
        if state['phase'] == 'live' and state['pending'] == 0:
            ensure(state['applied'] >= count and state['raw'] >= raw, 'Replay totals below rehearsal.')
            applied, actual = totals(docker('exec', '-i', NAME, 'node', '--input-type=module', code=CHECK))
            ensure(applied >= state['applied'] and actual >= state['raw'], 'Live receipt check failed.')
            print(f'Checked {applied} applied receipts. Raw pageviews agree at {actual}.', flush=True)
            return
        time.sleep(2)
    raise Refused('Still processing. Check status. Leave the receiver running.')


def recover():
    before = snap.blocked()
    old = inspect(NAME)
    common = options(old)
    for item in (OLD, NEW):
        ensure(not docker('ps', '-aq', '--filter', 'name=^/' + item + '$'), 'Existing recovery container. Inspect locally.')
    print('Verifying the original seed and backing up the blocked queue.', flush=True)
    dest = snap.snapshot()
    print('Private recovery checkpoint', dest, flush=True)
    count, raw = rehearse(dest, common)
    ensure(count >= before['pending'] and raw >= before['raw'], 'Unexpected trial totals.')
    print(f'Isolated replay passed for {count} deliveries. Raw pageviews {raw}.', flush=True)
    current = snap.blocked()
    ensure(current['firstDelivery'] == before['firstDelivery'] and current['pending'] >= count
           and current['seedRaw'] == before['seedRaw'] and inspect(NAME)['Id'] == old['Id'],
           'Receiver changed. Left running.')
    new_id = docker('create', '--name', NEW, '--network', NAME, '--label', LABEL + '=' + RELEASE,
                    '--restart', 'unless-stopped', '--log-driver', 'local', '--log-opt', 'max-size=10m',
                    '--log-opt', 'max-file=3', '-p', '127.0.0.1:18761:18761', *common,
                    '-v', str(ct.DATA) + ':/data', '-v', str(ct.CONFIG / 'runtime') + ':/config:ro', IMAGE)
    ensure(re.fullmatch('[a-f0-9]{64}', new_id) and inspect(new_id)['Image'] == old['Image'],
           'Unexpected candidate. Original receiver still running.')
    print('Starting the same image with writable temporary storage.', flush=True)
    replace(old['Id'], new_id)
    wait_live(current, max(current['pending'], count), raw)
    subprocess.run([sys.executable, '-I', CLI, 'probe'], check=True)
    ct.show(ct.status())


def main():
    ensure(os.geteuid() == 0 and len(sys.argv) == 1, 'Run as root with no arguments.')
    os.umask(0o077)
    os.environ['PATH'] = '/usr/sbin:/usr/bin:/sbin:/bin'
    with open('/run/lock/' + NAME + '.lock', 'a') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        recover()


if __name__ == '__main__':
    try:
        main()
    except Refused as error:
        sys.exit(str(error))
    except subprocess.CalledProcessError as error:
        task = error.cmd[3] if error.cmd[0] == 'docker' else 'HTTPS probe'
        sys.exit(f'Recovery stopped during {task} (exit {error.returncode}). Check status and docker ps -a.')
    except Exception as error:
        sys.exit(f'Recovery stopped ({type(error).__name__}). Check status and docker ps -a.')
