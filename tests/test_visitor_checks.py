from datetime import datetime, timedelta, timezone
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import Mock, call, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import visitor_checks as monitor
import replay_litmus as replay
from replay_litmus import CASES, check_register_disclosure, departure_counts, position_share, public_file, save_progress

NOW = datetime(2026, 12, 17, 8, tzinfo=timezone.utc)


def screens(previous=None):
    return {k: {'360': 'pass', '1280': 'pass'} for k in CASES}


class VisitorChecks(unittest.TestCase):
    def test_lightkeeper_uses_the_mobile_disclosure_only_when_collapsed(self):
        for opened in (False, True):
            page, expect = Mock(), Mock()
            menu = Mock()
            menu.evaluate.return_value = opened
            page.locator.side_effect = lambda selector: menu if selector == 'details.view-links' else Mock()
            replay.lightkeeper(page, expect)
            self.assertEqual(menu.locator.return_value.click.call_count, 0 if opened else 1)
            page.click.assert_any_call('a[href="./history/"]')
            page.fill.assert_called_once_with('#query', 'H3632')


    def test_halifax_eclipse_uses_corrected_obscuration_and_retains_the_place_check(self):
        page, expect = Mock(), Mock()
        CASES['eclipseatlas'](page, expect)
        page.fill.assert_called_once_with("#find", "Halifax NS")
        page.get_by_role.assert_called_once_with("button", name="Halifax, NS, CA", exact=True)
        expect.return_value.to_have_text.assert_has_calls([
            call("2024-04-08 · Partial here"), call("94.2% of the Sun covered")])
        self.assertIn("id=6324729&date=2024-04-08&", expect.return_value.to_have_attribute.call_args.args[1].pattern)

    def test_tide_dial_demo_keeps_the_resolved_section_path(self):
        page = Mock(url="https://coolcode.ca/tide-and-dark/tidedial/?station=old#details")
        page.goto.side_effect = TimeoutError()
        with self.assertRaises(TimeoutError):
            CASES['tidedial'](page, Mock())
        page.goto.assert_called_once_with(
            'https://coolcode.ca/tide-and-dark/tidedial/?station=07735&at=2026-12-18T10:00Z',
            wait_until='domcontentloaded')

    def test_same_flight_opens_search_and_still_checks_all_three_spellings(self):
        page, expect = Mock(), Mock()
        options = page.locator.return_value.all_text_contents
        choices = ['2025-05-01 · AC186 · YVR to YYZ']
        options.return_value = choices
        CASES['sameflight'](page, expect)
        self.assertLess(page.mock_calls.index(call.click('#flightsTab')),
                        page.mock_calls.index(call.wait_for_selector('.route')))
        self.assertEqual(page.fill.call_args_list,
                         [call('#search', q) for q in ('AC186', 'AC 186', 'ac-186')])
        for invalid in ([], ['2025-05-01 · AC1865 · YVR to YYZ'], ['2025-05-02 · AC186 · YVR to YYZ']):
            options.side_effect = [choices, choices, invalid]
            with self.subTest(invalid=invalid), self.assertRaises(AssertionError):
                CASES['sameflight'](page, expect)

    def test_budget_preserves_pass_failure_and_unstarted_screens(self):
        with (tempfile.TemporaryDirectory() as folder,
              patch.object(replay,'check_screen',side_effect=['pass','task']) as check,
              patch.object(replay.time,'monotonic',side_effect=[0,1,2,10]),
              patch.object(replay.time,'sleep')):
            output = Path(folder) / 'results.json'
            rows = replay.run_screens(None, None, ['beachsheet','transitreceipt'], (360,1280), output, 10)
            self.assertEqual(check.call_count, 2)
            self.assertEqual(rows['beachsheet'], {'360':'pass','1280':'task'})
            self.assertEqual(rows['transitreceipt'], {'360':'unavailable','1280':'unavailable'})
            self.assertEqual(rows,json.loads(output.read_text()))

    def test_position_share_distinguishes_missing_zero_and_rounding_limits(self):
        for recent, base, expected in (
            (0, 0, "—"), (0, 5, "0%"), (1, 3000, "<0.1%"), (1, 2000, "0.1%"),
            (1, 16, "6.3%"), (2, 3, "66.7%"), (1999, 2000, ">99.9%"), (8, 8, "100%"),
        ):
            with self.subTest(recent=recent, base=base):
                self.assertEqual(position_share(recent, base), expected)

    def test_departure_board_time_buckets_and_unpaired_departures(self):
        start = int(NOW.timestamp())
        board = {"issuedAt":NOW.isoformat(), "rows":[]}
        self.assertEqual(departure_counts(board), ([0]*4, [0]*4, 0))
        board["rows"] = [
            dict(expected=start+899, scheduled=None, realtime=True),
            dict(expected=None, scheduled=start+900, realtime=False),
            dict(expected=start+1800, scheduled=start+1750, realtime=True),
            dict(expected=start+3600, scheduled=start+3500, realtime=True),
        ]
        self.assertEqual(departure_counts(board), ([1]*4, [1,0,1,1], 2))
        for invalid in (dict(expected=start+3601), dict(expected=start-1), dict(realtime=False)):
            with self.subTest(invalid=invalid), self.assertRaises(AssertionError):
                departure_counts(dict(board, rows=[dict(board["rows"][0], **invalid)]))

    def test_register_fallback_needs_dates_and_both_warnings(self):
        receipt = {'source_checks': {'cga': '2026-12-05T12:09:17Z'},
                   'last_attempt': '2026-12-18T20:54:43Z', 'failed_sources': ['acma', 'cga']}
        check_register_disclosure(receipt, '2026-12-05', '2026-12-04', True, True)
        for checked, edition, picker, profile in [
            ('2026-12-05', '2026-12-04', True, False),
            ('2026-12-05', '2026-12-04', False, True),
            ('2026-12-05', '2026-12-04', False, False),
            ('2026-12-18', '2026-12-04', True, True),
            ('2026-12-05', '2026-12-16', True, True),
        ]:
            with self.subTest(checked=checked, edition=edition, picker=picker, profile=profile):
                with self.assertRaises(ValueError):
                    check_register_disclosure(receipt, checked, edition, picker, profile)
        receipt['failed_sources'] = ['acma']
        with self.assertRaises(ValueError):
            check_register_disclosure(receipt, '2026-12-05', '2026-12-04', False, False)
        receipt['source_checks']['cga'] = receipt['last_attempt']
        check_register_disclosure(receipt, '2026-12-18', '2026-12-16', False, False)
        with self.assertRaises(ValueError):
            check_register_disclosure(receipt, '2026-12-18', '2026-12-16', True, True)

    def test_independent_verification_after_failed_register_import_still_needs_warnings(self):
        at = '2025-12-19T01:00:00Z'
        review = {'kind': 'direct', 'checked_at': at}
        receipt = {'source_checks': {'cga': at}, 'last_attempt': '2025-12-18T23:00:00Z',
                   'failed_sources': ['cga'], 'independent_checks': {'cga': review}}
        check_register_disclosure(receipt, '2025-12-19', '2025-12-16', True, True)
        for picker, profile in [(False, True), (True, False), (False, False)]:
            with self.subTest(picker=picker, profile=profile), self.assertRaises(ValueError):
                check_register_disclosure(receipt, '2025-12-19', '2025-12-16', picker, profile)
        for evidence in [{}, dict(review, kind='partial'), dict(review, checked_at=receipt['last_attempt'])]:
            receipt['independent_checks']['cga'] = evidence
            with self.subTest(evidence=evidence), self.assertRaises(ValueError):
                check_register_disclosure(receipt, '2025-12-19', '2025-12-16', True, True)
        future = (datetime.now(timezone.utc) + timedelta(days=1)).isoformat()
        receipt['independent_checks']['cga'] = dict(review, checked_at=future)
        receipt['source_checks']['cga'] = future
        with self.assertRaises(ValueError):
            check_register_disclosure(receipt, future[:10], '2025-12-16', True, True)

    def test_verified_direct_capture_can_postdate_a_full_attempt(self):
        at = '2025-12-19T01:00:00Z'
        review = {'kind':'direct','checked_at':at}
        receipt = {'source_checks':{'cga':at},'last_attempt':'2025-12-18T23:00:00Z',
                   'failed_sources':['acma'], 'independent_checks':{'cga':review}}
        check_register_disclosure(receipt,'2025-12-19','2025-12-16',False,False)
        for change in ({'kind':'partial'}, {'checked_at':receipt['last_attempt']}):
            receipt['independent_checks']['cga'] = dict(review,**change)
            with self.assertRaises(ValueError):
                check_register_disclosure(receipt,'2025-12-19','2025-12-16',False,False)

    @patch.object(monitor.shutil, 'which', return_value='/bin/example')
    @patch.object(monitor, 'command')
    def test_timeout_keeps_only_completed_screens_from_this_run(self, command, _):
        partial = screens()
        partial['priceatlas'] = {'360': 'task', '1280': 'unavailable'}
        def simulate(args, cwd, env, timeout):
            if '--report' in args:
                self.assertEqual(args.count('--tool'), len(CASES))
                self.assertLess(int(args[args.index('--budget')+1]),timeout)
                self.assertNotIn(Path(env['TMPDIR']),Path(args[-1]).parents)
                save_progress(Path(args[-1]), partial)
                raise subprocess.TimeoutExpired(args, timeout)
            return 0
        command.side_effect = simulate
        report = monitor.observe(None, NOW)
        self.assertEqual(report['cases']['gamblingregulatorwatch']['screens'], partial['gamblingregulatorwatch'])
        self.assertEqual(report['cases']['priceatlas']['screens'], partial['priceatlas'])
        self.assertFalse(monitor.reusable(report, NOW + timedelta(hours=4)))
        report['cases']['--help'] = {}
        order = monitor.case_order(report)
        self.assertEqual(order[0], 'priceatlas')
        self.assertCountEqual(order, CASES)
        partial.update(screens())
        with self.assertRaises(ValueError):
            monitor.browser_results()
        del partial['priceatlas']
        with self.assertRaises(ValueError):
            monitor.browser_results()

    def test_cases_are_public_tools_with_a_named_task(self):
        tools = json.loads((monitor.ROOT / 'data/tools.json').read_text())
        routes = replay.case_routes(monitor.ROOT)
        public = {t['id']: t for t in tools if t['access'] == 'browser'}
        for key, fn in CASES.items():
            if key in public:
                self.assertIn(routes[key], ('/' + key + '/', 'https://coolcode.ca/' + key + '/'))
            else:
                host = public[routes[key].split('/')[1]]
                self.assertIn(key + '/', [c['path'] for c in host['use_cases']])
                self.assertEqual(routes[key], host['url'] + key + '/')
            self.assertTrue(fn.__doc__ and len(fn.__doc__) <= 300)

    @patch.object(monitor, 'browser_results')
    def test_suite_reuses_original_timestamp_only_while_code_and_routes_match(self, launch):
        launch.side_effect = screens
        report = monitor.observe(None, NOW)
        later = NOW + timedelta(minutes=20)
        self.assertIs(monitor.observe(report, later), report)
        self.assertEqual(launch.call_count, 1)
        self.assertFalse(monitor.reusable(dict(report, suite_version='old'), later))
        read = Path.read_bytes
        for filename in ('tool-layout.css', 'tool-finder.css'):
            with self.subTest(filename=filename), patch.object(Path, 'read_bytes',
                    lambda path: b'changed' if path.name == filename else read(path)):
                self.assertFalse(monitor.reusable(report, later))
        routes = replay.case_routes(monitor.ROOT)
        routes[next(iter(CASES))] = '/new-host/record/'
        with patch.object(monitor, 'case_routes', return_value=routes):
            self.assertFalse(monitor.reusable(report, later))
            self.assertNotEqual(monitor.observe(report, later)['suite_version'], report['suite_version'])
        self.assertEqual(launch.call_count, 2)

    @patch.object(monitor, 'browser_results')
    def test_hourly_run_cannot_pass_off_an_older_browser_check_as_new(self, launch):
        launch.side_effect = screens
        report = monitor.observe(None, NOW)
        self.assertIs(monitor.observe(report, NOW + timedelta(hours=23)), report)
        self.assertEqual(launch.call_count, 1)
        later = monitor.observe(report, NOW + timedelta(hours=24))
        self.assertNotEqual(later['checked_at'], report['checked_at'])
        self.assertEqual(launch.call_count, 2)
        monitor.observe(report, NOW, fresh=True)
        self.assertEqual(launch.call_count, 3)
        self.assertFalse(monitor.reusable(later, NOW))
        report['cases'].pop(next(iter(CASES)))
        self.assertFalse(monitor.reusable(report, NOW))

    @patch.object(monitor, 'browser_results')
    def test_retry_and_unavailable_are_separate_from_a_pass(self, launch):
        launch.return_value = screens()
        launch.return_value['datadrawer']['360'] = 'task'
        report = monitor.observe(None, NOW)
        self.assertTrue(monitor.reusable(report, NOW + timedelta(hours=3)))
        self.assertFalse(monitor.reusable(report, NOW + timedelta(hours=4)))
        launch.side_effect = subprocess.TimeoutExpired('browser', 5)
        down = monitor.observe(report, NOW, fresh=True)
        self.assertEqual(down['cases']['datadrawer']['screens']['360'], 'unavailable')
        self.assertFalse(monitor.reusable(down, NOW + timedelta(hours=4)))

    @patch.object(monitor.shutil, 'which', return_value='/bin/example')
    @patch.object(monitor, 'command')
    def test_no_inherited_credentials_or_unrecognized_results(self, command, _):
        data = screens()
        def simulate(args, cwd, env, timeout):
            self.assertNotIn('GH_TOKEN', env)
            self.assertNotIn('GITHUB_ENV', env)
            self.assertEqual(env['HOME'], cwd)
            if '--report' in args:
                Path(args[-1]).write_text(json.dumps(data))
            return 0
        command.side_effect = simulate
        with patch.dict(monitor.os.environ, GH_TOKEN='not-a-token', GITHUB_ENV='ignored'):
            self.assertEqual(monitor.browser_results(), data)
            data['priceatlas']['360'] = 'arbitrary content'
            with self.assertRaises(ValueError):
                monitor.browser_results()
            data['priceatlas']['360'] = 'load'
            with self.assertRaises(ValueError):
                monitor.browser_results()
            del data['priceatlas']['360']
            with self.assertRaises(ValueError):
                monitor.browser_results()

    def test_public_requests_only(self):
        class Route:
            def continue_(self): return True
            def abort(self): return False
        from types import SimpleNamespace
        route = Route()
        for path, method, allowed in [('coolcode.ca/tools/', 'GET', True),
             ('other.example/', 'GET', False), ('coolcode.ca/api/example', 'GET', False),
             ('coolcode.ca/metrics/events', 'GET', False), ('coolcode.ca/action', 'POST', False)]:
            route.request = SimpleNamespace(url='https://' + path, method=method)
            self.assertEqual(public_file(route), allowed)
