"""Synthetic cgroup snapshots only. No Docker daemon or live data directory."""
from contextlib import redirect_stdout
from importlib.util import module_from_spec, spec_from_file_location
from io import StringIO
import json
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch

source = Path(__file__).resolve().parents[1] / 'services/reporting-vps/pressure.py'
spec = spec_from_file_location('reporting_pressure', source)
pressure = module_from_spec(spec)
spec.loader.exec_module(pressure)
IDENTIFIER = '8' * 64
NOW = 1798801200000


class ReportingPressure(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        base = Path(directory.name)
        self.root, self.proc, self.groups = base / 'data', base / 'proc', base / 'groups'
        self.root.mkdir()
        (self.proc / '321').mkdir(parents=True)
        self.group = self.groups / 'system.slice' / ('docker-' + IDENTIFIER + '.scope')
        self.group.mkdir(parents=True)
        self.membership = self.proc / '321/cgroup'
        self.membership.write_text('0::/' + str(self.group.relative_to(self.groups)) + '\n')
        self.command = self.enterContext(patch.object(pressure.subprocess, 'run'))
        self.command.return_value.stdout = '321 ' + IDENTIFIER + '\n'
        self.enterContext(patch.object(pressure.shutil, 'disk_usage')).return_value.free = 2**31

    def read(self, seconds=0):
        with patch.object(pressure.time, 'time_ns', return_value=(NOW + seconds * 1000) * 1_000_000), \
             patch.object(pressure.time, 'monotonic', return_value=seconds):
            return pressure.sample(self.root, self.proc, self.groups)

    def transcript(self, a, b):
        text = StringIO()
        with redirect_stdout(text):
            pressure.report(a, b)
        return text.getvalue()

    def test_realistic_delta_without_database_access(self):
        for name in pressure.FILES:
            (self.root / name).write_text('not a database')
        status = self.root / 'status.json'
        status.write_text(json.dumps(dict(phase='live', updated=NOW-1000, pending=9,
                                          applied=10, error=None, reviewError=False, opaque='PRIVATE')))
        (self.group / 'cpu.stat').write_text('usage_usec 1200\nuser_usec 900\n')
        (self.group / 'io.stat').write_text('8:0 rbytes=256 wbytes=100\n8:1 wbytes=400 rios=3\n')
        (self.group / 'io.pressure').write_text('some avg10=0.2 total=10\nfull avg10=0.1 total=5\n')
        start = self.read()
        command = self.command.call_args
        self.assertIn('unix:///var/run/docker.sock', command.args[0])
        self.assertNotIn('DOCKER_HOST', command.kwargs['env'])
        self.assertNotIn('.Config', str(command.args))
        (self.group / 'cpu.stat').write_text('usage_usec 15001200\n')
        (self.group / 'io.stat').write_text('8:1 wbytes=5520\n8:0 wbytes=5220\n')
        (self.group / 'io.pressure').write_text('some avg10=0.2 total=500010\n')
        status.write_text(json.dumps(dict(phase='live', updated=NOW+10000, pending=0,
                                          applied=19, error='PRIVATE', reviewError=True)))
        (self.root / 'reports.sqlite-wal').write_text('abc')
        end = self.read(10)
        self.assertEqual(pressure.rates(start, end), dict(cpu=150, writes=10240, ioWait=5))
        output = self.transcript(start, end)
        for label in ['150.00%', '1.00 KiB/s', 'I/O 5.00%', '2.000 → 2.000 GiB', 'change -11 bytes',
                      'queue pending 9', 'queue pending 0', 'receiver error True', 'review error False']:
            self.assertIn(label, output)
        self.assertNotIn('PRIVATE', output)
        self.assertNotIn(IDENTIFIER, output)

    def test_resets_host_replacement_and_device_changes_leave_unknowns(self):
        base = dict(time=0, identity=('x', 12, 42), cpu=100, writes={'8:0': 150})
        end = dict(base, time=2)
        self.assertEqual(pressure.rates(base, end), dict(cpu=0, writes=0))
        for change in [dict(time=0), dict(identity=('x', 12, 43)), dict(identity=('y', 12, 42)),
                       dict(cpu=1, writes={'8:0': 200, '8:1': 0})]:
            self.assertEqual(pressure.rates(base, dict(end, **change)), {})
        self.assertEqual(pressure.rates(base, dict(end, writes={'8:0': 1})), dict(cpu=0))
        for lines in [[], ['8:0 ios=10'], ['8:0 wbytes=-1'], ['8:0 wbytes=11', '8:0 wbytes=3']]:
            self.assertIsNone(pressure.written(lines))

    def test_no_daemon_stale_heartbeat_and_malformed_fields(self):
        self.command.side_effect = subprocess.TimeoutExpired(['PRIVATE'], 4)
        status = self.root / 'status.json'
        status.write_text(json.dumps(dict(phase='PRIVATE', applied='PRIVATE', error='PRIVATE',
                                          pending=False, reviewError='PRIVATE', updated=NOW-40000)))
        (self.root / 'reports.sqlite').symlink_to(status)
        start = self.read()
        self.assertNotIn('reports.sqlite', start)
        status.write_text('PRIVATE')
        output = self.transcript(start, self.read(3))
        self.assertNotIn('PRIVATE', output)
        self.assertIn('Container CPU unavailable', output)
        self.assertIn('check clock or heartbeat', output)
        self.assertIn('queue pending unavailable', output)

    def test_unrelated_cgroups_and_symlinks_are_skipped(self):
        (self.root / 'status.json').symlink_to(self.membership)
        for path in ['0::/', '0::/../docker-' + IDENTIFIER + '.scope', '1:cpu:/docker/' + IDENTIFIER]:
            self.membership.write_text(path)
            reading = self.read()
            self.assertNotIn('identity', reading)
            self.assertEqual(reading['status'], {})
