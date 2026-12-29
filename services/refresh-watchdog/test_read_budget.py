import datetime as dt
from io import BytesIO
from urllib.error import HTTPError
import unittest
from unittest.mock import Mock

import watchdog as wd
from report_outcomes import check_read_budget


NOW = dt.datetime(2026, 12, 29, 1, 30, tzinfo=wd.UTC)
PROJECT = dict(repo='jsdyer/example', branch='main', workflow='refresh.yml')
SITE = dict(PROJECT, repo='jsdyer/jsdyer.github.io')


def budget(remaining, reset=100):
    response = BytesIO(b'{}')
    response.headers = {'X-RateLimit-Remaining':str(remaining),
                        'X-RateLimit-Reset':str(int(NOW.timestamp()) + reset)}
    return response


class ReadBudgetTests(unittest.TestCase):
    def run_check(self, *responses, count=375):
        self.opener = Mock()
        self.opener.open.side_effect = responses
        self.client = wd.HTTP(opener=self.opener, sleep=Mock(), now=lambda:NOW)
        try:
            check_read_budget(self.client, [SITE] + [PROJECT]*(count-1))
        finally:
            self.assertIs(self.client.opener, self.opener)

    def test_normal_budget_scales_with_targets_and_reads_an_external_workflow(self):
        self.run_check(budget(845), budget(844))
        self.client.sleep.assert_not_called()
        prefix = wd.API + '/repos/jsdyer/example/actions/workflows/refresh.yml'
        calls = [c.args[0] for c in self.opener.open.call_args_list]
        self.assertEqual([r.full_url for r in calls], [prefix, prefix + '/runs?branch=main&per_page=20'])
        self.assertTrue(all(r.get_method() == 'GET' for r in calls))
        self.run_check(budget(10), budget(9), count=4)
        self.client.sleep.assert_not_called()
        self.run_check(count=1)
        self.opener.open.assert_not_called()

    def test_tighter_history_quota_recovers_before_observation(self):
        self.run_check(budget(3964), budget(843, 790), budget(1000), budget(999))
        self.client.sleep.assert_called_once_with(795)
        self.assertEqual(self.opener.open.call_count, 4)

    def test_live_limit_takes_precedence_over_general_budget(self):
        headers = {'X-RateLimit-Remaining':'0', 'X-RateLimit-Reset':str(int(NOW.timestamp())+240)}
        denied = HTTPError('https://api.github.com/', 403, 'Forbidden', headers, BytesIO(b'{}'))
        self.run_check(budget(3964), denied, budget(1000), budget(999))
        self.client.sleep.assert_called_once_with(245)

    def test_long_wait_or_another_shortfall_stops_without_further_reads(self):
        with self.assertRaisesRegex(RuntimeError, 'Previous report retained'):
            self.run_check(budget(3), budget(2, 896))
        self.client.sleep.assert_not_called()
        with self.assertRaisesRegex(RuntimeError, 'Previous report retained'):
            self.run_check(budget(2, 895), budget(5), budget(30), budget(12))
        self.client.sleep.assert_called_once_with(900)
        self.assertEqual(self.opener.open.call_count, 4)

    def test_unavailable_advisory_and_auth_error_are_distinct(self):
        for value in [budget(''), budget(False), budget(-3), wd.SafeError('network_error')]:
            self.run_check(value, budget('bad'))
            self.client.sleep.assert_not_called()
        with self.assertRaises(wd.SafeError):
            self.run_check(wd.SafeError('authentication_failed', 401))
