from datetime import datetime, timedelta, timezone
import json
from pathlib import Path
import subprocess
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import visitor_checks as monitor
from replay_litmus import CASES, public_file

NOW = datetime(2026, 12, 17, 8, tzinfo=timezone.utc)


def screens():
    return {k: {'360': 'pass', '1280': 'pass'} for k in CASES}


class VisitorChecks(unittest.TestCase):
    def test_cases_are_public_tools_with_a_named_task(self):
        tools = json.loads((monitor.ROOT / 'data/tools.json').read_text())
        routes = {t['id']: t['url'] for t in tools if t['access'] == 'browser'}
        for key, fn in CASES.items():
            self.assertIn(routes[key], ('/' + key + '/', 'https://coolcode.ca/' + key + '/'))
            self.assertTrue(fn.__doc__ and len(fn.__doc__) <= 300)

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
