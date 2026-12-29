import base64
import json
import copy
import datetime as dt
from pathlib import Path
import unittest
import watchdog as wd
from report_outcomes import assemble, classify, observe

NOW = dt.datetime(2026, 11, 24, 12, tzinfo=wd.UTC)
TARGET = {'repo':'jsdyer/example','branch':'main','workflow':'refresh.yml','crons':['0 * * * *'],
          'freshness':[{'url':'https://coolcode.ca/example/status.json','json_path':['checked_at'],'label':'Source checked','precision':'timestamp'}]}
TOOLS = [{'id':'example','title':'Example','data_info':{'probes':[{'url':'https://coolcode.ca/example/status.json','label':'Records','count_at':{'path':['count'],'unit':'records'}}]}}]

class HTTP:
    def __init__(self, result='success', stamp='2026-11-24T11:35:00Z', count=0):
        self.result,self.stamp,self.count=result,stamp,count
        self.calls=[]
    def request(self, method, path, **kwargs):
        self.calls.append((method,path,kwargs))
        assert method=='GET', 'Reporting must never write or dispatch'
        if kwargs.get('public'):
            return {'checked_at':self.stamp,'count':self.count}
        if '/runs?' in path:
            return {'workflow_runs':[{'id':42,'created_at':'2026-11-24T11:30:00Z','head_branch':'main','status':'completed','conclusion':self.result,'event':'workflow_dispatch'}]}
        return {'state':'active'}

class OutcomeTests(unittest.TestCase):

    def test_meadow_trove_checks_measure_retrieval_even_when_prices_do_not_change(self):
        class Reader(HTTP):
            def request(self, method, path, **kwargs):
                result = super().request(method, path, **kwargs)
                if kwargs.get('public'):
                    doc = {'checkedAt': self.stamp, 'latest': '2026-10-31', 'rows': 9}
                    if '/booths/' in path:
                        return dict(doc, capturedAt='2026-11-01T12:00:00Z', history=1)
                    counts = {'ski': 4, 'clay': 3, 'ice': 2, 'history': 8, 'rentals': 6, 'snowshoes': 5}
                    return dict(doc, rows=sum(counts.values()), tables={k: {'rows': i} for k, i in counts.items()})
                if '/jobs?' in path:
                    return {'jobs': [{'steps': [{'name': self.step, 'conclusion': 'success'}]}]}
                return result

        folder = Path(__file__).resolve().parent
        targets = json.loads((folder / 'targets.json').read_text())['targets']
        tools = json.loads((folder.parents[1] / 'data/tools.json').read_text())
        for slug, workflow, area, step in (
            ('recreationatlas', 'price-refresh.yml', 'prices', 'Check Meadow Trove recreation prices'),
            ('marketweekend', 'pages.yml', 'booths', 'Check Meadow Trove booth fees'),
        ):
            with self.subTest(tool=slug):
                target = next(t for t in targets if t['repo'] == 'jsdyer/' + slug and t['workflow'] == workflow)
                tool = next(t for t in tools if t['id'] == slug)
                reader = Reader()
                reader.step = step
                self.assertEqual(wd.cadence_minutes(target, NOW), 1440)
                row = observe(target, [tool], NOW, reader)
                self.assertEqual(row['execution']['collection_result'], 'success')
                self.assertEqual(row['status'], 'checked')
                self.assertEqual(row['output']['checks'][0]['url'], f'https://coolcode.ca/{slug}/data/{area}/status.json')
                expected = [9, 1] if area == 'booths' else [28, 4, 3, 2, 8, 6, 5]
                self.assertCountEqual([c['value'] for c in row['counts']], expected)
                reader.stamp = wd.stamp(NOW - dt.timedelta(hours=37))
                old = observe(target, [tool], NOW, reader)
                self.assertEqual(old['output']['status'], 'stale')
                self.assertEqual(old['status'], 'attention')

    def test_green_publication_does_not_hide_earlier_city_or_school_sources(self):
        class Reader(HTTP):
            def request(self, method, path, **kwargs):
                if kwargs.get('public'):
                    return self.document
                return super().request(method, path, **kwargs)

        http = Reader()
        def read(slug, path, previous=None):
            url = f'https://coolcode.ca/{slug}/data/{path}.json'
            target = dict(TARGET, repo='jsdyer/' + slug,
                          workflow='pages.yml' if slug == 'schoolcompass' else 'refresh.yml',
                          freshness=[dict(TARGET['freshness'][0],url=url,precision='date' if slug=='bikecounts' else 'timestamp',
                                          max_age_seconds=172800)])
            return observe(target, [], NOW, http, previous=previous)

        places = {k: dict(checked_at='2026-11-24', retained=False) for k in ('halifax','montreal','vancouver')}
        http.document = dict(checked_at='2026-11-24', cities=places)
        initial = read('bikecounts','index')
        self.assertEqual(initial['status'], 'checked')
        places['vancouver'].update(checked_at='2026-11-12',retained=True)
        row = read('bikecounts','index', initial)
        self.assertEqual(row['status'], 'attention')
        self.assertEqual(row['output']['retained_checks'], [dict(area='Vancouver', checked_at='2026-11-12')])
        places['vancouver']['retained'] = 'false'
        self.assertTrue(read('bikecounts','index')['output']['source_status_error'])

        alberta = dict(id='ab-schools', records=2, retrieved_at='2026-11-24T08:30:00Z')
        current = dict(id='bc-schools', records=1, retrieved_at='2026-11-24T11:36:00Z')
        http.document = dict(checked_at=alberta['retrieved_at'], records=3, sources=[alberta,current])
        alberta['retained'] = dict(attempted_at='2026-11-24T11:36:00Z',http_status=503)
        row = read('schoolcompass','status')
        self.assertEqual(row['output']['status'], 'recent')
        self.assertEqual(row['status'], 'attention')
        self.assertEqual(row['output']['retained_checks'], [dict(area='Alberta schools', checked_at=alberta['retrieved_at'])])
        http.document['records'] = 1
        self.assertTrue(read('schoolcompass','status')['output']['source_status_error'])
        http.document['records'] = 3
        current.update(id='nl-schools',retained={'attempted_at':'2026-11-24T11:50:00Z','reason':'timeout'})
        both = read('schoolcompass','status')
        self.assertEqual(both['status'], 'attention')
        self.assertEqual(both['output']['retained_checks'], [
            dict(area='Alberta schools', checked_at=alberta['retrieved_at']),
            dict(area='Newfoundland and Labrador · NLSchools', checked_at=current['retrieved_at'])])
        for extra in (dict(reason='unverified'), dict(http_status=503),
                      dict(attempted_at=current['retrieved_at']),dict(attempted_at='2030-01-01T01:00:00Z')):
            current['retained'] = dict({'attempted_at':'2026-11-24T11:50:00Z','reason':'timeout'}, **extra)
            self.assertTrue(read('schoolcompass','status')['output']['source_status_error'])
        current.pop('retained')
        alberta.pop('retained')
        self.assertEqual(read('schoolcompass','status',row)['output']['retained_checks'], [])

    def test_building_orders_have_their_own_reconciliation_date(self):
        class Reader(HTTP):
            def request(self, method, path, **kwargs):
                if kwargs.get('public'):
                    return {'toronto': city}
                return super().request(method, path, **kwargs)

        url = 'https://coolcode.ca/buildingreport/data/status.json'
        target = dict(TARGET, repo='jsdyer/buildingreport', workflow='refresh.yml',
                      freshness=[dict(TARGET['freshness'][0], url=url, max_age_seconds=259200,
                                      json_path=['toronto', 'checked_at'])])
        city = dict(checked_at='2026-11-24T11:35:00Z', enforcement_retained=False,
                    enforcement_checked_at='2026-11-24T11:35:00Z', enforcement_updated_at='2026-11-20T01:00:00Z')
        reader = Reader()
        initial = observe(target, [], NOW, reader)
        self.assertEqual(initial['status'], 'checked')
        city.update(enforcement_retained=True, enforcement_checked_at='2026-11-21T03:15:00Z')
        row = observe(target, [], NOW, reader, previous=initial)
        self.assertEqual(row['status'], 'attention')
        self.assertEqual(row['output']['status'], 'recent')
        self.assertEqual(row['output']['retained_checks'],
                         [dict(area='Toronto enforcement orders', checked_at=city['enforcement_checked_at'])])
        city.update(enforcement_retained=False, enforcement_checked_at=city['checked_at'])
        recovered = observe(target, [], NOW, reader, previous=row)
        self.assertEqual(recovered['status'], 'checked')
        self.assertEqual(recovered['output']['retained_checks'], [])
        for wrong in (dict(enforcement_retained='false'), dict(enforcement_checked_at=None),
                      dict(enforcement_updated_at='2026-11-25T00:00:00Z')):
            saved = city.copy()
            city.update(wrong)
            self.assertTrue(observe(target, [], NOW, reader)['output']['source_status_error'])
            city.update(saved)

    def test_watchdog_dispatch_follows_the_hourly_check_schedule(self):
        from report_outcomes import force_fresh
        bot = dict(GITHUB_ACTIONS='true', GITHUB_REPOSITORY='jsdyer/jsdyer.github.io',
                   GITHUB_EVENT_NAME='workflow_dispatch', GITHUB_ACTOR='jsdyer-coolcode-watchdog[bot]')
        self.assertFalse(force_fresh(True, bot))
        self.assertFalse(force_fresh(False, dict(bot, GITHUB_EVENT_NAME='schedule')))
        for changes in ({'GITHUB_ACTOR':'jsdyer'}, {'GITHUB_ACTOR':'another[bot]'},
                        {'GITHUB_EVENT_NAME':'push'}, {'GITHUB_ACTIONS':'false'},
                        {'GITHUB_REPOSITORY':'jsdyer/other'}):
            self.assertTrue(force_fresh(True, dict(bot, **changes)))
        self.assertTrue(force_fresh(True, {}))

    def test_metadata_transfer_counts_parsed_bodies_once_across_checks(self):
        from concurrent.futures import ThreadPoolExecutor
        from report_outcomes import MetadataTransfer
        from unittest.mock import patch
        transfer = MetadataTransfer()
        with ThreadPoolExecutor(max_workers=4) as pool:
            list(pool.map(lambda _: transfer.measure(40, 300), range(100)))
        report = assemble([], NOW)
        with patch.dict('os.environ', GITHUB_STEP_SUMMARY=''):
            transfer.publish(report)
        self.assertEqual(report['read_transfer'], {'files':100, 'body_bytes':4000, 'decoded_bytes':30000})
        later = assemble([], NOW + dt.timedelta(hours=1), report)
        self.assertEqual(later['history'][1]['read_transfer'], report['read_transfer'])
        self.assertNotIn('read_transfer', later['history'][0])

    def test_shared_reads_use_verified_metadata_and_reject_ambiguous_input(self):
        from threading import Event
        from unittest.mock import Mock, patch
        from report_outcomes import ReportHTTP
        client = Mock(timeout=15)
        saved = {}
        http = ReportHTTP(client, Event(), saved)
        url = 'https://coolcode.ca/example/data.json'
        with patch('report_outcomes.fetch_metadata', side_effect=ValueError('secret detail')):
            with self.assertRaisesRegex(wd.SafeError, '^invalid_json$'):
                http.request('GET', url, public=True)
        self.assertFalse(saved)
        with patch('report_outcomes.fetch_metadata', side_effect=[OSError(), {'count': 1}]):
            self.assertEqual(http.request('GET',url,public=True), {'count': 1})
        client.retry_delay.assert_called_once_with(0)
        client.request.assert_not_called()
        self.assertEqual(saved, {url: {'count': 1}})

    def test_mlab_skipped_record_keeps_actual_sample_and_due_check(self):
        target=dict(TARGET, repo='jsdyer/lastmilepercentile', workflow='nightly.yml')
        class Sample(HTTP):
            earlier='2026-11-24T11:22:00Z'
            result='success'
            def request(self,method,path,**kwargs):
                if '/jobs?' in path:
                    return {'jobs':[dict(name='query',conclusion='success'),
                                    dict(name='record',conclusion='skipped' if '/42/' in path else self.result)]}
                value=super().request(method,path,**kwargs)
                if '/runs?' in path:
                    value['workflow_runs'].append(dict(value['workflow_runs'][0],id=41,created_at=self.earlier,
                                                       conclusion=self.result))
                return value
        http=Sample(stamp='2026-11-24T11:23:00Z')
        row=observe(target,[],NOW,http)
        self.assertTrue(row['execution']['latest_step_check']['no_sample'])
        self.assertEqual(row['execution']['latest_collection']['id'],41)
        self.assertEqual(row['status'],'checked',row['reasons'])
        http.result='failure'
        self.assertEqual(observe(target,[],NOW,http)['status'],'attention')
        http.result='success'
        http.earlier='2026-11-20T10:00:00Z'
        self.assertTrue(observe(target,[],NOW,http)['execution']['due_unobserved'])

    def test_document_retry_shows_original_time_and_keeps_failures_visible(self):
        class Documents(HTTP):
            errors=[]
            def request(self,method,path,**kwargs):
                value=super().request(method,path,**kwargs)
                if kwargs.get('public'):
                    item=dict(name='CRTC proceedings',checked=self.stamp,retry_note='Retry blocked')
                    value.update(documents={'crtc':item},errors=self.errors)
                return value
        target=dict(TARGET,repo='jsdyer/documenttrail')
        http=Documents()
        row=observe(target,[],NOW,http)
        self.assertEqual(row['status'],'limited')
        self.assertEqual(row['output']['blocked_retries'],[dict(name='CRTC proceedings',checked=http.stamp)])
        http.errors=['failed']
        self.assertEqual(observe(target,[],NOW,http,row)['status'],'attention')

    def test_only_verified_crtc_denials_can_select_document_recovery(self):
        class Documents(HTTP):
            def request(self,method,path,**kwargs):
                value=super().request(method,path,**kwargs)
                if kwargs.get('public'):
                    denied='HTTP Error 403: Forbidden'
                    gone='HTTP Error 404: Not Found'
                    value.update(documents={key:dict(name='Restricted',checked=self.stamp,error=code)
                        for key,code in [('wireless-code',denied),('internet-code',gone),
                                         ('crtc-intervene',denied),('unrelated',denied)]},
                        errors=['wireless-code · '+denied,'internet-code · '+gone,'unrelated · '+denied])
                return value
        row=observe(dict(TARGET,repo='jsdyer/documenttrail'),[],NOW,Documents())
        self.assertEqual(row['status'],'attention')
        self.assertTrue(row['output']['source_status_error'])
        self.assertEqual(row['output']['crtc_blocked'],['wireless-code'])

    def test_highwayframe_fresh_overall_date_cannot_clear_a_retained_list(self):
        class Cameras(HTTP):
            retained=True
            def request(self,method,path,**kwargs):
                value=super().request(method,path,**kwargs)
                if kwargs.get('public'):
                    value['areas']={k:dict(retained=self.retained if k=='ns' else False,retrieved=self.stamp)
                                    for k in 'bc van surrey toronto calgary ns nl'.split()}
                return value
        target=dict(TARGET,repo='jsdyer/highwayframe')
        http=Cameras()
        row=observe(target,[],NOW,http)
        self.assertEqual(row['status'],'attention')
        self.assertEqual(row['output']['retained_areas'],['Nova Scotia'])
        self.assertEqual(row['output']['retained_checks'][0]['checked_at'],http.stamp)
        http.retained=False
        self.assertEqual(observe(target,[],NOW,http,row)['status'],'checked')
        http.retained=None
        self.assertEqual(observe(target,[],NOW,http)['status'],'attention')

    def test_regulator_pause_is_separate_from_late_or_failed_checks(self):
        class Registers(HTTP):
            def request(self, method, path, **kwargs):
                result = super().request(method, path, **kwargs)
                if kwargs.get('public'):
                    result.update(self.doc)
                return result
        target = dict(TARGET, repo='jsdyer/gamblingregulatorwatch')
        http = Registers()
        receipt = dict(since='2026-11-23', register_checked_at='2026-11-23T11:00:00Z',
                       warnings_checked_at='2026-11-22')
        http.doc = dict(source_checks={'mga':http.stamp}, failed_sources=[],
                        failed_notice_indexes=[], failed_warning_lists=[],
                        paused_sources=dict(tobique=dict(receipt, note='private diagnostic')))
        row = observe(target, [], NOW, http)
        self.assertEqual(row['status'], 'checked')
        self.assertEqual(row['output']['paused_sources'], [dict(receipt, name='Tobique')])
        self.assertNotIn('private diagnostic', str(row))
        self.assertFalse(row['output']['retained_checks'])
        original = http.doc
        for conflict in [dict(source_checks={'tobique':http.stamp}),
                         dict(failed_warning_lists=['tobique']),
                         dict(independent_checks={'tobique':{}}), dict(paused_sources=None),
                         dict(paused_sources={'other':receipt}),
                         dict(paused_sources={'tobique':dict(receipt, since='2026-11-25')}),
                         dict(paused_sources={'tobique':dict(receipt, warnings_checked_at='2026-11-24')})]:
            http.doc = {**original, **conflict}
            self.assertTrue(observe(target, [], NOW, http)['output']['source_status_error'])

    def test_regulator_partial_refresh_names_earlier_registers_and_detects_recovery(self):
        class Registers(HTTP):
            failed = ['mgcb', 'acma']
            notices = ['private diagnostic']
            def request(self, method, path, **kwargs):
                result = super().request(method, path, **kwargs)
                if kwargs.get('public'):
                    result.update(failed_sources=self.failed, source_checks={'mgcb':self.stamp},
                                  independent_checks={'mgcb':dict(kind='partial',checked_at='2026-11-24T11:55:00Z')},
                                  failed_notice_indexes=self.notices, failed_warning_lists=[])
                return result
        target = dict(TARGET, repo='jsdyer/gamblingregulatorwatch')
        http = Registers()
        row = observe(target, [], NOW, http)
        self.assertEqual(row['status'], 'attention')
        self.assertEqual(row['output']['retained_checks'], [dict(area='Michigan', checked_at=http.stamp,
                                                                partial_review_at='2026-11-24T11:55:00Z')])
        self.assertEqual([s['name'] for s in row['output']['sources']], ['Australia', 'Notice indexes'])
        self.assertNotIn('private diagnostic', str(row))
        http.failed = http.notices = []
        current = observe(target, [], NOW, http, row)
        self.assertEqual(current['status'], 'checked')
        self.assertFalse(current['output']['retained_checks'])
        http.failed = None
        self.assertTrue(observe(target, [], NOW, http, current)['output']['source_status_error'])


    def test_direct_register_check_does_not_clear_automated_failure(self):
        from report_outcomes import regulator_coverage
        stamp = '2026-11-24T10:00:00Z'
        note = dict(kind='direct', checked_at=stamp, note='private diagnostic')
        doc = dict(source_checks={'mgcb':stamp}, failed_sources=['mgcb'], failed_notice_indexes=[],
                   failed_warning_lists=[], independent_checks={'mgcb':note})
        row = regulator_coverage(doc, NOW)
        self.assertEqual(row['retained_areas'], ['Michigan'])
        self.assertEqual(row['retained_checks'][0]['independent_checked_at'],stamp)
        self.assertNotIn('private diagnostic',str(row))
        note['checked_at'] = '2026-11-24T09:00:00Z'
        with self.assertRaises(ValueError):
            regulator_coverage(doc, NOW)

    def test_certificate_gap_does_not_discredit_the_roster(self):
        from report_outcomes import regulator_coverage
        item=dict(licence_id='OGL/2023/174/0082', state='unavailable', attempted='2026-11-24', reason='private text')
        doc=dict(source_checks={'cga':'2026-11-24T10:00:00Z'}, failed_sources=[], failed_notice_indexes=[],
                 failed_warning_lists=[], certificate_checks=[item])
        r=regulator_coverage(doc,NOW)
        self.assertFalse(r['retained_areas'])
        self.assertEqual(r['sources'][0]['status'],'failed')
        self.assertNotIn('private text', str(r))
        item['state']='verified'
        self.assertFalse(regulator_coverage(doc,NOW)['sources'])

    def test_failed_collector_and_recent_snapshot_are_both_visible(self):
        row=observe(TARGET,TOOLS,NOW,HTTP(result='failure'))
        self.assertEqual(row['execution']['latest_refresh']['conclusion'],'failure')
        self.assertEqual(row['output']['status'],'recent')
        self.assertEqual(row['status'],'attention')

    def test_successful_pages_push_does_not_erase_failed_collector(self):
        class PushAfterFailure(HTTP):
            def request(self,method,path,**kwargs):
                result=super().request(method,path,**kwargs)
                if '/runs?' in path:
                    result['workflow_runs'][0]['conclusion']='failure'
                    result['workflow_runs'].insert(0,{'id':43,'created_at':'2026-11-24T11:40:00Z','head_branch':'main','status':'completed','conclusion':'success','event':'push'})
                return result
        row=observe(TARGET,TOOLS,NOW,PushAfterFailure())
        self.assertEqual(row['execution']['latest']['conclusion'],'success')
        self.assertEqual(row['execution']['latest_refresh']['conclusion'],'failure')
        self.assertEqual(row['status'],'attention')

        check_only={k:v for k,v in TARGET.items() if k!='freshness'}
        audit=observe(check_only,[],NOW,PushAfterFailure())
        self.assertEqual(audit['status'],'workflow_only')
        self.assertEqual(audit['execution']['latest_refresh']['conclusion'],'failure')
        class NewAudit(PushAfterFailure):
            def request(self,method,path,**kwargs):
                result=super().request(method,path,**kwargs)
                if '/runs?' in path:
                    result['workflow_runs'][0].update(status='in_progress',conclusion=None)
                return result
        self.assertEqual(observe(check_only,[],NOW,NewAudit())['status'],'running')

    def test_pending_retry_is_not_described_as_a_successful_build(self):
        row = observe(TARGET, TOOLS, NOW, HTTP(result='failure'))
        execution = row['execution']
        execution['latest_collection'] = execution['latest']
        execution['collection_result'] = 'failure'
        execution['latest'] = dict(id=43, status='in_progress', conclusion=None)
        status, reasons = classify(row)
        self.assertEqual(status, 'attention')
        self.assertIn('in progress', ' '.join(reasons))
        self.assertNotIn('successful', ' '.join(reasons))

    def test_missing_due_run_is_visible_even_if_a_push_has_succeeded(self):
        class PushOnly(HTTP):
            def request(self,method,path,**kwargs):
                result=super().request(method,path,**kwargs)
                if '/runs?' in path:result['workflow_runs'][0]['event']='push'
                return result
        row=observe(TARGET,TOOLS,NOW,PushOnly())
        self.assertTrue(row['execution']['due_unobserved'])
        self.assertEqual(row['status'],'attention')
        check_only={k:v for k,v in TARGET.items() if k!='freshness'}
        row=observe(check_only,TOOLS,NOW,PushOnly())
        self.assertFalse(row['execution']['due_unobserved'])
        self.assertEqual(row['status'],'workflow_only')

    def test_successful_workflow_does_not_hide_overdue_output(self):
        row=observe(TARGET,TOOLS,NOW,HTTP(stamp='2026-11-20T11:35:00Z'))
        self.assertEqual(row['execution']['latest']['conclusion'],'success')
        self.assertEqual(row['output']['status'],'stale')
        self.assertEqual(row['status'],'attention')

    def test_first_scheduled_occurrence_after_creation_uses_normal_grace(self):
        class NewWorkflow(HTTP):
            def request(self, method, path, **kwargs):
                result = super().request(method, path, **kwargs)
                if path.endswith('/refresh.yml'):
                    result['created_at'] = '2026-11-24T11:25:00Z'
                    result['updated_at'] = '2026-11-24T12:15:00Z'
                if '/runs?' in path:
                    result['workflow_runs'][0]['event'] = 'push'
                return result

        for steps in ([], ['Download source']):
            target = dict(TARGET, collection_steps=steps)
            before = observe(target, TOOLS, NOW + dt.timedelta(minutes=29, seconds=59), NewWorkflow())
            self.assertIsNone(before['execution']['due_at'])
            self.assertFalse(before['execution']['due_unobserved'])
            self.assertEqual(before['status'], 'limited')
            first_due = observe(target, TOOLS, NOW + dt.timedelta(minutes=30), NewWorkflow())
            self.assertEqual(first_due['execution']['due_at'], '2026-11-24T12:00:00Z')
            self.assertTrue(first_due['execution']['due_unobserved'])
            self.assertEqual(first_due['status'], 'attention')
            failed = observe(target, TOOLS, NOW, NewWorkflow(result='failure'))
            self.assertEqual(failed['status'], 'attention')
            self.assertFalse(failed['execution']['due_unobserved'])

    def test_unchanged_and_zero_counts_are_valid_without_fabricated_changes(self):
        http=HTTP(count=0)
        row=observe(TARGET,TOOLS,NOW,http)
        self.assertEqual(row['counts'][0]['value'],0)
        self.assertEqual(row['status'],'checked')
        self.assertEqual(len([c for c in http.calls if c[2].get('public')]),1)
        before=assemble([row],NOW)
        after=assemble([row],NOW+dt.timedelta(hours=1),before)
        self.assertEqual(after['changes'],[])
        self.assertEqual(len(after['history']),2)

    def test_date_only_precision_does_not_claim_individual_run_verification(self):
        target=copy.deepcopy(TARGET);target['freshness'][0]['precision']='date'
        row=observe(target,TOOLS,NOW,HTTP(stamp='2026-11-24'))
        self.assertEqual(row['output']['run_alignment'],'date_only')
        self.assertEqual(row['status'],'checked')

    def test_recent_output_before_successful_run_is_only_limited_evidence(self):
        row=observe(TARGET,TOOLS,NOW,HTTP(stamp='2026-11-24T11:00:00Z'))
        self.assertEqual(row['output']['status'],'recent')
        self.assertEqual(row['output']['run_alignment'],'predates_success')
        self.assertEqual(row['status'],'limited')

    def test_missing_field_and_invalid_count_are_not_a_passing_output(self):
        row=observe(TARGET,TOOLS,NOW,HTTP(stamp='invalid',count='many'))
        self.assertEqual(row['output']['status'],'unavailable')
        self.assertEqual(row['counts'][0]['error'],'count_missing_or_invalid')
        self.assertEqual(row['status'],'attention')

    def test_recovery_and_changed_counts_appear_in_observation_history(self):
        bad=observe(TARGET,TOOLS,NOW,HTTP(result='failure',count=4))
        good=observe(TARGET,TOOLS,NOW,HTTP(count=6))
        report=assemble([good],NOW,assemble([bad],NOW-dt.timedelta(hours=1)))
        change=report['changes'][0]
        self.assertEqual(change['before']['status'],'attention')
        self.assertEqual(change['after']['status'],'checked')
        self.assertEqual(change['after']['counts'][0]['value'],6)

    def test_another_failed_run_is_recorded_even_when_status_and_counts_match(self):
        before=observe(TARGET,TOOLS,NOW,HTTP(result='failure',count=4))
        after=copy.deepcopy(before)
        for key in ('latest','latest_refresh'):
            after['execution'][key].update(id=43,attempt=1)
        report=assemble([after],NOW,assemble([before],NOW-dt.timedelta(hours=1)))
        self.assertEqual(len(report['changes']),1)
        change=report['changes'][0]
        self.assertEqual(change['before']['status'],change['after']['status'])
        self.assertEqual(change['after']['latest_id'],43)
        self.assertEqual(change['after']['latest_result'],'failure')
        retry=copy.deepcopy(after)
        for key in ('latest','latest_refresh'):
            retry['execution'][key]['attempt']=2
        self.assertEqual(len(assemble([retry],NOW,report)['changes']),1)

    def test_reviewed_non_data_workflow_is_explicitly_workflow_only(self):
        target={k:v for k,v in TARGET.items() if k!='freshness'}
        row=observe(target,TOOLS,NOW,HTTP())
        self.assertEqual(row['output']['status'],'not_configured')
        self.assertEqual(row['status'],'workflow_only')

    def test_corporate_regional_fallback_and_recovery_are_visible(self):
        class Regional(HTTP):
            retained = True
            def request(self, method, path, **kwargs):
                if path.endswith('/regional.json'):
                    return dict(alberta=dict(retained=False), quebec=dict(retained=self.retained, checked='2026-11-20'),
                                money=dict(retained=False), diagnostic='private detail')
                return super().request(method, path, **kwargs)
        target = dict(TARGET, repo='jsdyer/corporateghosts', workflow='pages.yml')
        http = Regional()
        row = observe(target, TOOLS, NOW, http)
        self.assertEqual(row['status'], 'attention')
        self.assertIn('Using earlier records for Québec co-operatives', row['reasons'])
        self.assertEqual(row['output']['retained_checks'], [dict(area='Québec co-operatives', checked_at='2026-11-20')])
        self.assertNotIn('private detail', str(row))
        http.retained = False
        recovered = observe(target, TOOLS, NOW, http, row)
        self.assertEqual(recovered['output']['retained_areas'], [])
        self.assertNotEqual(recovered['status'], 'attention')
        http.retained = 'false'
        self.assertTrue(observe(target, TOOLS, NOW, http, recovered)['output']['source_status_error'])

    def test_new_regional_sources_report_retention_then_recovery(self):
        class Sources(HTTP):
            retained = True
            def request(self, method, path, **kwargs):
                stamp = '2026-11-20T12:00:00Z'
                if path.endswith('/quebec-status.json'):
                    return dict(retained=self.retained, checked_at=stamp)
                if path.endswith('/coverage/status.json'):
                    return dict(sk_retained=False, sk_checked_at=stamp, nb_retained=self.retained, nb_checked_at=stamp)
                if path.endswith('/waitatlas/data/status.json'):
                    return dict(retained_sources=['ab','nb','nl','on','sk'] if self.retained else [],
                                sources=[dict(id=k, retained=self.retained, checked_at=stamp) for k in ('ab','nb','nl','on','sk')])
                return super().request(method, path, **kwargs)
        for repo, expected in [('dincompare',['New Brunswick']), ('inspectiontrail',['Québec food convictions']),
                               ('waitatlas',['Alberta','New Brunswick','Newfoundland and Labrador','Ontario','Saskatchewan'])]:
            http = Sources()
            target = dict(TARGET, repo='jsdyer/'+repo)
            row = observe(target, TOOLS, NOW, http)
            self.assertEqual(row['status'], 'attention')
            self.assertEqual([item['area'] for item in row['output']['retained_checks']], expected)
            http.retained = False
            recovered = observe(target, TOOLS, NOW, http, row)
            self.assertEqual(recovered['output']['retained_areas'], [])
            self.assertNotEqual(recovered['status'], 'attention')
            http.retained = 'false'
            self.assertTrue(observe(target, TOOLS, NOW, http, recovered)['output']['source_status_error'])

    def test_independent_check_must_match_saved_file(self):
        import report_outcomes
        source = dict(id='qc', checked_at='2026-11-20T12:00:00Z', url='https://example.org/data', sha256='a'*64)
        receipt = dict(at='2026-11-21T12:00:00Z', url=source['url'], sha256=source['sha256'])
        source['independent_check'] = receipt
        doc = dict(retained_sources=['qc'], sources=[source])
        def check():
            return report_outcomes.retained_checks(doc, {'qc':'Québec'}, NOW)[0]
        self.assertEqual(check()['independent_checked_at'], receipt['at'])
        receipt['sha256'] = 'b'*64
        self.assertNotIn('independent_checked_at', check())

    def test_wait_atlas_keeps_the_actual_quebec_check_date(self):
        class Waits(HTTP):
            retained = True
            def request(self, method, path, **kwargs):
                result = super().request(method, path, **kwargs)
                if path.endswith('/waitatlas/data/status.json'):
                    result.update(retained_sources=['qc'] if self.retained else [],
                                  sources=[dict(id='qc', retained=self.retained,
                                                checked_at='2026-11-20T12:00:00Z', warning='private detail')])
                return result
        target = dict(TARGET, repo='jsdyer/waitatlas')
        http = Waits()
        row = observe(target, TOOLS, NOW, http)
        self.assertEqual(row['status'], 'attention')
        self.assertEqual(row['output']['retained_checks'], [
            dict(area='Québec', checked_at='2026-11-20T12:00:00Z')])
        self.assertNotIn('private detail', str(row))
        http.retained = False
        self.assertNotEqual(observe(target, TOOLS, NOW, http, row)['status'], 'attention')

    def test_retained_child_care_sources_are_named_without_copying_provider_errors(self):
        class Directories(HTTP):
            def request(self,method,path,**kwargs):
                result=super().request(method,path,**kwargs)
                if kwargs.get('public'):
                    result.update(retained_sources=['yt','nu'],check_error='private diagnostic')
                return result
        row=observe(dict(TARGET,repo='jsdyer/carecompass'),TOOLS,NOW,Directories())
        self.assertEqual(row['status'],'attention')
        self.assertIn('Yukon, Nunavut',row['reasons'][0])
        self.assertNotIn('private diagnostic',str(row))

    def test_care_review_dates_do_not_clear_retention_or_staleness(self):
        class Directories(HTTP):
            review = '2026-11-24T04:15:00-07:00'
            def request(self, method, path, **kwargs):
                result = super().request(method, path, **kwargs)
                if kwargs.get('public'):
                    result.update(retained_sources=['yt','nu'], sources=[
                        dict(id='nu', checked_at=self.stamp, indexed_review_at=self.review,
                             check_error='private diagnostic'),
                        dict(id='yt', checked_at='2026-11-24T10:00:00Z',
                             independent_checked_at='2026-11-24T10:00:00+00:00'),
                        dict(id='bc', checked_at='2026-11-24T11:00:00Z')])
                return result
        target = dict(TARGET, repo='jsdyer/carecompass')
        http = Directories(stamp='2026-11-20T11:00:00Z')
        row = observe(target, TOOLS, NOW, http)
        self.assertEqual(row['status'], 'attention')
        self.assertEqual(row['output']['status'], 'stale')
        self.assertEqual(row['output']['retained_checks'], [
            dict(area='Yukon', checked_at='2026-11-24T10:00:00Z', independent_checked_at='2026-11-24T10:00:00Z'),
            dict(area='Nunavut', checked_at=http.stamp, indexed_review_at='2026-11-24T11:15:00Z')])
        self.assertNotIn('private diagnostic', str(row))
        http.review = '2026-11-24T11:30:00Z'
        newer = observe(target, TOOLS, NOW, http, row)
        report = assemble([newer], NOW, assemble([row], NOW))
        self.assertEqual(report['changes'][0]['after']['retained_checks'][1]['indexed_review_at'], http.review)
        http.review = '2027-01-01T00:00:00Z'
        invalid = observe(target, TOOLS, NOW, http)
        self.assertTrue(invalid['output']['source_status_error'])
        self.assertIn('Yukon, Nunavut', invalid['reasons'][0])
        self.assertNotIn('retained_checks', invalid['output'])

    def test_cached_counts_keep_their_read_time_and_new_runs_force_recheck(self):
        target=copy.deepcopy(TARGET);target['crons']=['0 0 * * *']
        first=observe(target,TOOLS,NOW,HTTP(count=5))
        http=HTTP(count=99)
        second=observe(target,TOOLS,NOW+dt.timedelta(hours=1),http,first)
        self.assertTrue(second['output']['checks'][0]['cached'])
        self.assertEqual(second['counts'][0]['value'],5)
        self.assertEqual(second['counts'][0]['read_at'],wd.stamp(NOW))
        self.assertFalse(any(c[2].get('public') for c in http.calls))
        class NewRun(HTTP):
            def request(self,method,path,**kwargs):
                result=super().request(method,path,**kwargs)
                if '/runs?' in path:result['workflow_runs'][0]['id']=43
                return result
        third=observe(target,TOOLS,NOW+dt.timedelta(hours=1),NewRun(count=7),second)
        self.assertFalse(third['output']['checks'][0]['cached'])
        self.assertEqual(third['counts'][0]['value'],7)

    def test_api_permission_error_does_not_hide_published_evidence(self):
        class Restricted(HTTP):
            def request(self,method,path,**kwargs):
                if not kwargs.get('public'):raise wd.SafeError('permission_denied',403)
                return super().request(method,path,**kwargs)
        row=observe(TARGET,TOOLS,NOW,Restricted())
        self.assertEqual(row['execution']['error'],'permission_denied')
        self.assertEqual(row['output']['status'],'recent')
        self.assertEqual(row['status'],'attention')

class StepEvidence(HTTP):
    def __init__(self, latest_step='skipped', refresh_step='failure', latest_result='success', **kwargs):
        super().__init__(**kwargs)
        self.latest_step,self.refresh_step,self.latest_result=latest_step,refresh_step,latest_result
    def request(self,method,path,**kwargs):
        result=super().request(method,path,**kwargs)
        if '/runs?' in path:
            result['workflow_runs'][0]['conclusion']='failure' if self.refresh_step=='failure' else 'success'
            result['workflow_runs'].insert(0,{'id':43,'created_at':'2026-11-24T11:40:00Z','head_branch':'main','status':'completed','conclusion':self.latest_result,'event':'push'})
        if '/jobs?' in path:
            step=self.latest_step if '/43/' in path else self.refresh_step
            return {'jobs':[{'steps':[{'name':'Download source','conclusion':step}]}]}
        return result

class ReviewedOutcomeTests(unittest.TestCase):
    def target(self):
        target=copy.deepcopy(TARGET);target['collection_steps']=['Download source'];return target
    def test_skipped_build_does_not_clear_failed_collection(self):
        row=observe(self.target(),TOOLS,NOW,StepEvidence())
        self.assertEqual(row['status'],'attention')
        self.assertEqual(row['execution']['latest_collection']['id'],42)
        self.assertIn('collection was skipped',' '.join(row['reasons']))
    def test_successful_deploy_job_does_not_clear_a_failed_workflow(self):
        class Partial(StepEvidence):
            def request(self,method,path,**kwargs):
                result=super().request(method,path,**kwargs)
                if '/43/jobs?' in path:
                    result['jobs'].append(dict(id=81,name='Deploy',conclusion='success'))
                return result
        row=observe(self.target(),TOOLS,NOW,Partial(latest_result='failure'))
        self.assertEqual(row['execution']['passed_deploy_job'],81)
        self.assertEqual(row['status'],'attention')

    def test_download_success_is_kept_when_a_later_job_step_fails(self):
        class BrowserFailure(StepEvidence):
            def request(self,method,path,**kwargs):
                result=super().request(method,path,**kwargs)
                if '/runs?' in path:
                    result['workflow_runs'][1]['conclusion']='failure'
                return result
        for stamp, status in [('2026-11-24T11:41:00Z','checked'),('2026-11-24T11:00:00Z','limited')]:
            with self.subTest(stamp=stamp):
                row=observe(self.target(),TOOLS,NOW,BrowserFailure(refresh_step='success',stamp=stamp))
                self.assertEqual(row['execution']['latest_collection']['conclusion'],'failure')
                self.assertEqual(row['execution']['collection_result'],'success')
                self.assertEqual(row['status'],status)
    def test_verified_collection_on_push_can_recover_and_satisfy_due_time(self):
        row=observe(self.target(),TOOLS,NOW,StepEvidence(latest_step='success',stamp='2026-11-24T11:41:00Z'))
        self.assertEqual(row['status'],'checked')
        self.assertEqual(row['execution']['latest_collection']['id'],43)
        self.assertFalse(row['execution']['due_unobserved'])
    def test_deployment_retry_compares_output_with_the_reused_collection_step(self):
        class DeployRetry(HTTP):
            def request(self,method,path,**kwargs):
                result=super().request(method,path,**kwargs)
                if '/runs?' in path:
                    result['workflow_runs'][0].update(run_started_at='2026-11-24T11:55:00Z',run_attempt=2)
                if '/jobs?' in path:
                    return {'jobs':[{'steps':[{'name':'Download source','conclusion':'success','started_at':'2026-11-24T11:30:00Z'}]}]}
                return result
        row=observe(self.target(),TOOLS,NOW,DeployRetry())
        self.assertEqual(row['execution']['latest']['at'],'2026-11-24T11:55:00Z')
        self.assertEqual(row['execution']['collection_started_at'],'2026-11-24T11:30:00Z')
        self.assertEqual(row['output']['run_alignment'],'at_or_after_start')
        self.assertEqual(row['status'],'checked')
        older=observe(self.target(),TOOLS,NOW,DeployRetry(stamp='2026-11-24T11:00:00Z'))
        self.assertEqual(older['status'],'limited')
        later=observe(self.target(),TOOLS,NOW+dt.timedelta(hours=1),DeployRetry())
        self.assertTrue(later['execution']['due_unobserved'])
    def test_repeated_collection_can_satisfy_due_time_but_deployment_retry_cannot(self):
        class Retry(HTTP):
            def __init__(self,source_start):
                super().__init__(stamp=source_start);self.source_start=source_start
            def request(self,method,path,**kwargs):
                result=super().request(method,path,**kwargs)
                if '/runs?' in path:
                    result['workflow_runs'][0].update(created_at='2026-11-24T10:30:00Z',run_started_at='2026-11-24T11:55:00Z',run_attempt=2)
                if '/jobs?' in path:
                    return {'jobs':[{'steps':[{'name':'Download source','conclusion':'success','started_at':self.source_start}]}]}
                return result
        old=observe(self.target(),TOOLS,NOW,Retry('2026-11-24T10:30:00Z'))
        self.assertTrue(old['execution']['due_unobserved'])
        new=observe(self.target(),TOOLS,NOW,Retry('2026-11-24T11:55:05Z'))
        self.assertFalse(new['execution']['due_unobserved'])
        self.assertEqual(new['status'],'checked')
    def test_continue_on_error_does_not_hide_failed_source_step(self):
        row=observe(self.target(),TOOLS,NOW,StepEvidence(latest_step='failure'))
        self.assertEqual(row['status'],'attention')
        self.assertIn('collection steps failed',' '.join(row['reasons']))
    def test_missing_step_details_are_not_confirmation_of_collection(self):
        row=observe(self.target(),TOOLS,NOW,HTTP())
        self.assertNotEqual(row['status'],'checked')
        self.assertTrue(row['execution']['collection_unconfirmed'])
    def test_failed_collector_push_between_skipped_build_and_old_dispatch_is_not_lost(self):
        class InterveningPush(StepEvidence):
            def request(self,method,path,**kwargs):
                result=super().request(method,path,**kwargs)
                if '/runs?' in path:
                    result['workflow_runs'].insert(1,{'id':44,'created_at':'2026-11-24T11:38:00Z','head_branch':'main','status':'completed','conclusion':'failure','event':'push'})
                if '/44/jobs?' in path:
                    return {'jobs':[{'steps':[{'name':'Download source','conclusion':'failure'}]}]}
                return result
        row=observe(self.target(),TOOLS,NOW,InterveningPush(refresh_step='success'))
        self.assertEqual(row['status'],'attention')
        self.assertEqual(row['execution']['latest_collection']['id'],44)
        self.assertFalse(row['execution']['due_unobserved'])
    def test_skipped_manual_build_does_not_satisfy_collection_schedule(self):
        row=observe(self.target(),TOOLS,NOW,StepEvidence(latest_step='skipped',refresh_step='skipped'))
        self.assertTrue(row['execution']['due_unobserved'])
        self.assertEqual(row['status'],'attention')
        self.assertIn('A workflow ran',row['reasons'][0])

    def test_new_step_names_limit_verification_without_claiming_a_missed_run(self):
        target = self.target()
        target['collection_steps'].append('Check Toronto')
        class EarlierWorkflow(HTTP):
            def request(self, method, path, **kwargs):
                result = super().request(method, path, **kwargs)
                if '/jobs?' in path:
                    return {'jobs':[{'steps':[{'name':'Download source', 'conclusion':'success'}]}]}
                return result
        row = observe(target, TOOLS, NOW, EarlierWorkflow())
        self.assertEqual(row['status'], 'limited')
        self.assertFalse(row['execution']['due_unobserved'])
        self.assertIsNone(row['execution']['latest_collection'])
        self.assertIn('Check Toronto', row['reasons'][0])
        later = observe(target, TOOLS, NOW + dt.timedelta(hours=1), EarlierWorkflow())
        self.assertTrue(later['execution']['due_unobserved'])
        self.assertNotIn('incomplete_due_check', later['execution'])
        stale = observe(target, TOOLS, NOW, EarlierWorkflow(stamp='2026-11-20T10:00:00Z'))
        self.assertEqual(stale['status'], 'attention')
        self.assertIn('Published check stale', stale['reasons'])
        missing = observe(target, TOOLS, NOW, StepEvidence(refresh_step='success'))
        self.assertEqual(missing['status'], 'limited')
        self.assertEqual(missing['execution']['incomplete_due_check']['run']['id'], 42)
        self.assertIn('Check Toronto', missing['reasons'][0])
        failed = observe(target, TOOLS, NOW, StepEvidence(refresh_step='failure'))
        self.assertEqual(failed['status'], 'attention')
        self.assertEqual(failed['execution']['collection_result'], 'failure')

    def test_shared_api_limit_stops_report_but_public_limit_is_local(self):
        from threading import Event
        from unittest.mock import patch
        from report_outcomes import ReportHTTP
        class Limited:
            def request(self, *args, **kwargs):
                raise wd.SafeError('rate_limited', 429, NOW)
        stop = Event()
        client = ReportHTTP(Limited(), stop)
        with self.assertRaises(wd.SafeError):
            client.request('GET', 'https://coolcode.ca/example/', public=True)
        self.assertFalse(stop.is_set())
        with patch('builtins.print') as log, self.assertRaisesRegex(RuntimeError, 'Incomplete observation'):
            observe(self.target(), TOOLS, NOW, client)
        self.assertIn(wd.stamp(NOW), log.call_args.args[0])
        self.assertTrue(stop.is_set())
        with self.assertRaisesRegex(RuntimeError, 'stopped'):
            client.request('GET', '/repos/jsdyer/example')

    def test_completed_steps_reused_only_for_same_review_and_attempt(self):
        from report_outcomes import previous_steps
        target = self.target()
        row = observe(target, [], NOW, StepEvidence(latest_step='success'))
        latest = row['execution']['latest']
        names = target['collection_steps']
        self.assertEqual(previous_steps(row, latest, names, None)['status'], 'success')
        self.assertIsNone(previous_steps(row, dict(latest, attempt=2), names, None))
        self.assertIsNone(previous_steps(row, latest, names + ['Another source'], None))
        self.assertIsNone(previous_steps(row, latest, names, 'Save verified capture'))

    def test_manual_refresh_rechecks_live_output_and_runs_but_reuses_identical_attempt(self):
        target = self.target()
        first = observe(target, TOOLS, NOW, StepEvidence(latest_step='success', count=3))
        http = StepEvidence(latest_step='success', count=9)
        result = observe(target, TOOLS, NOW, http, first, fresh=True)
        self.assertEqual(result['counts'][0]['value'], 9)
        self.assertFalse(result['output']['checks'][0]['cached'])
        self.assertTrue(any('/runs?' in path for _,path,_ in http.calls))
        self.assertFalse(any('/jobs?' in path for _,path,_ in http.calls))

        class Rerun(StepEvidence):
            def request(self, method, path, **kwargs):
                payload = super().request(method, path, **kwargs)
                if '/runs?' in path:
                    payload['workflow_runs'][0]['run_attempt'] = 2
                return payload
        repeated = Rerun(latest_step='failure', latest_result='failure')
        failed = observe(target, TOOLS, NOW, repeated, first, fresh=True)
        self.assertTrue(any('/43/jobs?' in path for _,path,_ in repeated.calls))
        self.assertEqual(failed['execution']['collection_result'], 'failure')
        self.assertEqual(failed['status'], 'attention')

    def test_daily_edition_requires_matching_status_and_successful_save(self):
        target = self.target()
        target.update(repo='jsdyer/researchgrants', workflow='pages.yml')
        target['freshness'][0].update(url='https://coolcode.ca/researchgrants/data/index.json',
                                      max_age_seconds=172800)

        class Daily(StepEvidence):
            save = 'success'
            save_name = 'Save verified capture'
            mismatch = False

            def request(self, method, path, **kwargs):
                if '/contents/' in path:
                    self.assert_path = path
                    data = json.dumps(dict(checked_at=self.stamp, count=int(self.mismatch))).encode()
                    return dict(encoding='base64', content=base64.b64encode(data).decode())
                value = super().request(method, path, **kwargs)
                if '/jobs?' in path:
                    value['jobs'][0]['steps'].append(dict(name=self.save_name, conclusion=self.save))
                return value

        http = Daily(latest_step='success', stamp='2026-11-24T08:00:00Z')
        row = observe(target, [], NOW, http)
        self.assertEqual(http.assert_path, '/repos/jsdyer/researchgrants/contents/web/data/index.json?ref=main')
        self.assertEqual(row['execution']['next_schedule'], '2026-11-24T13:00:00Z')
        self.assertEqual(row['output']['run_alignment'], 'same_day_edition')
        self.assertEqual(row['output']['checks'][0]['timestamp'], http.stamp)
        self.assertEqual(row['status'], 'checked')
        for name in ('pollutantledger','saraatlas','terminalpulse','occurrenceatlas'):
            other=copy.deepcopy(target)
            other['repo']='jsdyer/'+name
            path='data/index.json'
            if name=='occurrenceatlas':
                other['workflow']='refresh-feature.yml'
                path='pipeline-incidents/status.json'
                http.save_name='Publish checked records'
            other['freshness'][0]['url']=f'https://coolcode.ca/{name}/{path}'
            self.assertEqual(observe(other,[],NOW,http)['status'],'checked')
            http.mismatch=True
            self.assertEqual(observe(other,[],NOW,http)['status'],'limited')
            http.mismatch=False
        http.save_name='Save verified capture'
        ballot = copy.deepcopy(target)
        ballot['repo'] = 'jsdyer/ballothistory'
        ballot['freshness'][0]['url'] = 'https://coolcode.ca/ballothistory/data/index.json'
        self.assertEqual(observe(ballot, [], NOW, http)['status'], 'checked')
        burst = copy.deepcopy(target)
        burst['repo'] = 'jsdyer/burstboard'
        burst['freshness'][0]['url'] = 'https://coolcode.ca/burstboard/data/status.json'
        self.assertEqual(observe(burst, [], NOW, http)['status'], 'limited')
        http.save_name = 'Save verified catalogue check'
        self.assertEqual(observe(burst, [], NOW, http)['output']['run_alignment'], 'same_day_edition')
        self.assertEqual(http.assert_path, '/repos/jsdyer/burstboard/contents/web/data/status.json?ref=main')
        http.mismatch = True
        self.assertEqual(observe(burst, [], NOW, http)['status'], 'limited')
        http.save_name = 'Save verified capture'
        self.assertEqual(observe(ballot, [], NOW, http)['status'], 'limited')
        self.assertEqual(observe(target, [], NOW, http, previous=row)['status'], 'limited')
        http.mismatch = False
        http.save = 'skipped'
        self.assertEqual(observe(target, [], NOW, http)['status'], 'limited')
        http.save = 'success'
        http.stamp = '2026-11-23T23:59:59Z'
        self.assertEqual(observe(target, [], NOW, http)['status'], 'limited')
        http.stamp = '2026-11-24T08:00:00Z'
        target['freshness'][0]['max_age_seconds'] = 600
        self.assertEqual(observe(target, [], NOW, http)['status'], 'attention')

    def test_permitted_cache_is_explicit_but_cannot_mask_stale_output(self):
        target=copy.deepcopy(TARGET);target['freshness'][0]['cache_max_age_seconds']=7200
        recent=observe(target,TOOLS,NOW,HTTP(stamp='2026-11-24T11:00:00Z'))
        self.assertEqual(recent['output']['run_alignment'],'permitted_cache')
        self.assertEqual(recent['status'],'checked')
        old=observe(target,TOOLS,NOW,HTTP(stamp='2026-11-20T11:00:00Z'))
        self.assertEqual(old['status'],'attention')

    def test_close_retry_can_reuse_a_forecast_but_only_inside_the_collection_gate(self):
        # The fixture collection starts at 11:30, with the report at noon.
        target = copy.deepcopy(TARGET)
        target['freshness'][0].update(cache_max_age_seconds=45*60, max_age_seconds=4*3600)
        for stamp, status in [('11:14:00', 'checked'), ('10:45:01', 'checked'),
                              ('10:44:59', 'limited'), ('07:59:59', 'attention')]:
            with self.subTest(stamp=stamp):
                row = observe(target, TOOLS, NOW, HTTP(stamp=f'2026-11-24T{stamp}Z'))
                self.assertEqual(row['status'], status)
                if status == 'checked':
                    self.assertEqual(row['output']['run_alignment'], 'permitted_cache')

    def test_unreadable_intervening_job_cannot_be_replaced_by_an_older_success(self):
        class MissingJobs(StepEvidence):
            def request(self, method, path, **kwargs):
                if '/42/jobs?' in path:
                    raise wd.SafeError('rate_limited')
                result = super().request(method, path, **kwargs)
                if '/runs?' in path:
                    result['workflow_runs'].append(dict(result['workflow_runs'][-1], id=41, created_at='2026-11-24T11:15:00Z'))
                return result
        http = MissingJobs(refresh_step='success')
        row = observe(self.target(), TOOLS, NOW, http)
        self.assertEqual(row['execution']['unreadable_step_run']['id'], 42)
        self.assertIsNone(row['execution']['latest_collection'])
        self.assertFalse(row['execution']['due_unobserved'])
        self.assertEqual(row['status'], 'limited')
        self.assertIn('rate limited', row['reasons'][0])
        self.assertFalse(any('/41/jobs?' in c[1] for c in http.calls))

    def test_recent_and_retained_sources_are_named_separately(self):
        class SourceTimes(HTTP):
            def request(self, method, path, **kwargs):
                result = super().request(method, path, **kwargs)
                if kwargs.get('public'):
                    result['retained'] = '2026-11-24T09:30:00Z'
                return result
        target = copy.deepcopy(TARGET)
        target['freshness'].append(dict(target['freshness'][0], label='Retained provider', json_path=['retained'], max_age_seconds=86400))
        row = observe(target, TOOLS, NOW, SourceTimes())
        self.assertEqual(row['output']['run_alignment'], 'mixed')
        self.assertEqual(row['output']['older_checks'], ['Retained provider'])
        self.assertEqual(row['status'], 'limited')

    def test_unreadable_output_has_no_run_alignment(self):
        row = observe(TARGET, TOOLS, NOW, HTTP(stamp='invalid'))
        self.assertEqual(row['output']['status'], 'unavailable')
        self.assertNotIn('run_alignment', row['output'])

    def test_missing_reviewed_steps_are_named_and_cannot_hide_a_failure(self):
        target = copy.deepcopy(TARGET)
        target['collection_steps'] = ['Download source', 'Download second source']
        target['crons'] = ['0 0 * * *']
        row = observe(target, TOOLS, NOW, StepEvidence(latest_step='success', refresh_step='skipped'))
        self.assertEqual(row['execution']['latest_step_check']['missing_steps'], ['Download second source'])
        self.assertNotEqual(row['status'], 'checked')
        self.assertIsNone(row['execution']['latest_collection'])
        failed = observe(target, TOOLS, NOW, StepEvidence(latest_step='failure', refresh_step='skipped'))
        self.assertEqual(failed['execution']['collection_result'], 'failure')
        self.assertEqual(failed['status'], 'attention')

    def test_partial_build_names_skipped_step_and_preserves_earlier_result(self):
        class Partial(StepEvidence):
            def request(self, method, path, **kwargs):
                result = super().request(method, path, **kwargs)
                if '/jobs?' in path:
                    result['jobs'][0]['steps'].append({
                        'name': 'Retrieve age estimates',
                        'conclusion': 'skipped' if '/43/' in path else 'success'})
                return result
        target = self.target()
        target['collection_steps'].append('Retrieve age estimates')
        row = observe(target, TOOLS, NOW, Partial(latest_step='success', refresh_step='success'))
        self.assertEqual(row['status'], 'limited')
        self.assertEqual(row['execution']['latest_step_check']['status'], 'partial')
        self.assertEqual(row['execution']['latest_collection']['id'], 42)
        self.assertIn('skipped Retrieve age estimates', row['reasons'][0])
        self.assertIn('2026-11-24 UTC', row['reasons'][0])
        failed = observe(target, TOOLS, NOW, Partial(latest_step='success', refresh_step='failure'))
        self.assertEqual(failed['status'], 'attention')
        self.assertEqual(failed['execution']['collection_result'], 'failure')

    def test_port_coverage_distinguishes_pending_missing_and_retained(self):
        class Ports(HTTP):
            state = 'pending'
            outcome = None
            def request(self, method, path, **kwargs):
                result = super().request(method, path, **kwargs)
                if kwargs.get('public'):
                    result.update(configured_port_count=3, ports=[
                        dict(code='VAN', status='unavailable' if self.state == 'retained' else 'ok'), dict(code='CHT', status='pending'),
                        dict(code='HAL', status=self.state, checked_at=self.stamp, targeted_checked_at=self.stamp)])
                    if self.outcome:
                        result['ports'][-1]['check_outcome'] = self.outcome
                return result
        target = copy.deepcopy(TARGET)
        target['repo'] = 'jsdyer/portwindow'
        target['freshness'][0]['url'] = 'https://coolcode.ca/portwindow/data/status.json'
        http = Ports()
        pending = observe(target, [], NOW, http)
        self.assertEqual(pending['status'], 'checked')
        self.assertIn('Charlottetown', pending['output']['port_coverage']['pending'])
        http.state = 'unavailable'
        missing = observe(target, [], NOW, http, pending)
        self.assertEqual(missing['status'], 'limited')
        self.assertIn('Halifax', missing['reasons'][0])
        http.outcome = 'policy'
        blocked = observe(target, [], NOW, http, missing)
        self.assertEqual(blocked['status'], 'limited')
        self.assertEqual(blocked['output']['port_coverage']['policy'], ['Halifax'])
        self.assertIn('stopped before requesting the schedule', blocked['reasons'][0])
        http.state = 'ok'
        self.assertTrue(observe(target, [], NOW, http, blocked)['output']['source_status_error'])
        http.state = 'retained'
        http.outcome = 'pending'
        retained = observe(target, [], NOW, http, missing)
        self.assertEqual(retained['status'], 'attention')
        self.assertIn('earlier schedules for Halifax', retained['reasons'][0])
        self.assertIn('No readable schedule for Vancouver.', retained['reasons'])
        self.assertEqual(retained['output']['port_coverage']['targeted'][0]['area'], 'Halifax')
        self.assertIn('Halifax', retained['output']['port_coverage']['pending'])
        self.assertNotIn('targeted', missing['output']['port_coverage'])
        http.state = 'unexpected'
        invalid = observe(target, [], NOW, http, retained)
        self.assertTrue(invalid['output']['source_status_error'])
        self.assertEqual(invalid['status'], 'attention')

    def test_workflow_only_verification_on_push_supersedes_old_failed_dispatch(self):
        target = self.target()
        target.pop('freshness')
        row = observe(target, [], NOW, StepEvidence(latest_step='success', refresh_step='failure'))
        self.assertEqual(row['execution']['latest_collection']['id'], 43)
        self.assertEqual(row['execution']['latest_refresh']['conclusion'], 'failure')
        self.assertEqual(row['status'], 'workflow_only')

    def test_partial_source_failure_is_visible_with_successful_workflow(self):
        class Partial(HTTP):
            def request(self,method,path,**kwargs):
                result=super().request(method,path,**kwargs)
                if kwargs.get('public'):result['sources']={'apod':'no usable dated entries','earth':'ok'}
                return result
        target=copy.deepcopy(TARGET);target['freshness'][0]['source_status_path']=['sources']
        row=observe(target,TOOLS,NOW,Partial())
        self.assertEqual(row['status'],'attention')
        self.assertIn('apod',' '.join(row['reasons']))
        self.assertEqual(row['output']['status'],'recent')
    def test_unconfirmed_output_is_reread_after_independent_publication(self):
        target=copy.deepcopy(TARGET);target['crons']=['0 0 * * *']
        first=observe(target,TOOLS,NOW,HTTP(stamp='2026-11-24T10:00:00Z',count=5))
        self.assertEqual(first['status'],'limited')
        row=observe(target,TOOLS,NOW+dt.timedelta(hours=1),HTTP(stamp='2026-11-24T12:30:00Z',count=6),first)
        self.assertFalse(row['output']['checks'][0]['cached'])
        self.assertEqual(row['status'],'checked')
        self.assertEqual(row['counts'][0]['value'],6)

    def test_explicit_fresh_check_rereads_unchanged_metadata(self):
        target=copy.deepcopy(TARGET);target['crons']=['0 0 * * *']
        first=observe(target,TOOLS,NOW,HTTP(count=5))
        http=HTTP(count=9)
        next_row=observe(target,TOOLS,NOW+dt.timedelta(hours=1),http,first,fresh=True)
        self.assertFalse(next_row['output']['checks'][0]['cached'])
        self.assertEqual(next_row['counts'][0]['value'],9)



class CollectorCadenceTests(unittest.TestCase):
    def setUp(self):
        self.targets = json.loads(Path(__file__).with_name('targets.json').read_text())['targets']

    def test_reuse_is_scoped_to_each_source_and_date_boundary(self):
        from report_outcomes import PublicDocuments, reuse_reason
        documents = PublicDocuments(None)
        start = wd.timestamp('2026-12-20T19:00:00Z')
        ex = dict(latest_refresh=dict(conclusion='success', event='schedule', at='2026-12-18T14:00:00Z'),
                  due_at='2026-12-18T12:23:00Z')
        def permits(repo, path, checked, event='schedule', field='checked', doc=None, workflow='pages.yml'):
            ex['latest_collection'] = dict(conclusion='success', event=event)
            row = dict(repo='jsdyer/' + repo, workflow=workflow, execution=ex)
            url = f'https://coolcode.ca/{repo}/{path}'
            documents.documents[url] = doc
            check = dict(url=url, timestamp=checked, status='fresh')
            return reuse_reason(row, dict(json_path=field.split('.')), check, start, documents)
        for country in ('chile', 'nigeria'):
            self.assertTrue(permits('bidwindow', f'sources/{country}.json', '2026-12-14T00:00:00Z'))
            self.assertFalse(permits('bidwindow', f'sources/{country}.json', '2026-12-13T23:59:59Z'))
        self.assertFalse(permits('bidwindow', 'data/status.json', '2026-12-20T18:00:00Z'))
        for product in ('crux', 'pagespeed'):
            self.assertTrue(permits('govgrade', 'performance/captures/freshness.json', '2026-12-20T07:43:00Z', field=product))
            self.assertFalse(permits('govgrade', 'performance/captures/freshness.json', '2026-12-20T07:42:59Z', field=product))
        def nsw(checked, event):
            return permits('fuelwindow', 'data/nsw.json', checked, event, workflow='fuelcheck.yml')
        self.assertTrue(nsw('2026-12-20T07:00:01Z', 'schedule'))
        self.assertFalse(nsw('2026-12-20T07:00:00Z', 'schedule'))
        self.assertFalse(nsw('2026-12-20T18:00:00Z', 'workflow_dispatch'))
        def thai(checked, event, status='ok'):
            return permits('bankrates', 'thailand.json', checked, event, doc=dict(
                status=status, checkedAt=checked, lastSuccessAt=checked))
        self.assertTrue(thai('2026-12-20T02:12:30Z', 'push'))
        self.assertFalse(thai('2026-12-18T13:59:59Z', 'push'))
        self.assertFalse(thai('2026-12-20T02:12:30Z', 'schedule'))
        self.assertFalse(thai('2026-12-20T02:12:30Z', 'push', 'invalid'))
        stamp = '2026-12-20T02:12:30Z'
        rates = dict(chile=dict(status='ok',checkedAt=stamp,lastSuccessAt=stamp),
                     turkiye=dict(status='upstream',checkedAt=stamp,lastSuccessAt=None))
        for key,allowed in [('chile', True),('turkiye', False), ('repo', False)]:
            self.assertEqual(bool(permits('bankrates','international.json',stamp,'push',
                                          key+'.checkedAt',rates)),allowed)
        self.assertFalse(permits('bankrates','international.json',stamp,'schedule','chile.checkedAt',rates))
        def library(checked, path='data/uk-archive.json', event='schedule', count=1):
            group = dict(source='index', digest='a'*64, rows=[
                ['NSWWS_20261211_1200', 'Yellow', ['Wind'], ['Wales']]])
            return permits('warningreplay',path,checked,event,
                           doc=dict(checked=checked,count=count,years={'2026':group}))
        within = '2026-12-13T19:00:01Z'
        self.assertTrue(library(within))
        self.assertTrue(library(within, event='workflow_dispatch'))
        self.assertFalse(library('2026-12-13T19:00:00Z'))
        self.assertFalse(library(within, count=2))
        self.assertFalse(library(within, event='push'))
        for path in ('data/status.json', 'data/polar.json', 'data/uk.json'):
            self.assertFalse(library(within, path))
        def aeso(checked, tables=2):
            return permits('gridpulse', 'market-data/captures/aeso.json', checked,
                           doc=dict(source='aeso', tables=[{}] * tables))
        self.assertTrue(aeso('2026-12-20T07:00:00Z'))
        self.assertFalse(aeso('2026-12-20T05:59:59Z'))  # Previous date in Alberta.
        self.assertFalse(aeso('2026-12-20T07:00:00Z', tables=1))
        self.assertFalse(aeso('2026-12-19T23:59:59Z'))
        for through in ('2026-12-13', '2026-12-06'):
            allowed = permits('headlinevault', 'coverage/captures/freshness.json',
                              '2026-12-17T12:30:25Z', doc=dict(through=through, weeks=12))
            self.assertEqual(bool(allowed), through == '2026-12-13')

    def test_push_requires_expected_job_or_step_and_successful_full_refresh(self):
        for slug in ('fxreceipt', 'airpair', 'headlinevault'):
            with self.subTest(slug=slug):
                target = next(t for t in self.targets if t['repo'] == 'jsdyer/' + slug and t['workflow'] == 'pages.yml')
                target = dict(target, freshness=TARGET['freshness'], crons=['0 * * * *'])
                names = target['collection_steps']
                class Push(StepEvidence):
                    event = 'push'
                    expected = True
                    def request(self, method, path, **kwargs):
                        result = super().request(method, path, **kwargs)
                        if '/runs?' in path:
                            result['workflow_runs'][0]['event'] = self.event
                        if '/jobs?' in path:
                            steps = [dict(name=name, conclusion=self.refresh_step) for name in names]
                            result['jobs'][0]['steps'] = steps
                            if '/43/' in path:
                                for step in steps:
                                    step['conclusion'] = 'success'
                                if slug == 'airpair':
                                    steps.pop(0)
                                    if self.expected:
                                        result['jobs'].append(dict(name='refresh', conclusion='skipped'))
                                else:
                                    skip = 1 if slug == 'headlinevault' else 0
                                    steps[skip if self.expected else 1 - skip]['conclusion'] = 'skipped'
                        return result
                http = Push(refresh_step='success')
                row = observe(target, [], NOW, http)
                self.assertEqual(row['status'], 'checked', row['reasons'])
                self.assertIn('push', row['reasons'][0])
                self.assertEqual(row['execution']['latest_collection']['id'], 42)
                self.assertNotEqual(row['execution']['latest_step_check']['status'], 'success')
                http.expected = False
                self.assertEqual(observe(target, [], NOW, http)['status'], 'limited')
                http.expected, http.event = True, 'schedule'
                self.assertEqual(observe(target, [], NOW, http)['status'], 'limited')
                self.assertEqual(observe(target, [], NOW, Push())['status'], 'attention')
                self.assertEqual(observe(target, [], NOW, Push(refresh_step='success', stamp='2026-11-24T11:03:00Z'))['status'], 'limited')

    def test_second_uk_run_requires_current_grid_and_both_new_model_checks(self):
        target = next(t for t in self.targets if t['repo'] == 'jsdyer/weatherarchive' and t['workflow'] == 'uk.yml')
        now = wd.timestamp('2026-12-20T22:00:00Z')
        class UK(HTTP):
            grid = '2026-12-20T00:00:00Z'
            model = '2026-12-20T19:35:24Z'
            gate = 'success'
            def request(self, method, path, **kwargs):
                if kwargs.get('public'):
                    return dict(checked='2026-12-20T06:00:07Z', run=self.grid,
                                MAP_IMAGES=dict(checked='2026-12-20T19:35:24Z'), MODELS=dict(checked=self.model))
                if '/runs?' in path:
                    return dict(workflow_runs=[dict(id=i, created_at=at, head_branch='main', event='schedule',
                                                    status='completed', conclusion='success')
                                               for i, at in [(2, '2026-12-20T19:35:10Z'), (1, '2026-12-20T05:58:11Z')]])
                if '/jobs?' in path:
                    steps = [dict(name=name, conclusion='success') for name in target['collection_steps']]
                    if '/2/' in path:
                        steps[0]['started_at'] = '2026-12-20T19:35:24Z'
                        steps[1]['conclusion'] = 'skipped'
                        steps.append(dict(name='Check for a new UK midnight precipitation file', conclusion=self.gate))
                    return dict(jobs=[dict(steps=steps)])
                return super().request(method, path, **kwargs)
        http = UK()
        row = observe(target, [], now, http)
        self.assertEqual(row['status'], 'checked', row['reasons'])
        self.assertEqual(row['execution']['latest_collection']['id'], 1)
        self.assertEqual(row['execution']['latest_step_check']['status'], 'partial')
        previous = copy.deepcopy(row)
        previous['execution']['latest_step_check'].pop('rain_gate_passed')
        previous['execution']['latest_step_check'].pop('models_started_at')
        self.assertEqual(observe(target, [], now, http, previous)['status'], 'checked')
        for field, value in [('model','2026-12-20T07:00:00Z'), ('grid','2026-12-19T00:00:00Z'), ('gate','skipped')]:
            http = UK()
            setattr(http, field, value)
            self.assertEqual(observe(target, [], now, http)['status'], 'limited', field)

    def test_beach_retention_checks_the_date_in_both_published_files(self):
        target = next(t for t in self.targets if t['repo'] == 'jsdyer/beachsheet' and t['workflow']=='refresh.yml')
        class Beach(HTTP):
            metro = '2026-11-23'
            flag = True
            def request(self, method, path, **kwargs):
                if kwargs.get('public'):
                    if path.endswith('/metro-vancouver.json'):
                        return dict(checked=self.metro)
                    status = dict(checked_at=self.stamp)
                    if self.flag is not None:
                        status.update(metro_checked_at='2026-11-23',metro_retained=self.flag)
                    return status
                if '/jobs?' in path:
                    return dict(jobs=[dict(steps=[dict(name=target['collection_steps'][0], conclusion='success')])])
                return super().request(method,path,**kwargs)
        http = Beach()
        row = observe(target, [], NOW, http)
        self.assertEqual(row['status'], 'attention')
        self.assertEqual(row['output']['retained_areas'], ['Metro Vancouver'])
        http.metro = '2026-11-22'
        self.assertTrue(observe(target, [], NOW, http)['output']['source_status_error'])
        http.flag = None
        self.assertNotIn('source_status_error', observe(target, [], NOW, http)['output'])

    def test_zero_polar_alerts_need_a_valid_check_and_rate_attempts_are_not_successes(self):
        class PublicSource(HTTP):
            def request(self, method, path, **kwargs):
                if kwargs.get('public'):
                    if path.endswith(('data/polar.json','international.json')):
                        return self.data
                    return dict(checked_at=self.stamp,checked=self.stamp,built=self.stamp,
                                checkedAt=self.stamp,status='ok',lastSuccessAt=self.stamp)
                if '/jobs?' in path:
                    return dict(jobs=[dict(steps=[dict(name=name,conclusion='success')
                                                   for name in target['collection_steps']])])
                return super().request(method,path,**kwargs)
        http = PublicSource()
        target = next(t for t in self.targets if t['repo']=='jsdyer/warningreplay')
        zero = dict(status='ok',checked=http.stamp,last_attempt=http.stamp,
                    count=0,samples=[dict(at=http.stamp,sent=[])])
        http.data = zero
        prior = observe(target,[],NOW,http)
        self.assertNotIn('source_status_error',prior['output'])
        for bad in (dict(count=False),dict(count=1),dict(samples=[]),dict(status='rejected'),
                    dict(last_attempt='2026-11-24T11:37:00Z')):
            http.data = dict(zero,**bad)
            failed = observe(target,[],NOW,http,prior)
            self.assertTrue(failed['output']['source_status_error'])
            self.assertEqual(failed['status'],'attention')
        target = next(t for t in self.targets if t['repo']=='jsdyer/bankrates')
        rates = {key:dict(status='ok',checkedAt=http.stamp,lastSuccessAt=http.stamp,
                          observations=[['2026-11-23',3.5]]) for key in ('chile','turkiye','repo')}
        http.data = rates
        prior = observe(target,[],NOW,http)
        self.assertNotIn('source_status_error',prior['output'])
        for key in rates:
            for bad in (dict(status='rejected'),dict(observations=[]),dict(lastSuccessAt=None)):
                http.data = {**rates,key:dict(rates[key],**bad)}
                self.assertTrue(observe(target,[],NOW,http,prior)['output']['source_status_error'])

    def test_montevideo_flags_have_a_separate_check_even_if_previous_snapshot_is_recent(self):
        target = next(t for t in self.targets if t['repo']=='jsdyer/beachsheet' and t['workflow']=='montevideo.yml')
        class Flags(HTTP):
            valid = True
            def request(self, method, path, **kwargs):
                if kwargs.get('public'):
                    if not path.endswith('/montevideo/status.json'):
                        raise AssertionError('Read unrelated municipal labs')
                    return dict(checked_at=self.stamp,attempted_at=self.stamp,count=32,
                                ok=self.valid,error=None if self.valid else 'rejected')
                if '/jobs?' in path:
                    return dict(jobs=[dict(steps=[dict(name=target['collection_steps'][0],conclusion='success')])])
                return super().request(method,path,**kwargs)
        http=Flags()
        good=observe(target,[],NOW,http)
        self.assertEqual(good['status'],'checked',good['reasons'])
        http.valid=False
        bad=observe(target,[],NOW,http,good)
        self.assertTrue(bad['output']['source_status_error'])
        self.assertEqual(bad['status'],'attention')

    def test_fuel_retention_is_explicit_even_inside_timestamp_tolerance(self):
        target = next(t for t in self.targets if t['repo'] == 'jsdyer/fuelwindow' and t['workflow'] == 'pages.yml')
        class Fuel(HTTP):
            status = 'retained'
            def request(self, method, path, **kwargs):
                if kwargs.get('public'):
                    return dict(checked_at=self.stamp, sources=[dict(id=key, checked_at=self.stamp,
                                status='ok' if key == 'ns' else self.status) for key in ('ns', 'pei', 'nb')])
                if '/jobs?' in path:
                    return dict(jobs=[dict(steps=[dict(name=target['collection_steps'][0], conclusion='success')])])
                return super().request(method, path, **kwargs)
        http = Fuel()
        row = observe(target, [], NOW, http)
        self.assertEqual(row['status'], 'attention')
        self.assertEqual(row['output']['retained_areas'], ['Prince Edward Island', 'New Brunswick'])
        http.status = 'unknown'
        self.assertTrue(observe(target, [], NOW, http)['output']['source_status_error'])
        http.status = 'ok'
        self.assertEqual(observe(target, [], NOW, http)['status'], 'checked')


class FailedJobEvidenceTests(unittest.TestCase):
    def test_review_is_attempt_specific_and_annotations_never_copy_raw_text(self):
        from report_outcomes import failed_job_evidence
        class Annotations:
            def request(self,method,path):
                return [dict(annotation_level='failure',message='HTTP Error 502: private content'),
                        dict(annotation_level='notice',message='HTTP 403')]
        latest=dict(id=48525233509,attempt=1)
        jobs=[dict(id=149078117700,conclusion='failure')]
        def read():
            return failed_job_evidence(Annotations(),'jsdyer/lawdelta',latest,jobs)[0]
        self.assertIn('BC Laws',read()['reviewed'])
        latest['attempt']=2
        self.assertEqual(read(),dict(id=149078117700,http_codes=['502']))
        latest['attempt']=1
        jobs[0]['id']+=1
        self.assertNotIn('reviewed',read())

if __name__=='__main__':unittest.main()
