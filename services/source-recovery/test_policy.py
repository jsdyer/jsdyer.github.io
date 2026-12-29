"""Check the reviewed fallback rules against the generated workflow registry offline."""
from datetime import timedelta
import json
from pathlib import Path
import sys
import unittest

HERE = Path(__file__).resolve().parent
WATCHDOG = HERE.parent / 'refresh-watchdog'
sys.path.insert(0, str(WATCHDOG))
import recovery

STAMP = '2026-12-24T02:21:00Z'
AT = recovery.wd.timestamp(STAMP)


class SourcePolicyTests(unittest.TestCase):
    def test_each_backup_has_a_matching_target_and_specific_trigger(self):
        triggers = {
            'beachsheet': {'retained_areas': ['Metro Vancouver']},
            'bidwindow': {'checks': [{'label': 'Procurement tribunal publications checked', 'status': 'stale'}]},
            'documenttrail': {'crtc_blocked': ['wireless-code']},
            'waitatlas': {'retained_areas': ['Québec']},
            'bikecounts': {'retained_areas': ['Vancouver']},
            'carecompass': {'retained_areas': ['Yukon']},
            'schoolcompass': {'retained_areas': ['Alberta schools']},
            'gamblingregulatorwatch': {'retained_areas': ['Michigan']},
            'langleychanges': {'checks': [{'label': 'West Kelowna permits checked', 'status': 'stale'}]},
            'recallradar': {'checks': [{'label': 'Transport Canada child seat notices checked', 'status': 'stale'}]},
            'abusepulse': {'checks': [{'label': 'Official CRTC report checked', 'status': 'stale'}]},
        }
        self.assertEqual(set(triggers), set(recovery.POLICY))
        targets = json.loads((WATCHDOG / 'targets.json').read_text())['targets']
        for name, (workflow, hours) in recovery.POLICY.items():
            with self.subTest(name=name):
                repo = 'jsdyer/' + name
                matches = [t for t in targets if t['repo'] == repo and t['workflow'] == workflow]
                self.assertEqual(len(matches), 1)
                self.assertGreater(hours, 0)
                for check in triggers[name].get('checks', []):
                    self.assertIn(check['label'], [item['label'] for item in matches[0]['freshness']])

                latest = {'status': 'completed', 'conclusion': 'failure'}
                row = dict(repo=repo, workflow=workflow, execution={'state': 'active', 'latest': latest},
                           output={'retained_areas': ['Manitoba']})
                report = dict(checked_at=STAMP, rows=[row])
                # Failure alone cannot enable a download. A stale source can survive a successful run.
                self.assertEqual(recovery.allowed(report, AT), [])
                latest['conclusion'] = 'success'
                row['output'] = triggers[name]
                self.assertEqual(recovery.allowed(report, AT + timedelta(hours=6)), [name])
                self.assertEqual(recovery.allowed(dict(report, rows=[row, row]), AT), [])
                with self.assertRaises(ValueError):
                    recovery.allowed(report, AT + timedelta(hours=6, seconds=1))
                latest['status'] = 'queued'
                self.assertEqual(recovery.allowed(report, AT), [])

    def test_crtc_failure_after_previous_confirmation(self):
        execution = dict(state='active', latest=dict(at=STAMP, conclusion='failure', status='completed'),
                         failed_steps=['Check the official CRTC report'])
        check = dict(label='Official CRTC report checked', status='fresh', timestamp=STAMP)
        row = dict(repo='jsdyer/abusepulse', workflow='refresh.yml', execution=execution, output=dict(checks=[check]))
        report = dict(checked_at=STAMP, rows=[row])
        self.assertEqual(recovery.allowed(report, AT), [])
        check['timestamp'] = recovery.wd.stamp(AT - timedelta(days=1))
        self.assertEqual(recovery.allowed(report, AT), ['abusepulse'])
        execution['failed_steps'] = ['Invalid checkout']
        self.assertEqual(recovery.allowed(report, AT), [])

    def test_only_targeted_retained_sources(self):
        def allowed(name, out):
            row = dict(repo='jsdyer/'+name,workflow=recovery.POLICY[name][0],execution={'state':'active'},output=out)
            return recovery.allowed(dict(checked_at=STAMP,rows=[row]), AT)
        self.assertEqual(allowed('gamblingregulatorwatch',dict(retained_areas=['Netherlands'])),['gamblingregulatorwatch'])
        self.assertEqual(allowed('documenttrail',dict(crtc_blocked=['other'])),[])
        self.assertEqual(allowed('waitatlas',dict(retained_areas=['New Brunswick'])),[])
