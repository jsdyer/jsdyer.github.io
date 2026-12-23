import base64
from datetime import timedelta
import gzip
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent/'refresh-watchdog'))
import recovery as r
import stage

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

    def test_unavailable_sources_are_isolated(self):
        with tempfile.TemporaryDirectory() as name:
            target=Path(name)
            report=dict(checked_at=STAMP,rows=[row('bikecounts',['Vancouver']),row(TOOL,stale=True)])
            with patch.object(r,'now',return_value=AT), patch.object(r.wd.HTTP,'request',return_value=report), \
                 patch.object(r,'check_one',side_effect=[ValueError('private'),{'x':1}]) as check:
                r.collect(target)
                self.assertEqual(json.loads((target/'queue.json').read_text()),{TOOL:ITEM})
                r.collect(target)
                self.assertEqual(check.call_count,2)
                self.assertNotIn('private',(target/'checks.json').read_text())

    def test_installer_pins(self):
        self.assertEqual(set(r.POLICY),set(json.loads((HERE/'manifest.json').read_text())))
        with tempfile.TemporaryDirectory() as name:
            with self.assertRaisesRegex(ValueError,'Unreviewed'):stage.stage(HERE,Path(name),lambda url:b'changed')
        self.assertNotIn('LoadCredential=', (HERE/'systemd/coolcode-source-checks.service').read_text())
