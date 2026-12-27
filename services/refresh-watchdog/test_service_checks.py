"""The public hourly report is evidence only. Recovery still uses workflow history."""
import datetime as dt
import json
from pathlib import Path
import unittest

import watchdog as w
from test_watchdog import Fake, NOW, completed, config


def feed(age=0, ok=True, status=200):
    return dict(schema=1, checked_at=w.stamp(NOW-dt.timedelta(seconds=age)), run_id='123',
                ok=ok, checks=[dict(id='inspection', ok=ok, status=status, consecutive=2,
                                    detail='DO_NOT_COPY', url='https://example.invalid/DO_NOT_COPY')])


def monitored():
    return config(repo='jsdyer/jsdyer.github.io', workflow='service-monitor.yml', crons=['37 * * * *'])


class ServiceChecks(unittest.TestCase):
    def test_hourly_monitor_shortens_existing_retry_without_duplicate_dispatch(self):
        registry = json.loads(Path(__file__).with_name('targets.json').read_text())
        target = next(t for t in registry['targets'] if w.target_key(t) == w.SERVICE_TARGET)
        current = {'version': 1, 'targets': [target]}
        state = {}
        # Simulate the stored six-hour wait from a dispatch before the registry update.
        before = w.run(monitored(), state, Fake(public=feed()), NOW, apply=True)
        self.assertEqual(before['targets'][0]['retry_after'], w.stamp(NOW + dt.timedelta(hours=6)))
        failed = dict(completed(event='workflow_dispatch', created=w.stamp(NOW)), conclusion='failure')

        def check(minutes, runs, status):
            http = Fake(runs=runs, public=feed(ok=False, status=504))
            report = w.run(current, state, http, NOW + dt.timedelta(minutes=minutes), apply=True)
            self.assertEqual(report['targets'][0]['status'], status)
            self.assertEqual(len(http.writes), 1 if status == 'dispatch_requested' else 0)
            self.assertEqual(report['service_checks']['status'], 'failed')
            return report['targets'][0]

        waiting = check(59, [failed], 'cooldown')
        self.assertEqual(waiting['retry_after'], w.stamp(NOW + dt.timedelta(hours=1)))
        check(60, [dict(failed, status='in_progress', conclusion=None)], 'pending')
        check(61, [failed], 'dispatch_requested')
        check(62, [failed], 'cooldown')
        check(63, [completed(created=w.stamp(NOW + dt.timedelta(minutes=61)))], 'current')

    def test_current_failures_are_visible_without_dispatch_or_heartbeat_failure(self):
        for status in (200, 502, None):
            with self.subTest(status=status):
                http = Fake(runs=[completed(created=w.stamp(NOW))], public=feed(ok=False, status=status))
                journal = []
                report = w.run(monitored(), {}, http, NOW, apply=True,
                               progress=lambda event, **fields: journal.append((event, fields)))
                samples = report['service_checks']
                self.assertEqual(samples['status'], 'failed')
                self.assertEqual(samples['failed'], [dict(id='inspection', http_status=status, consecutive=2)])
                self.assertEqual(samples['run_id'], '123')
                self.assertEqual(journal[0], ('service_checks', samples))
                self.assertNotIn('DO_NOT_COPY', json.dumps([report, journal]))
                self.assertEqual([c for c in http.calls if c[3]], [('GET',w.SERVICE_REPORT,None,True)])
                self.assertEqual(report['errors'], 1)
                self.assertEqual(report['service_errors'], 1)
                self.assertEqual(report['health'], 'unhealthy')
                self.assertEqual(report['watchdog_health'], 'healthy')
                self.assertEqual(report['watchdog_errors'], 0)
                self.assertEqual(report['targets'][0]['status'], 'current')
                self.assertEqual(http.writes, [])

    def test_sibling_pages_share_a_tool_but_keep_separate_service_results(self):
        public = feed(ok=False)
        public['checks'] = [
            dict(id='date-the-tape', tool='decadebox', ok=True, status=200, consecutive=3),
            dict(id='dial-a-day', tool='decadebox', ok=False, status=200, consecutive=1),
        ]
        http = Fake(runs=[completed(created=w.stamp(NOW))], public=public)
        report = w.run(monitored(), {}, http, NOW, apply=True)
        summary = report['service_checks']
        self.assertEqual(summary['total'], 2)
        self.assertEqual(summary['failed'], [dict(id='dial-a-day', http_status=200, consecutive=1)])
        self.assertEqual(report['service_errors'], 1)
        self.assertEqual(report['watchdog_health'], 'healthy')
        self.assertFalse(http.writes)

    def test_nested_page_failures_share_the_monitor_and_leave_parent_jobs_alone(self):
        checks = ('one-more-minute', 'away-watts', 'stamp-tray', 'route-fold', 'pocket-freenet')
        public = feed(ok=False)
        public['checks'] = [dict(id=key, ok=key != 'stamp-tray', status=200, consecutive=1)
                            for key in checks]
        # A broken control can return HTTP 200. The service report owns that
        # incident, even with an on-time successful GitHub workflow.
        http = Fake(runs=[completed(created=w.stamp(NOW))], public=public)
        report = w.run(monitored(), {}, http, NOW, apply=True)
        self.assertEqual(report['service_checks']['total'], len(checks))
        self.assertEqual(report['service_checks']['failed'],
                         [dict(id='stamp-tray', http_status=200, consecutive=1)])
        self.assertEqual(report['watchdog_health'], 'healthy')
        self.assertEqual(http.writes, [])

    def test_catalogue_and_directory_share_one_report_without_extra_dispatches(self):
        catalogue = json.loads((Path(__file__).resolve().parents[2] / 'data/experiences.json').read_text())
        # Preserve an incident at the end of a growing list, even when the
        # parent already has another entry and site checks share this feed.
        failures = {'old-web-explorer', 'explore-index', 'one-more-minute', 'new-example'}
        pages = [dict(id=f'site-{i}', tool=None) for i in range(4)]
        pages.extend(dict(id=f'lookup-{i}', tool='example') for i in range(13))
        pages.extend(dict(id=entry['id'], tool=entry['parent']) for entry in catalogue)
        pages.append(dict(id='new-example', tool='halifaxnext'))
        pages.append(dict(id='explore-index', tool=None))
        public = feed(ok=False)
        public['checks'] = [dict(page, ok=page['id'] not in failures, status=200, consecutive=3,
                                 detail='DO_NOT_COPY', url='DO_NOT_COPY') for page in pages]
        http = Fake(runs=[completed(created=w.stamp(NOW))], public=public)
        report = w.run(monitored(), {}, http, NOW, apply=True)
        summary = report['service_checks']
        self.assertEqual(summary['status'], 'failed')
        self.assertEqual(summary['total'], len(pages))
        self.assertEqual({item['id'] for item in summary['failed']}, failures)
        self.assertNotIn('DO_NOT_COPY', json.dumps(report))
        self.assertEqual(len([r for r in http.calls if r[3]]), 1)
        self.assertEqual(report['service_errors'], 1)
        self.assertEqual(report['watchdog_health'], 'healthy')
        self.assertFalse(http.writes)

    def test_a_failure_beyond_the_history_limit_reaches_the_watchdog(self):
        public = feed(ok=False)
        public['events'] = [{'name': 'DO_NOT_COPY'}] * 100
        public['checks'] = [dict(id=f'page-{i}', ok=True, status=200, consecutive=3)
                            for i in range(125)]
        # Even a malformed trail can return HTTP 200. Never truncate the
        # current check list to the size of the separate incident history.
        public['checks'].append(dict(id='explore-index', ok=False, status=200, consecutive=4))
        sample = w.observe_services(Fake(public=public), NOW)
        self.assertEqual(sample['status'], 'failed')
        self.assertEqual(sample['total'], len(public['checks']))
        self.assertEqual(sample['failed'], [dict(id='explore-index', http_status=200, consecutive=4)])
        self.assertNotIn('DO_NOT_COPY', json.dumps(sample))

    def test_freshness_boundary_and_recovery(self):
        state = {}
        for age, expected in ((7201, 'stale'), (7200, 'passed'), (-301, 'invalid'), (0, 'passed')):
            http = Fake(runs=[completed(created=w.stamp(NOW))], public=feed(age))
            report = w.run(monitored(), state, http, NOW, apply=True)
            self.assertEqual(report['service_checks']['status'], expected)
            self.assertEqual(report['errors'], int(expected != 'passed'))
            self.assertFalse(http.writes)
        stale = w.observe_services(Fake(public=feed(7201,False,502)), NOW)
        self.assertEqual(stale['status'], 'stale')
        self.assertEqual(stale['failed'][0]['http_status'], 502)

    def test_bad_or_inconsistent_data_never_reports_green(self):
        row = feed()['checks'][0]
        for value in (None, {}, dict(feed(),schema=True), dict(feed(),checked_at='yesterday'),
                      dict(feed(),ok=1), dict(feed(),ok=False), dict(feed(),checks=[]),
                      dict(feed(),checks=[row,row]), dict(feed(),run_id='?DO_NOT_COPY'),
                      *[dict(feed(),checks=[dict(row,**bad)]) for bad in
                        (dict(id='?DO_NOT_COPY'),dict(status=502),dict(consecutive=0),dict(ok=1))]):
            self.assertEqual(w.observe_services(Fake(public=value), NOW), {'status':'invalid'})

    def test_public_denial_does_not_block_or_authenticate_workflow_requests(self):
        class Denied(Fake):
            def request(self, method, path, payload=None, public=False):
                if public:
                    raise w.SafeError('rate_limited',429,NOW+dt.timedelta(hours=1))
                return super().request(method,path,payload,public)
        state = {}
        http = Denied(runs=[completed(created=w.stamp(NOW))])
        report = w.run(monitored(), state, http, NOW, apply=True)
        self.assertEqual(report['service_checks']['status'], 'unavailable')
        self.assertEqual(report['service_checks']['http_status'], 429)
        self.assertEqual(report['targets'][0]['status'], 'current')
        self.assertNotIn('blocked_until',state)
        self.assertEqual(report['watchdog_health'], 'healthy')
        self.assertFalse(http.writes)

    def test_independent_during_api_backoff_and_ignored_for_other_registries(self):
        http = Fake(public=feed())
        state = {'blocked_until':w.stamp(NOW+dt.timedelta(hours=1))}
        report = w.run(monitored(), state, http, NOW)
        self.assertEqual(report['service_checks']['status'], 'passed')
        self.assertEqual(report['targets'][0]['status'], 'not_checked')
        self.assertEqual(http.calls, [('GET',w.SERVICE_REPORT,None,True)])
        http = Fake()
        self.assertNotIn('service_checks', w.run(config(), state, http, NOW))
        self.assertFalse(http.calls)

    def test_green_sample_does_not_hide_missed_workflow(self):
        http = Fake(public=feed())
        report = w.run(monitored(), {}, http, NOW, apply=True)
        self.assertEqual(report['service_errors'], 0)
        self.assertEqual(report['targets'][0]['status'], 'dispatch_requested')
        self.assertEqual(len(http.writes), 1)
        self.assertTrue(http.writes[0][1].endswith('/service-monitor.yml/dispatches'))
