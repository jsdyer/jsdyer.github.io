import base64
import hashlib
import io
import os
from pathlib import Path
import sys
import unittest
from unittest.mock import Mock, patch
from urllib.error import HTTPError

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import sync_operations as ops


class RefreshTests(unittest.TestCase):
    tools = [{'source': 'https://github.com/jsdyer/example'}]
    repo = dict(name='example', full_name='jsdyer/example', default_branch='release/current', private=False)
    data = b'name: example\n'
    sha = hashlib.sha1(b'blob %d\0' % len(data) + data).hexdigest()
    path = '.github/workflows/example.yml'
    item = dict(type='file', path=path, sha=sha)

    def test_paginated_metadata_and_verified_public_bytes(self):
        page = [dict(name=f'r{i}', full_name=f'jsdyer/r{i}') for i in range(100)]
        fetch = Mock(side_effect=[page, [self.repo], [self.item]])
        with patch.object(ops, 'read_bytes', return_value=self.data) as raw, \
                patch.object(ops, 'parse_repository', return_value='parsed') as parse:
            self.assertEqual(ops.refresh_registry(self.tools, [], fetch), ['parsed'])
        paths = [c.args[0] for c in fetch.call_args_list]
        self.assertIn('page=2', paths[1])
        self.assertEqual(paths[2], '/repos/jsdyer/example/contents/.github/workflows?ref=release%2Fcurrent')
        url, headers = raw.call_args.args
        self.assertEqual(url, 'https://raw.githubusercontent.com/jsdyer/example/refs/heads/release/current/' + self.path)
        self.assertNotIn('Authorization', headers)
        parse.assert_called_once_with('jsdyer/example', 'release/current', {self.path: self.data.decode()})

    def test_missing_or_private_inventory_entry_stops_refresh(self):
        for batch in ([], [dict(self.repo, private=True)]):
            fetch = Mock(return_value=batch)
            with self.assertRaises(ValueError):
                ops.refresh_registry(self.tools, [], fetch)
            fetch.assert_called_once()

    def test_missing_directory_is_empty_but_other_errors_stop_refresh(self):
        with patch.object(ops, 'parse_repository') as parse:
            missing = HTTPError('url', 404, 'missing', {}, io.BytesIO())
            ops.refresh_registry(self.tools, [], Mock(side_effect=[[self.repo], missing]))
            parse.assert_called_once_with('jsdyer/example', 'release/current', {})
            with self.assertRaises(OSError):
                ops.refresh_registry(self.tools, [], Mock(side_effect=[[self.repo], OSError('offline')]))

    def test_stale_or_unavailable_raw_uses_verified_exact_revision(self):
        fetch = Mock(return_value=dict(encoding='base64', content=base64.encodebytes(self.data)))
        args = ('jsdyer/example', 'main', self.path, self.sha, fetch)
        with patch.object(ops, 'read_bytes', side_effect=[b'stale', OSError('offline'), b'stale']):
            for _ in range(2):
                self.assertEqual(ops.read_workflow(*args), self.data.decode())
                fetch.assert_called_with('/repos/jsdyer/example/git/blobs/' + self.sha)
            fetch.return_value['content'] = base64.encodebytes(b'wrong revision')
            with self.assertRaisesRegex(ValueError, 'did not match'):
                ops.read_workflow(*args)


@patch.object(ops.time, 'sleep')
@patch.object(ops, 'build_opener')
class RemoteReadTests(unittest.TestCase):
    path = '/repos/jsdyer/example/contents/.github/workflows?ref=main'

    def error(self, status, headers=None):
        return HTTPError('url', status, 'private reason', headers or {}, io.BytesIO(b'private body'))

    def test_short_cooldown_then_success(self, opener, sleep):
        get = opener.return_value.open
        get.side_effect = [self.error(429, {'Retry-After': '4'}), io.BytesIO(b'[]')]
        with patch.dict(os.environ, GH_TOKEN='test-only'):
            self.assertEqual(ops.read_api(self.path), [])
        self.assertEqual(get.call_args.args[0].get_header('Authorization'), 'Bearer test-only')
        sleep.assert_called_once_with(4)

    def test_exhausted_quota_stops_without_leaking_body_or_query(self, opener, sleep):
        opener.return_value.open.side_effect = self.error(403, {
            'X-RateLimit-Remaining': '0', 'X-RateLimit-Reset': '2000000000'})
        with patch.object(ops.time, 'time', return_value=1900000000), self.assertRaises(OSError) as caught:
            ops.read_api(self.path)
        message = str(caught.exception)
        for expected in ('jsdyer/example', 'HTTP 403', 'remaining 0', 'quota resets', 'rerun'):
            self.assertIn(expected, message)
        self.assertNotIn('private', message)
        self.assertNotIn('?ref', message)
        sleep.assert_not_called()

    def test_plain_forbidden_is_not_retried(self, opener, sleep):
        opener.return_value.open.side_effect = self.error(403)
        with self.assertRaisesRegex(OSError, 'HTTP 403'):
            ops.read_api(self.path)
        sleep.assert_not_called()

    def test_transient_retries_are_bounded(self, opener, sleep):
        get = opener.return_value.open
        get.side_effect = [TimeoutError(), self.error(503), self.error(502)]
        with self.assertRaisesRegex(OSError, 'HTTP 502'):
            ops.read_api(self.path)
        self.assertEqual(get.call_count, 3)
        self.assertEqual(sleep.call_count, 2)
