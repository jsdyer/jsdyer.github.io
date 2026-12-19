import json
import sys
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'scripts'))
import verification as v


class VerificationTest(unittest.TestCase):
    def setUp(self):
        self.now = datetime(2026, 12, 18, tzinfo=timezone.utc)
        self.tool = dict(id='tool', url='/tool/', access='browser', data_info={'mode':'snapshot'})
        self.out = dict(status='recent', retained_areas=[], run_alignment='at_or_after_start')
        self.ex = dict(collection_result='success', latest=dict(conclusion='success', at=self.now.isoformat()))
        self.workflow = dict(repo='jsdyer/tool', workflow='daily.yml', tool_ids=['tool'], status='checked',
                             output=self.out, execution=self.ex)
        self.reading = dict(id='tool', checks=[dict(key='one', label='Snapshot', observed=['2026-12',12], scope='IDs')])
        self.pages, self.editions, self.samples = {}, {}, {}
        self.previous = {}
        self.visits = {}

    def run_report(self, hours=0):
        self.now += timedelta(hours=hours)
        stamp = self.now.isoformat()
        report = dict(checked_at=stamp, integrity=dict(checked_at=stamp,tools=[self.reading]),
                      rows=[self.workflow],visitor_checks=self.visits)
        self.previous = v.assess([self.tool],report,self.now,self.pages,self.editions,self.samples,self.previous)
        return self.previous['tools']['tool']

    def test_gambling_shape_deployed_with_retained_area_and_healthy_html(self):
        self.workflow['status']='attention'
        self.ex.update(passed_deploy_job=123,latest={'conclusion':'failure'})
        self.out.update(retained_areas=['Curaçao'], status='stale')
        self.pages['tool']=dict(state='pass',checked_at=self.now.isoformat(),detail='OK')
        actual=self.run_report()
        self.assertEqual(actual,dict(source='unknown',collect='failed', **{'import':'pass'},
                                     publish='failed',page='pass',visitor='unknown'))
        self.assertEqual(len(self.previous['open']),2)
        self.assertFalse(any(i['key'].endswith('/job') for i in self.previous['open']))

    def test_missing_and_renamed_cannot_clear_failures(self):
        self.reading['checks'][0]['issues']=['wrong ID']
        self.run_report()
        self.reading['checks'][0].pop('issues')
        self.reading['checks'][0]['key']='replacement'
        self.assertEqual(self.run_report(1)['import'],'review')
        self.assertTrue(self.previous['open'][0]['unconfirmed'])
        self.assertFalse(self.previous['recovered'])

    def test_escalation_and_source_specific_recovery(self):
        self.out['retained_areas']=['A','B']
        for hours,tier in [(0,0),(24,1),(48,2),(96,3)]:
            self.run_report(hours)
            self.assertEqual([i['tier'] for i in self.previous['open']],[tier,tier])
        self.assertEqual(self.previous['open'][0]['observations'],4)
        self.out['retained_areas']=['B']
        self.assertEqual(self.run_report(1)['collect'],'failed')
        self.assertTrue(self.previous['recovered'][0]['key'].endswith('/A'))
        self.out.pop('retained_areas')
        self.assertEqual(self.run_report(1)['collect'],'review')
        self.assertEqual(len(self.previous['recovered']),1)
        self.out['retained_areas']=[]
        self.assertEqual(self.run_report(1)['collect'],'pass')
        self.assertEqual(len(self.previous['recovered']),2)

    def test_browser_outage_skipped_screens_and_cached_results(self):
        screens={'360':'task','1280':'pass'}
        self.visits=dict(checked_at=self.now.isoformat(),cases={'tool':{'task':'Test this','screens':screens}})
        self.assertEqual(self.run_report()['visitor'],'failed')
        self.run_report(1)
        self.assertEqual(self.previous['open'][0]['observations'],1)
        screens['360']='unavailable'
        self.assertEqual(self.run_report(1)['visitor'],'review')
        self.assertFalse(self.previous['recovered'])
        screens['360']='pass'
        self.visits['checked_at']=self.now.isoformat()
        self.assertEqual(self.run_report(1)['visitor'],'pass')
        self.assertTrue(self.previous['recovered'])
        self.assertEqual(self.run_report(31)['visitor'],'unknown')

    def test_older_observation_does_not_verify_later_release(self):
        self.pages['tool']=dict(state='pass',checked_at=(self.now-timedelta(hours=1)).isoformat(),detail='OK')
        self.assertEqual(self.run_report()['page'],'limited')
        self.pages['tool']['checked_at']=(self.now+timedelta(hours=3)).isoformat()
        self.assertEqual(self.run_report()['page'],'unknown')

    def test_publisher_lag_separate_from_workflow_and_cache(self):
        self.editions['tool']=[dict(id='one',state='behind',label='CPI',detail='new',checked_at=self.now.isoformat())]
        self.assertEqual(self.run_report()['source'],'review')
        self.assertEqual(self.run_report(1)['collect'],'pass')
        self.assertEqual(self.previous['open'][0]['observations'],1)
        self.editions['tool'][0].update(checked_at=self.now.isoformat(),state='match')
        self.assertEqual(self.run_report(1)['source'],'pass')
        self.assertFalse(self.previous['open'])
        self.assertEqual(len(self.previous['recovered']),1)

    def test_local_installed_and_catalogue_gaps(self):
        self.tool.update(access='install',data_info={'mode':'installed'})
        self.workflow['tool_ids']=[]
        self.reading.update(checks=[],directory='Missing route')
        row=self.run_report()
        self.assertEqual(row['publish'],'failed')
        for k in ('source','visitor','collect','import','page'):
            self.assertEqual(row[k],'na')

    def test_failed_sample_does_not_export_request(self):
        doc=dict(schema=1, checked_at=self.now.isoformat(),checks=[dict(id='x', name='Lookup',
             tool='tool', ok=False, status=502, url='sensitive', detail='raw error')])
        self.samples=v.service_samples(doc)
        self.assertNotIn('sensitive',json.dumps(self.samples))
        self.assertNotIn('raw error',json.dumps(self.samples))
        self.assertEqual(self.run_report()['source'],'failed')
