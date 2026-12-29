import base64
from datetime import timedelta
import gzip
import json
from pathlib import Path
import shutil
import socket
import ssl
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch
from urllib.error import HTTPError, URLError

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent/'refresh-watchdog'))
import recovery as r
import stage
import status as health
from contextlib import redirect_stdout
from io import StringIO

STAMP = '2026-12-23T08:00:00Z'
AT = r.wd.timestamp(STAMP)
TOOL = 'recallradar'
ITEM = {'checked_at': STAMP, 'receipt': r.encode(TOOL, {'x': 1}, STAMP)}


class Client:
    def __init__(self, active=False, disabled=False):
        self.active, self.disabled, self.posts = active, disabled, []

    def request(self, method, path, payload=None, public=False):
        if method == 'POST':
            self.posts.append((path,payload))
            return
        if 'runs?' in path:
            return {'workflow_runs': [{'status':'queued'}] if self.active else []}
        return {'state': 'disabled_manually' if self.disabled else 'active'}


def row(name, areas=(), stale=False):
    return dict(repo='jsdyer/'+name,workflow=r.POLICY[name][0],execution={'state':'active'},
                output={'retained_areas':areas,'checks':[{'label':'Test','status':'stale' if stale else 'fresh'}]})


class RecoveryTests(unittest.TestCase):
    def test_installer_retries_only_transient_download_failures(self):
        url='https://example.invalid/source'
        def error(code, headers=None):
            return HTTPError(url,code,'error',headers or {},None)
        with patch.object(stage,'build_opener') as factory, patch.object(stage.time,'sleep') as sleep:
            fetch=factory.return_value.open
            fetch.side_effect=[error(503),URLError(TimeoutError()),error(502)]
            with self.assertRaises(HTTPError):
                stage.fetch(url)
            self.assertEqual([call.args[0] for call in sleep.call_args_list],[2,4])
            for failure in (error(403),error(429),error(503,{'Retry-After':'60'}),URLError(ssl.SSLError())):
                fetch.reset_mock()
                fetch.side_effect=failure
                with self.assertRaises(URLError):
                    stage.fetch(url)
                self.assertEqual(fetch.call_count,1)

    def test_gate(self):
        report = dict(checked_at=STAMP,rows=[row('carecompass',['Manitoba']),row('bikecounts',['Vancouver']),
                     row('schoolcompass',['Alberta schools']),row('langleychanges',stale=True),row(TOOL,stale=True)])
        self.assertEqual(set(r.allowed(report,AT)),{'bikecounts','schoolcompass',TOOL})
        report['rows'][0]['output']['retained_areas'].append('Nunavut')
        report['rows'][1]['execution']['state']='disabled_manually'
        report['rows'][2]['execution']['latest']={'status':'in_progress'}
        self.assertEqual(set(r.allowed(report,AT)),{'carecompass',TOOL})
        with self.assertRaises(ValueError):
            r.allowed(report,AT+timedelta(hours=7))

    def test_tightly_scoped(self):
        fake=Client()
        self.assertEqual(r.dispatch(TOOL,ITEM,fake,AT),'requested')
        self.assertEqual(fake.posts,[('/repos/jsdyer/recallradar/actions/workflows/vps-recovery.yml/dispatches',
                                      {'ref':'main','inputs':{'receipt':ITEM['receipt']}})])
        obj=json.loads(gzip.decompress(base64.b64decode(ITEM['receipt'])))
        self.assertEqual(obj,dict(v=1,repo='jsdyer/recallradar',checked_at=STAMP,evidence={'x':1}))
        for name,now in [('attacker',AT),(TOOL,AT+timedelta(hours=1)),(TOOL,AT-timedelta(seconds=1))]:
            with self.assertRaises(ValueError):r.dispatch(name,ITEM,fake,now)
        self.assertEqual(len(fake.posts),1)
        with self.assertRaises(ValueError):r.encode(TOOL,{'raw':'a'*2_000_001},STAMP)
        for client in (Client(active=True), Client(disabled=True)):
            self.assertNotEqual(r.dispatch(TOOL,ITEM,client,AT),'requested')
            self.assertFalse(client.posts)

    def test_replaying_queue_does_not_send_twice(self):
        with tempfile.TemporaryDirectory() as name:
            root=Path(name)
            (root/'queue').write_text(json.dumps({TOOL:ITEM}))
            client=Client()
            with patch.object(r.wd,'installation_token',return_value='test'), patch.object(r.wd,'HTTP',return_value=client), \
                 patch.object(r.wd,'secure_read',return_value='{"method":"app","app_id":1,"installation_id":1}'),patch.object(r,'now',return_value=AT):
                r.send(root,root)
                r.send(root,root)
            self.assertEqual(len(client.posts),1)
            self.assertNotIn('receipt',(root/'dispatches.json').read_text())

    def test_pass_without_receipts_only_reports_codes_once(self):
        self.assertEqual(r.PASS_ORDER,tuple(sorted(r.POLICY)))
        rows={key:dict(gate='not_selected') for key in r.PASS_ORDER}
        rows['abusepulse']=dict(gate='attempted',reason='http_403')
        rows['bidwindow']=dict(gate='cooldown')
        rows['waitatlas']=dict(gate='attempted',reason='private detail')
        snapshot=dict(rows=rows,finished=STAMP)
        with tempfile.TemporaryDirectory() as name:
            root=Path(name)
            (root/'queue').write_text('{}')
            (root/'pass').write_text(json.dumps(snapshot))
            client=Client()
            with patch.object(r.wd,'installation_token',return_value='test'), patch.object(r.wd,'HTTP',return_value=client), patch.object(r.wd,'secure_read',return_value='{"method":"app","app_id":1,"installation_id":1}'), patch.object(r,'now',return_value=AT):
                r.send(root,root)
                r.send(root,root)
                (root/'pass').write_text(json.dumps(dict(snapshot,finished=r.wd.stamp(AT-timedelta(hours=1)))))
                with self.assertRaises(ValueError):
                    r.send(root,root)
            codes='denied skip wait skip skip skip skip skip skip skip unavailable'
            self.assertEqual(client.posts,[(r.PASS_ROUTE,dict(ref='main',inputs=dict(results=codes)))])
            self.assertNotIn('private',(root/'last-summary.json').read_text())

    def test_pass_never_reuses_an_old_submission(self):
        row=dict(gate='attempted',attempted=STAMP,result='collected')
        for value,code in [('requested','sent'),('busy','busy'),('disabled','disabled'),('unknown','unsent')]:
            self.assertEqual(r.outcome_code(row,dict(checked_at=STAMP,status=value)),code)
        self.assertEqual(r.outcome_code(row,dict(checked_at='earlier',status='requested')),'unsent')
        with self.assertRaises(ValueError):
            r.pass_summary(dict(rows={TOOL:row}),{})

    def test_unavailable_sources_are_isolated(self):
        with tempfile.TemporaryDirectory() as name:
            target=Path(name)
            report=dict(checked_at=STAMP,rows=[row('bikecounts',['Vancouver']),row(TOOL,stale=True)])
            with patch.object(r,'now',return_value=AT), patch.object(r.wd.HTTP,'request',return_value=report), \
                 patch.object(r,'check_one',side_effect=[ValueError('private'),{'x':1}]) as check:
                r.collect(target)
                self.assertEqual(json.loads((target/'queue.json').read_text()),{TOOL:ITEM})
                r.collect(target)
                snapshot=json.loads((target/'pass.json').read_text())
            self.assertEqual(snapshot['rows'][TOOL]['gate'],'cooldown')
            self.assertEqual(snapshot['rows']['bikecounts']['reason'],'validation_failed')
            self.assertIsInstance(snapshot['rows']['bikecounts']['elapsed_ms'], int)
            self.assertNotIn('reason', snapshot['rows'][TOOL])
            self.assertEqual(snapshot['rows']['schoolcompass']['gate'],'not_selected')
            self.assertNotIn('receipt',json.dumps(snapshot))
            self.assertNotIn('private',json.dumps(snapshot))
            self.assertEqual(check.call_count,2)
            self.assertNotIn('private',(target/'checks.json').read_text())

    def test_installer_pins(self):
        self.assertEqual(set(r.POLICY),set(json.loads((HERE/'manifest.json').read_text())))
        with tempfile.TemporaryDirectory() as name:
            with self.assertRaisesRegex(ValueError,'Unreviewed'):stage.stage(HERE,Path(name),lambda url:b'changed')
        self.assertNotIn('LoadCredential=', (HERE/'systemd/coolcode-source-checks.service').read_text())
        self.assertNotIn('LoadCredential=', (HERE/'probe.sh').read_text())


class DiagnosticsTests(unittest.TestCase):
    def test_classification_excludes_raw_details(self):
        for error,expected in [
                (HTTPError('private', 503, 'private', None, None), 'http_503'),
                (HTTPError('private', 522, 'private', None, None), 'http_522'),
                (HTTPError('private', 302, 'private', None, None), 'http_redirect'),
                (HTTPError('private', 499, 'private', None, None), 'http_other'),
                (URLError(socket.gaierror('private')), 'dns_failed'),
                (URLError(ssl.SSLCertVerificationError('private')), 'tls_failed'),
                (URLError(TimeoutError('private')), 'source_timeout'),
                (URLError('private'), 'connection_failed'),
                (ValueError('private'), 'validation_failed'),
                (ModuleNotFoundError('private'), 'dependency_missing'),
                (PermissionError('private'), 'permission_denied'),
                (subprocess.TimeoutExpired('private', 220), 'adapter_timeout'),
                (r.AdapterFailure(1), 'adapter_error')]:
            self.assertEqual(r.diagnosis(error), expected)

    def test_real_child_fails_then_succeeds(self):
        with tempfile.TemporaryDirectory() as name:
            root=Path(name)
            shutil.copy(HERE/'adapter.py',root)
            shutil.copy(HERE/'manifest.json',root)
            module = root/'tools'/TOOL/'scripts'/'vps_recovery.py'
            module.parent.mkdir(parents=True)
            module.write_text("""from urllib.error import HTTPError
def collect():
    print('private')
    raise ValueError('private') from HTTPError('private',403,'private',None,None)
""")
            report=dict(checked_at=STAMP,rows=[row(TOOL,stale=True)])
            log=StringIO()
            with patch.object(r,'HERE',root), patch.object(r,'now',return_value=AT), \
                 patch.object(r.wd.HTTP,'request',return_value=report), redirect_stdout(log):
                r.collect(root)
                self.assertEqual(json.loads((root/'queue.json').read_text()),{})
                self.assertEqual(json.loads((root/'checks.json').read_text())[TOOL]['reason'],'http_403')
                self.assertNotIn('private',(root/'pass.json').read_text())
                module.write_text("def collect(): return {'x':1}")
                r.collect(root)
                self.assertEqual(json.loads((root/'pass.json').read_text())['rows'][TOOL]['gate'],'cooldown')
                later = AT+timedelta(hours=r.POLICY[TOOL][1])
                report['checked_at'] = r.wd.stamp(later)
                with patch.object(r,'now',return_value=later):
                    r.collect(root)
                self.assertIn(TOOL,json.loads((root/'queue.json').read_text()))
                self.assertNotIn('reason',json.loads((root/'pass.json').read_text())['rows'][TOOL])
            self.assertNotIn('private',log.getvalue())
            passes=[e for e in map(json.loads,log.getvalue().splitlines()) if e['event']=='source_pass']
            self.assertEqual([(e['attempted'],e['failed'],e['cooldown'],e['collected']) for e in passes],
                             [(1,1,0,0),(0,0,1,0),(1,0,0,1)])

    def test_named_probe_never_dispatches(self):
        log=StringIO()
        with patch.object(r,'check_one',side_effect=TimeoutError('private')) as check, \
             patch.object(r.wd,'HTTP') as github, patch.object(r.wd,'atomic_json') as write, \
             patch.object(r.wd,'secure_read') as secret, redirect_stdout(log):
            with self.assertRaises(ValueError):
                r.probe([TOOL, '../private'])
            r.probe([TOOL,TOOL])
            check.assert_called_once_with(TOOL)
            github.assert_not_called()
            write.assert_not_called()
            secret.assert_not_called()
        self.assertIn('source_timeout',log.getvalue())
        self.assertNotIn('private',log.getvalue())


class StatusTests(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root=Path(tmp.name)
        self.c=self.root/'coolcode-source-checks'
        self.s=self.root/'coolcode-source-send'
        self.c.mkdir()
        self.s.mkdir()

    def render(self, fail=None, now=AT):
        units=[]
        def inspect(name):
            units.append(name)
            if name==fail:
                return {'ActiveState':'failed','LoadState':'loaded'}
            if name.endswith('.timer'):
                return {'ActiveState':'active','UnitFileState':'enabled','NextElapseUSecRealtime':'next time'}
            return {'ActiveState':'inactive','LoadState':'loaded','Result':'success','ExecMainExitTimestamp':'finished'}
        out=StringIO()
        with redirect_stdout(out):
            rc=health.report(self.root, now, inspect=inspect)
        self.assertEqual(set(units),{'coolcode-watchdog.timer','coolcode-source-checks.timer',
            'coolcode-source-checks.service','coolcode-source-send.service','coolcode-watchdog.service'})
        return rc,out.getvalue()

    def test_first_start_and_failures(self):
        self.assertEqual(set(health.NAMES),set(r.POLICY))
        rc,text=self.render()
        self.assertEqual(rc,0)
        self.assertIn('No completed source pass',text)
        self.assertIn('next time',text)
        self.assertEqual(self.render('coolcode-watchdog.timer')[0],1)
        self.assertEqual(self.render('coolcode-source-send.service')[0],1)

    def test_local_summary_no_queue_or_arbitrary_fields(self):
        (self.c/'queue.json').write_text('private')
        rows={TOOL:dict(gate='attempted',attempted=STAMP,result='collected',retry_after='2026-12-26T08:00:00Z'),
              'schoolcompass':dict(gate='private',result='private',retry_after='private'),
              'other':dict(gate='private')}
        (self.c/'pass.json').write_text(json.dumps(dict(rows=rows,finished=STAMP,report_at=STAMP)))
        data={TOOL:dict(checked_at=STAMP, status='requested', receipt='private')}
        (self.s/'dispatches.json').write_text(json.dumps(data))
        rc,text=self.render()
        self.assertEqual(rc,0)
        self.assertIn('dispatch requested',text)
        self.assertIn('retry after 2026-12-26',text)
        self.assertNotIn('private',text)
        self.assertNotIn('other',text)
        self.assertEqual(self.render(now=AT+timedelta(hours=15))[0],1)
        data[TOOL]['status']='permission_denied'
        (self.s/'dispatches.json').write_text(json.dumps(data))
        self.assertEqual(self.render()[0],1)
        data[TOOL]['checked_at']='2026-12-19T08:00:00Z'
        (self.s/'dispatches.json').write_text(json.dumps(data))
        rc,text=self.render()
        self.assertIn('previous dispatch permission_denied',text)
        self.assertIn('no dispatch recorded',text)
        self.assertEqual(rc,0)

    def test_no_symlinks_or_overlarge_state(self):
        sample=self.c/'test.json'
        sample.write_text('{"marker":true}')
        alias=self.c/'pass.json'
        alias.symlink_to(sample)
        self.assertEqual(health.read(alias),{})
        sample.write_text('{"marker":true}'+' '*65536)
        self.assertEqual(health.read(sample),{})

    def test_status_distinguishes_waiting_from_new_failures(self):
        rows={TOOL:dict(gate='cooldown',attempted=STAMP,result='unavailable_or_changed',reason='http_403',elapsed_ms=230),
              'bikecounts':dict(gate='attempted',attempted=STAMP,result='unavailable_or_changed',reason='private',elapsed_ms='private'),
              'schoolcompass':dict(gate='cooldown',attempted=STAMP,result='unavailable_or_changed')}
        (self.c/'pass.json').write_text(json.dumps(dict(rows=rows,finished=STAMP,report_at=STAMP)))
        _,text=self.render()
        self.assertIn('1 attempted · 0 collected · 1 failed · 2 in cooldown',text)
        self.assertIn('http_403 · 0.23 s',text)
        self.assertEqual(text.count('cause not recorded'),2)
        self.assertNotIn('private',text)
