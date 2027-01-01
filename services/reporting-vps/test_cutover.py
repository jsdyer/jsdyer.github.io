"""No network or systemd. Exercise the same release and audit paths as the CLI."""
from contextlib import redirect_stdout
import hmac
import io
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from urllib.error import HTTPError
import uuid

import check_direct
import cutover as ct
import test_seed


class Response(io.BytesIO):
    status = 200

    def __init__(self, value):
        super().__init__(json.dumps(value).encode())


class HandoffTest(unittest.TestCase):
    def setUp(self):
        fixture = test_seed.SeedTest()
        fixture.setUp()
        self.addCleanup(fixture.doCleanups)
        self.fixture = fixture
        home = tempfile.TemporaryDirectory()
        self.addCleanup(home.cleanup)
        self.output = io.StringIO()
        self.enterContext(redirect_stdout(self.output))
        for name in ('DATA', 'ARCHIVE', 'CONFIG'):
            folder = Path(home.name) / name
            self.enterContext(patch.object(ct, name, folder))
            if name != 'ARCHIVE':
                folder.mkdir(0o700)
        self.first = 1800000000000
        self.clock = self.first + 150000
        self.data = dict(phase='capture', firstDelivery=self.first, lastDelivery=self.first,
                         pending=3, applied=0, duplicates=0, seedRaw=None, raw=None, error=None)
        self.update()
        self.url = 'https://example.org/coolcode-intake/v1'
        self.keys = ['a' * 64, 'b' * 64]
        for role, key in zip(('visitor', 'robot'), self.keys):
            path = ct.CONFIG / role
            path.write_text(self.url + '#' + key + '\n')
            path.chmod(0o600)
        self.requests = []
        self.enterContext(patch.object(ct, 'build_opener', return_value=self))
        self.enterContext(patch.object(ct, 'millis', side_effect=lambda: self.clock))
        self.enterContext(patch.object(ct, 'reader', return_value=fixture.query))
        self.stop = self.enterContext(patch.object(ct, 'stop_mirror'))
        self.sleep = self.enterContext(patch.object(ct.time, 'sleep', side_effect=self.tick))

    def update(self, **kwargs):
        self.data.update(kwargs)
        (ct.DATA / 'status.json').write_text(json.dumps(self.data))

    def tick(self, seconds):
        self.clock += int(seconds * 1000)
        if (ct.DATA / ct.MARKER).exists():
            (ct.DATA / ct.READY).rename(ct.DATA / 'reports.sqlite')
            self.update(phase='live', pending=0, applied=3, seedRaw=12, raw=15)

    def open(self, req, timeout):
        self.assertEqual(timeout, 15)
        self.assertEqual(req.full_url, self.url)
        self.assertEqual(req.get_header('User-agent'), 'CoolCodeReporting/1.0 (+https://coolcode.ca/)')
        self.assertEqual(req.get_header('Accept'), 'application/json')
        if req.get_method() == 'GET':
            return Response({'service': 'coolcode-reporting', 'version': 1})
        index = len(self.requests)
        data = json.loads(req.data)
        self.assertEqual(data, dict(op='probe', v=1, id=data['id']))
        self.assertEqual(uuid.UUID(data['id']).version, 4)
        stamp = req.get_header('X-cc-time')
        self.assertEqual(stamp, str(self.clock))
        mac = hmac.digest(self.keys[index // 2 % 2].encode(), stamp.encode() + b'\n' + req.data, 'sha256')
        self.assertEqual(req.get_header('X-cc-signature'), mac.hex())
        duplicate = data['id'] in self.requests
        self.requests.append(data['id'])
        return Response(dict(ok=True, duplicate=duplicate))

    def test_probes_signed_and_distinct(self):
        ct.probe()
        self.assertEqual(len(self.requests), 4)
        self.assertEqual(self.requests[0], self.requests[1])
        self.assertEqual(self.requests[2], self.requests[3])
        self.assertNotEqual(self.requests[0], self.requests[2])
        self.assertNotIn(self.keys[0], self.output.getvalue())
        self.assertFalse(self.fixture.calls)

    def test_blocked_health_stops_before_mirror_and_d1_with_safe_diagnostic(self):
        error = HTTPError(self.url, 403, 'private', {'CF-Ray':'0123456789abcdef-YHZ'},
                          io.BytesIO(b'private-response'))
        with patch.object(self, 'open', side_effect=error):
            with self.assertRaisesRegex(ct.Refused, 'Receiver health GET returned HTTP 403') as caught:
                ct.finish()
        self.assertIn('0123456789abcdef-YHZ', str(caught.exception))
        self.assertNotIn('private', str(caught.exception))
        self.stop.assert_not_called()
        self.assertFalse(self.fixture.calls)
        self.assertEqual(ct.status()['pending'],3)

    def test_direct_checks_identify_client_and_keep_retired_event(self):
        self.update(phase='live',pending=0,raw=3,seedRaw=2)
        event = Response({})
        event.status = 204
        total = Response({'views':3, 'opens':{'views':1}, 'filtered':{'views':2}})
        poll = Response({'active':None,'settings':{},'v2':{},'ageSeconds':0})
        for message in (event,total,poll):
            message.headers = {'Access-Control-Allow-Origin':'https://coolcode.ca'}
        with patch.object(check_direct.urllib.request, 'build_opener', return_value=self), \
             patch.object(self, 'open', side_effect=[event,total,poll]) as send:
            check_direct.check()
        self.assertEqual(send.call_count, 3)
        self.assertEqual(send.call_args_list[2].args[0].full_url,'https://intake.coolcode.ca/poll')
        for call in send.call_args_list:
            self.assertEqual(call.args[0].get_header('User-agent'),ct.USER_AGENT)
        self.assertEqual(json.loads(send.call_args_list[0].args[0].data),{'type':'missing'})

    def test_probe_requires_true_duplicate(self):
        with patch.object(self, 'open', side_effect=lambda req, **kw: Response(
                {'service':'coolcode-reporting','version':1} if not req.data else {'ok':True,'duplicate':False})):
            with self.assertRaisesRegex(ct.Refused, 'deduplication'):
                ct.finish()
        self.stop.assert_not_called()

    def test_no_probes_or_raw_errors_pass_as_traffic(self):
        self.update(firstDelivery=0, lastDelivery=0, pending=0)
        with self.assertRaisesRegex(ct.Refused, 'real queued delivery'):
            ct.finish()
        self.update(firstDelivery=self.first, pending=1, error='private-event')
        ct.show(ct.status())
        self.assertNotIn('private-event', self.output.getvalue())
        with self.assertRaisesRegex(ct.Refused, 'reports an error'):
            ct.finish()
        self.stop.assert_not_called()
        self.assertFalse(self.fixture.calls)

    def test_cutover_then_audit_detects_late_d1_change(self):
        self.clock = self.first + 148500
        self.stop.side_effect = lambda: self.assertGreaterEqual(self.clock, self.first + 150000)
        original = ct.publish
        published = []
        def observe(directory, name, contents):
            if name == ct.MARKER:
                self.assertEqual(json.loads(contents)['sha256'], ct.seed.digest(ct.DATA / ct.READY))
            original(directory, name, contents)
            published.append(name)
        with patch.object(ct, 'publish', side_effect=observe):
            ct.finish()
        self.assertEqual(published, [ct.READY, ct.MARKER])
        self.assertEqual(ct.status()['phase'], 'live')
        self.assertEqual(ct.ARCHIVE.stat().st_mode & 0o777, 0o700)
        archived, = ct.ARCHIVE.glob('seed-*.sqlite')
        self.assertEqual(ct.seed.digest(archived), ct.seed.digest(ct.DATA / 'reports.sqlite'))
        self.assertEqual((ct.DATA / ct.MARKER).stat().st_mode & 0o777, 0o600)
        self.assertEqual((ct.DATA / 'reports.sqlite').stat().st_uid, ct.DATA.stat().st_uid)
        with self.assertRaises(ct.Refused):
            ct.finish()
        self.stop.assert_called_once()
        self.fixture.db.execute('UPDATE counter_snapshot SET checked=checked+1')
        self.fixture.db.execute('UPDATE public_page_totals SET stamp=stamp+1')
        self.fixture.db.execute('DELETE FROM owner_traffic_exclusions')
        ct.audit()
        self.fixture.db.execute('UPDATE counts SET total=total+1')
        with self.assertRaisesRegex(ct.Refused, 'differs in counts'):
            ct.audit()
        (ct.DATA / ct.MARKER).write_text('{}')
        with self.assertRaisesRegex(ct.Refused, 'identify'):
            ct.audit()

    def test_seed_check_failure_leaves_queue_and_no_signal(self):
        original = ct.seed.publish
        def transient(path, request, check=False):
            if check:
                self.fixture.db.execute('UPDATE public_page_totals SET stamp=stamp+1')
            return original(path, request, check)
        with patch.object(ct.seed, 'publish', side_effect=transient):
            with self.assertRaisesRegex(ct.Refused, 'differs in public_page_totals'):
                ct.finish()
        self.assertEqual(len(list(ct.ARCHIVE.glob('*.sqlite'))), 1)
        self.assertFalse((ct.DATA / ct.READY).exists())
        self.assertFalse((ct.DATA / ct.MARKER).exists())
        self.assertEqual(ct.status()['pending'], 3)

    def test_rejects_interrupted_seed_and_symlinks(self):
        (ct.DATA / ct.READY).symlink_to(ct.DATA / 'missing')
        with self.assertRaisesRegex(ct.Refused, 'already exist'):
            ct.finish()
        with self.assertRaises(FileExistsError):
            ct.publish(ct.DATA, ct.READY, b'content')
        self.assertFalse((ct.DATA / 'missing').exists())
        self.stop.assert_not_called()

    def test_resume_only_an_intact_seed_after_a_fresh_comparison(self):
        original = ct.publish
        def interrupt(directory, name, content):
            if name == ct.MARKER:
                raise InterruptedError()
            original(directory, name, content)
        with patch.object(ct, 'publish', side_effect=interrupt):
            with self.assertRaises(InterruptedError):
                ct.finish()
        staged = ct.DATA / ct.READY
        self.assertFalse((ct.DATA / ct.MARKER).exists())
        identity = staged.stat()
        before = {p: p.read_bytes() for p in ct.ARCHIVE.iterdir()}
        self.fixture.db.execute('DELETE FROM owner_traffic_exclusions')
        with self.assertRaisesRegex(ct.Refused, 'owner_traffic_exclusions'):
            ct.finish()
        self.assertFalse((ct.DATA / ct.MARKER).exists())
        self.fixture.db.rollback()
        self.fixture.calls.clear()
        ct.finish()
        self.assertTrue(any('FROM "counts"' in q for q in self.fixture.calls))
        self.assertEqual({p: p.read_bytes() for p in ct.ARCHIVE.iterdir()}, before)
        self.assertEqual((ct.DATA / 'reports.sqlite').stat().st_ino, identity.st_ino)
        self.assertEqual(ct.status()['phase'], 'live')

    def test_unverified_stage_blocks_promotion_without_d1_request(self):
        ct.publish(ct.DATA, ct.READY, b'not an archived seed')
        with self.assertRaisesRegex(ct.Refused, 'No verified archive'):
            ct.finish()
        self.stop.assert_not_called()
        self.assertFalse(self.fixture.calls)

    def test_missing_input_snapshot_or_reset_during_drain(self):
        self.clock = self.first
        self.sleep.side_effect = lambda seconds: self.update(firstDelivery=self.first - 1)
        with self.assertRaisesRegex(ct.Refused, 'boundary changed'):
            ct.finish()
        self.stop.assert_not_called()

    def test_stop_timer_and_wait_for_pending_service(self):
        with patch.object(ct, 'systemctl', side_effect=['', 'inactive', 'disabled', 'activating', 'inactive']) as run:
            self.real_stop()
        self.assertEqual(run.call_args_list[0].args, ('disable', '--now', 'coolcode-analytics.timer'))
        self.assertEqual(run.call_args.args[-1], 'coolcode-analytics.service')
        self.sleep.assert_called_once_with(3)

    real_stop = staticmethod(ct.stop_mirror)


if __name__ == '__main__':
    unittest.main()
