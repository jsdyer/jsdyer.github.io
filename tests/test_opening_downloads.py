import gzip
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
from audit_first_load import Captures, Downloads


class OpeningDownloadsTests(unittest.IsolatedAsyncioTestCase):
    def test_count_encoded_bytes_but_replay_http_decoded_bodies(self):
        data = b"abc" * 2000
        body = gzip.compress(data)
        response = {"status": 200, "headers": {"content-encoding": "gzip", "content-type": "text/plain"},
                    "body": body}
        totals = Downloads()
        replay = totals.record(response, 'fetch', True)
        self.assertEqual(replay['body'], data)
        self.assertEqual(replay['headers'], {'content-type': 'text/plain'})
        self.assertIn('content-encoding', response['headers'])
        self.assertEqual(totals.summary()['bytes'], len(body))

    def test_application_gzip_and_external_assets(self):
        packed = gzip.compress(b'{"value":1}')
        totals = Downloads()
        response = {"headers": {}, "body": packed}
        self.assertEqual(totals.record(response, 'fetch', True)['body'], packed)
        totals.record({"headers": {}, "body": b'abc'}, 'image', False)
        self.assertEqual(totals.summary(), {'bytes': len(packed) + 3, 'requests': 2,
                                           'by_type': {'fetch': len(packed), 'external': 3},
                                           'largest_bytes': len(packed)})

    async def test_separate_cache_for_compressed_requests(self):
        with tempfile.TemporaryDirectory() as path:
            for budget, body in ((None, b'plain'), (1000, b'compressed')):
                client = Captures(Path(path), budget)
                with patch.object(client, 'download', return_value=({'status': 200, 'headers': {}}, body)) as read:
                    for _ in range(2):
                        self.assertEqual((await client.response('https://coolcode.ca/tool/'))['body'], body)
                    read.assert_called_once()
