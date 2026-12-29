from io import BytesIO
from pathlib import Path
import sys
import unittest
from unittest.mock import patch
from urllib.error import HTTPError

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import audit_links


class SourceChecks(unittest.TestCase):
    source = "https://github.com/jsdyer/example"

    def setUp(self):
        self.now = 0
        self.pace = audit_links.SourcePace()
        self.enterContext(patch.object(audit_links, 'sources', self.pace))
        self.enterContext(patch.object(audit_links.time, 'monotonic', lambda: self.now))
        self.enterContext(patch.object(audit_links.time, 'sleep', self.advance))

    def advance(self, wait):
        self.now += wait

    def ok(self, url):
        response = BytesIO(b'ok')
        response.url = url
        response.status = 200
        return response

    def limited(self, seconds=None):
        return HTTPError(self.source, 429, "Too many requests",
                         {} if seconds is None else {"Retry-After": seconds}, None)

    def test_spacing_and_shared_pause(self):
        with patch.object(audit_links, 'urlopen', side_effect=[
                self.limited('12'), self.ok(self.source), self.ok(self.source)]) as request:
            self.assertTrue(audit_links.check(self.source)['ok'])
            self.assertEqual(self.now, 12)
            self.assertTrue(audit_links.check(self.source)['ok'])
            self.assertEqual(self.now, 12.25)
            self.assertEqual(request.call_count, 3)

    def test_long_pause_defers_github_without_masking_errors_or_delaying_site(self):
        site = "https://coolcode.ca/example/"
        with patch.object(audit_links, 'urlopen', side_effect=[self.limited('300'), self.ok(site)]) as request:
            for source in [self.source, self.source+'two']:
                result = audit_links.check(source)
                self.assertFalse(result['ok'])
                self.assertIn('429', result['error'])
            self.assertTrue(audit_links.check(site)['ok'])
            self.assertEqual(request.call_count, 2)
            self.assertEqual(self.now, 0)

    def test_repeated_limits_retry_only_once_and_then_defer(self):
        with patch.object(audit_links, 'urlopen', side_effect=[self.limited() for _ in range(3)]) as request:
            self.assertFalse(audit_links.check(self.source)['ok'])
            self.assertEqual(self.now, 60)
            self.assertFalse(audit_links.check(self.source+'two')['ok'])
            self.assertEqual(self.now, 120)
            self.assertEqual(request.call_count, 3)

    def test_concurrent_limits_overlap_and_accept_an_http_date(self):
        with patch.object(audit_links.time, 'time', return_value=0):
            self.pace.limited({"Retry-After": "Thu, 01 Jan 1970 00:01:30 GMT"})
            self.pace.limited({"Retry-After": "45"})
        self.assertTrue(self.pace.ready())
        self.assertEqual((self.now, self.pace.remaining), (90, 30))
