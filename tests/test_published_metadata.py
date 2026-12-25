from pathlib import Path
from email.message import Message
import gzip
import sys
import unittest
from unittest.mock import MagicMock, Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
from refresh_dates import fetch_metadata, refresh


class PublishedMetadata(unittest.TestCase):
    url = 'https://coolcode.ca/example/summary.json'

    def response(self, raw, headers=None, status=200):
        r = MagicMock(headers=Message(), status=status)
        r.geturl.return_value = self.url
        for name, value in (headers or {}).items():
            r.headers[name] = value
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

    @patch('refresh_dates.build_opener')
    def test_compression_reduces_transfer_without_weakening_metadata_checks(self, opener):
        raw = b'{"value":"' + b'a' * 512 + b'"}'
        wire = gzip.compress(raw)
        header = {'Content-Encoding': 'gzip', 'Content-Length': str(len(wire))}
        measure = Mock()
        opened = opener.return_value.open
        opened.return_value.__enter__.return_value = self.response(wire, header)
        self.assertEqual(fetch_metadata(self.url, measure=measure), {'value': 'a' * 512})
        self.assertEqual(opened.call_args.args[0].get_header('Accept-encoding'), 'gzip')
        measure.assert_called_once_with(len(wire), len(raw))
        for damaged in (self.response(wire, {**header, 'Content-Length': str(len(raw))}),
                        self.response(wire[:-1], {'Content-Encoding':'gzip'}),
                        self.response(wire[:-1] + b'x', header),
                        self.response(wire + gzip.compress(b' '), {'Content-Encoding':'gzip'}),
                        self.response(gzip.compress(b'{"a":1,"a":2}'), {'Content-Encoding':'gzip'}),
                        self.response(raw, {'Content-Encoding':'br'})):
            opened.return_value.__enter__.return_value = damaged
            with self.assertRaises(ValueError):
                fetch_metadata(self.url, measure=measure)
        opened.return_value.__enter__.return_value = self.response(wire, header)
        with patch('refresh_dates.MAX_BYTES', len(raw) - 1), self.assertRaises(ValueError):
            fetch_metadata(self.url, measure=measure)
        opened.return_value.__enter__.return_value = self.response(wire, header)
        opened.return_value.__enter__.return_value.geturl.return_value = 'https://raw.githubusercontent.com/jsdyer/x/main/y'
        fetch_metadata(self.url, measure=measure)
        measure.assert_called_once_with(len(wire), len(raw))
