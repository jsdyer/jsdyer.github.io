from datetime import datetime, timedelta, timezone
from email.message import Message
from io import BytesIO
import gzip
import json
from pathlib import Path
import sys
import unittest
from unittest.mock import patch
from urllib.error import HTTPError
from urllib.request import Request

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'scripts'))
import delivery_checks as dc

NOW = datetime(2026, 12, 18, 12, tzinfo=timezone.utc)
TOOL = {'id': 'demo', 'access': 'browser', 'url': '/demo/', 'hosting': 'project'}
URL = 'https://coolcode.ca/demo/'
PAGE = (b'<html><head><title>Find historical records</title>'
        b'<link rel="canonical" href="https://coolcode.ca/demo/"></head>'
        b'<body data-tool-id="demo"><h1>Public records</h1></body></html>')


class Response(BytesIO):
    def __init__(self, content=PAGE, url=URL, media_type='text/html; charset=utf-8', status=200):
        super().__init__(content)
        self.status, self.url = status, url
        self.headers = Message()
        self.headers['Content-Length'] = str(len(content))
        self.headers['Content-Type'] = media_type
        self.bytes_read = 0

    def read1(self, size):
        block = super().read1(size)
        self.bytes_read += len(block)
        return block

    def geturl(self):
        return self.url


class Delivery(unittest.TestCase):
    def test_every_browser_tool_has_an_approved_route(self):
        tools = json.loads((ROOT / 'data/tools.json').read_text())
        with patch.object(dc, 'check', return_value=('pass', dc.PASSED)) as check:
            rows = dc.observe(tools, None, NOW)
        expected = {t['id'] for t in tools if t['access'] == 'browser' and t['hosting'] != 'external'}
        self.assertEqual(set(rows), {t['id'] for t in tools})
        # Workers call the mock concurrently. Its separate call_count increment
        # can lose updates. Check every recorded ID and its multiplicity together.
        self.assertCountEqual([c.args[0] for c in check.call_args_list], expected)
        self.assertTrue(all(row['state'] == 'na' for key, row in rows.items() if key not in expected))

    @patch.object(dc, 'build_opener')
    def test_no_credentials_installs_external_requests_or_redirects(self, make):
        opener = make.return_value
        opener.open.return_value = Response()
        with patch.dict('os.environ', {'GH_TOKEN': 'private', 'GITHUB_TOKEN': 'private'}):
            self.assertEqual(dc.observe([TOOL], None, NOW)['demo']['state'], 'pass')
        make.assert_called_once_with(dc.NoRedirect)
        req = opener.open.call_args.args[0]
        self.assertEqual(req.full_url, URL)
        self.assertEqual(req.get_method(), 'GET')
        self.assertEqual({name.lower() for name, value in req.header_items()},
                         {'accept', 'user-agent', 'accept-encoding'})
        for changes in ({'access': 'install'}, {'hosting': 'external'}, {'url': URL + '?user=private'},
                        {'url': '//elsewhere.example/demo/'}, {'id': '..', 'url': '/../'},
                        {'id': 'a/b', 'url': '/a/b/'}, {'url': 'https://coolcode.ca.example/demo/'},
                        {'url': 'https://coolcode.ca@elsewhere.example/demo/'}):
            slug = changes.get('id', 'demo')
            self.assertIn(dc.observe([{**TOOL, **changes}], None, NOW)[slug]['state'], ('na', 'unknown'))
        opener.open.assert_called_once()
        redirect = dc.NoRedirect()
        self.assertIsNone(redirect.redirect_request(Request(URL), None, 302, '', {}, 'https://elsewhere.example/'))

    @patch.object(dc, 'build_opener')
    def test_gzip_keeps_the_html_sample_limit_and_checks_for_truncation(self, make):
        for data, expected in ((gzip.compress(PAGE), ('pass', dc.PASSED)),
                               (gzip.compress(PAGE + b' ' * dc.READ_LIMIT), ('pass', dc.PREFIX)),
                               (gzip.compress(PAGE)[:-2], None)):
            response = Response(data)
            response.headers['Content-Encoding'] = 'gzip'
            make.return_value.open.return_value = response
            row = dc.observe([TOOL], None, NOW)['demo']
            if expected is None:
                self.assertEqual(row['state'], 'unknown')
            else:
                self.assertEqual((row['state'], row['detail']), expected)

    def test_200_must_identify_the_tool_even_for_generic_copy(self):
        for damaged in (PAGE.replace(b'/demo/', b'/another/'), PAGE.replace(b'"demo"', b'"other"'),
                        PAGE.replace(b'Public records', b'404 Not Found'),
                        PAGE.replace(b'Find historical records', b'Just a moment...'),
                        PAGE.replace(b'</head>', b'<meta http-equiv="Refresh" content="0"></head>'),
                        PAGE.replace(b'<title>', b'<title>duplicate</title><title>'),
                        b'<html><head><title>Empty</title></head></html>'):
            self.assertEqual(dc.inspect_page('demo', damaged)[0], 'failed')
        self.assertEqual(dc.inspect_page('demo', PAGE.replace(b'canonical', b'stylesheet'))[0], 'unknown')
        self.assertEqual(dc.inspect_page('demo', PAGE.replace(b'<h1>Public records</h1>', b''))[0], 'unknown')
        self.assertEqual(dc.inspect_page('demo', PAGE.split(b'</body>')[0])[0], 'unknown')
        varying = PAGE.replace(b' data-tool-id="demo"', b'').replace(
            b'<h1>Public records</h1>', b'<main><canvas></canvas></main>')
        self.assertEqual(dc.inspect_page('demo', varying), ('pass', dc.PASSED))

    @patch.object(dc, 'build_opener')
    def test_partial_documents_mismatches_and_bounded_sampling(self, make):
        opener = make.return_value
        short = Response()
        short.headers.replace_header('Content-Length', str(len(PAGE) + 30))
        dup = Response()
        dup.headers['Content-Length'] = '7'
        for response, state in ((short, 'failed'), (dup, 'unknown'), (Response(status=206), 'failed'),
                                (Response(url=URL + 'other/'), 'failed'),
                                (Response(media_type='application/json'), 'failed')):
            opener.open.return_value = response
            self.assertEqual(dc.observe([TOOL], None, NOW)['demo']['state'], state)
        big = Response(PAGE + b' ' * (dc.READ_LIMIT * 2))
        opener.open.return_value = big
        self.assertEqual(dc.observe([TOOL], None, NOW)['demo']['detail'], dc.PREFIX)
        self.assertEqual(big.bytes_read, dc.READ_LIMIT + 1)

    @patch.object(dc, 'build_opener')
    def test_failures_contain_no_raw_messages(self, make):
        opener = make.return_value
        for code, state in ((404, 'failed'), (302, 'failed'), (503, 'failed'), (429, 'unknown'),
                            (403, 'unknown'), (None, 'unknown')):
            opener.open.side_effect = (HTTPError(URL, code, 'private', {}, None)
                                       if code else TimeoutError('private'))
            row = dc.observe([TOOL], None, NOW)['demo']
            self.assertEqual(row['state'], state)
            self.assertNotIn('private', row['detail'])

    @patch.object(dc, 'check')
    def test_cache_uses_original_time_and_retries_failed_tools_earlier(self, check):
        for state, detail, hours in (('pass', dc.PASSED, 24), ('failed', 'Failed', 4), ('unknown', 'Unknown', 4)):
            check.return_value = state, detail
            old = dc.observe([TOOL], None, NOW)
            check.reset_mock()
            self.assertEqual(dc.observe([TOOL], old, NOW + timedelta(hours=hours - 1)), old)
            check.assert_not_called()
            for age in (-1, hours):
                self.assertNotEqual(dc.observe([TOOL], old, NOW + timedelta(hours=age)), old)
            dc.observe([TOOL], old, NOW, fresh=True)
            self.assertEqual(check.call_count, 3)
        for broken in (None, 'missing', {'state': 'pass', 'detail': dc.PASSED, 'checked_at': 'bad date'}):
            self.assertFalse(dc.reusable(broken, NOW))

    def test_no_time_left_records_a_gap_and_prioritizes_it_next_run(self):
        with patch.object(dc, 'BUDGET', 0), patch.object(dc, 'build_opener') as make:
            old = dc.observe([TOOL], None, NOW)
            make.assert_not_called()
            self.assertEqual(old['demo']['state'], 'unknown')
        other = {**TOOL, 'id': 'other', 'url': '/other/'}
        old['other'] = {'state': 'pass', 'detail': dc.PASSED, 'checked_at': NOW.isoformat()}
        with patch.object(dc, 'WORKERS', 1), patch.object(dc, 'check', return_value=('pass', dc.PASSED)) as check:
            dc.observe([other, TOOL], old, NOW + timedelta(hours=1), fresh=True)
            self.assertEqual([c.args[0] for c in check.call_args_list], ['demo', 'other'])
        self.assertFalse(dc.reusable(old['demo'], NOW))


if __name__ == '__main__':
    unittest.main()
