from pathlib import Path
import sys
import unittest
from unittest.mock import MagicMock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
from refresh_dates import fetch_metadata, refresh


class PublishedMetadata(unittest.TestCase):
    url = 'https://coolcode.ca/example/summary.json'

    def response(self, raw, headers=None, status=200):
        r = MagicMock(headers=headers or {}, status=status)
        r.read.return_value = raw
        return r

    @patch('refresh_dates.build_opener')
    def test_incomplete_or_ambiguous_data_keeps_last_good_capture(self, opener):
        raw = b'{"date":"2026-12-16","rows":19}'
        for response in (self.response(raw, {'Content-Length': '200'}),
                         self.response(raw, status=206),
                         self.response(raw, {'Content-Range': 'bytes 0-29/200'}),
                         self.response(raw[:-1]+b',"row\\u0073":19}'),
                         self.response(raw[:-1]+b',"region":{"a":2,"a":1}}'),
                         self.response(raw[:-1]+b',"reading":1e999}'),
                         self.response(raw[:-1]+b',"reading":NaN}')):
            opener.return_value.open.return_value.__enter__.return_value = response
            p = dict(url=self.url, path=['date'], label='Checked', value='2026-12-01',
                     count_at=dict(path=['rows'],unit='sites'), count=18)
            errors = {}
            refresh([dict(id='example', data_info={'probes': [p]})],problems=errors)
            self.assertEqual(errors[('example',0)],'Invalid source response')
            self.assertEqual((p['value'],p['count'],p['unavailable']),('2026-12-01',18,True))

    @patch('refresh_dates.build_opener')
    def test_utf8_byte_lengths_and_streamed_output(self,opener):
        raw = '{"Montréal":[0,-2.5,null]}'.encode()
        for headers in ({},{'Content-Length':str(len(raw))}):
            opener.return_value.open.return_value.__enter__.return_value = self.response(raw,headers)
            self.assertEqual(fetch_metadata(self.url),{'Montréal':[0,-2.5,None]})
