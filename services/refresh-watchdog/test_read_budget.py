import datetime as dt
import unittest
from unittest.mock import Mock, call

import watchdog as wd
from report_outcomes import check_read_budget


NOW = dt.datetime(2026, 12, 29, 1, 30, tzinfo=wd.UTC)


def budget(remaining, reset=100):
    return {'resources': {'core': {'remaining': remaining, 'reset': int(NOW.timestamp()) + reset}}}


class ReadBudgetTests(unittest.TestCase):
    def run_check(self, *responses, count=375):
        self.client = Mock()
        self.client.now.return_value = NOW
        self.client.request.side_effect = responses
        check_read_budget(self.client, count)

    def test_normal_budget_scales_with_targets(self):
        self.run_check(budget(844))
        self.client.sleep.assert_not_called()
        self.client.request.assert_called_once_with('GET', '/rate_limit')
        self.run_check(budget(9), count=4)
        self.client.sleep.assert_not_called()

    def test_shared_quota_recovers_before_observation(self):
        self.run_check(budget(843, 790), budget(1000))
        self.client.sleep.assert_called_once_with(795)
        self.assertEqual(self.client.request.call_args_list, [call('GET', '/rate_limit')] * 2)

    def test_retry_after_from_live_response(self):
        self.run_check(wd.SafeError('rate_limited', 403, NOW + dt.timedelta(seconds=60)), budget(1000))
        self.client.sleep.assert_called_once_with(65)

    def test_long_wait_or_another_shortfall_stops_without_further_reads(self):
        with self.assertRaisesRegex(RuntimeError, 'Previous report retained'):
            self.run_check(budget(2, 896))
        self.client.sleep.assert_not_called()
        with self.assertRaisesRegex(RuntimeError, 'Previous report retained'):
            self.run_check(budget(2, 895), budget(12))
        self.client.sleep.assert_called_once_with(900)
        self.assertEqual(self.client.request.call_count, 2)

    def test_unavailable_advisory_and_auth_error_are_distinct(self):
        for value in [None, {}, budget(False), budget(-3), wd.SafeError('network_error')]:
            self.run_check(value)
            self.client.sleep.assert_not_called()
        with self.assertRaises(wd.SafeError):
            self.run_check(wd.SafeError('authentication_failed', 401))
