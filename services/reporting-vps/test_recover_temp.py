"""Docker command and process handoff checks without access to a Docker daemon."""
from contextlib import redirect_stdout
import copy
import io
from types import SimpleNamespace
import unittest
from unittest.mock import patch

import apache
import recover_temp as repair


class Swap(unittest.TestCase):
    def setUp(self):
        self.enterContext(redirect_stdout(io.StringIO()))
        self.current = {'old': {'Name': '/' + repair.NAME, 'State': {'Running': True}},
                        'new': {'Name': '/' + repair.NEW, 'State': {'Running': False}}}
        self.enterContext(patch.object(repair, 'inspect', side_effect=self.current.__getitem__))
        self.commands = self.enterContext(patch.object(repair, 'docker', side_effect=self.docker))
        self.enterContext(patch.object(repair.time, 'sleep'))
        self.enterContext(patch.object(repair.ct, 'millis', return_value=100))
        self.enterContext(patch.object(repair.ct, 'status', return_value={'updated': 110}))
        self.probe = self.enterContext(patch.object(apache, 'probe'))

    def docker(self, command, who, *options):
        if command == 'stop':
            self.current[options[-1]]['State']['Running'] = False
        elif command == 'start':
            self.assertFalse(any(obj['State']['Running'] for obj in self.current.values()))
            self.current[who]['State']['Running'] = True
        elif command == 'rename':
            target = '/' + options[0]
            self.assertNotIn(target, [obj['Name'] for obj in self.current.values()])
            self.current[who]['Name'] = target
        else:
            self.fail(command)

    def test_probe_retries_during_startup(self):
        self.probe.side_effect = [apache.Refused('warming up'), None]
        repair.replace('old', 'new')
        self.assertEqual(self.probe.call_count, 2)
        self.assertEqual(self.current['new'], {'Name': '/' + repair.NAME, 'State': {'Running': True}})
        self.assertFalse(self.current['old']['State']['Running'])

    def test_failed_start_restores_original_on_current_files(self):
        initial = copy.deepcopy(self.current)
        self.probe.side_effect = apache.Refused('down')
        with self.assertRaises(repair.Refused):
            repair.replace('old', 'new')
        self.assertEqual(self.current, initial)

    def test_failed_rehearsal_never_stops_receiver(self):
        with patch.object(repair.snap, 'blocked', return_value={'pending': 100, 'raw': 120}), \
                patch.object(repair, 'inspect'), patch.object(repair, 'options'), \
                patch.object(repair, 'docker', return_value='') as cli, patch.object(repair.snap, 'snapshot'), \
                patch.object(repair, 'rehearse', return_value=(99, 121)):
            with self.assertRaises(repair.Refused):
                repair.recover()
            self.assertEqual([c.args[0] for c in cli.call_args_list], ['ps','ps'])

    def test_initial_release_and_security_options(self):
        old = copy.deepcopy(self.current['old'])
        old.update(Config={'Image': repair.IMAGE, 'Labels': {repair.LABEL: repair.RELEASE},
                           'User': '333:444', 'Env': []},
                   Image='image', HostConfig={'ReadonlyRootfs': True, 'NetworkMode': repair.NAME},
                   ProcessLabel='system_u:system_r:container_t:s0:c35,c680',
                   Mounts=[{'Type': 'bind', 'Destination': '/config', 'Source': str(repair.ct.CONFIG/'runtime'), 'RW': False},
                           {'Type': 'bind', 'Destination': '/data', 'Source': str(repair.ct.DATA), 'RW': True}])
        with patch.object(repair.ct, 'state', return_value=SimpleNamespace(st_uid=333, st_gid=444)), \
                patch.object(repair, 'docker', side_effect=['image','yes:1']):
            flags = repair.options(old)
            for flag in ['--read-only', 'SQLITE_TMPDIR=/data', 'label=level:s0:c35,c680', '--pull=never']:
                self.assertIn(flag, flags)
            old['Config']['Env'].append('SQLITE_TMPDIR=/data')
            with self.assertRaises(repair.Refused):
                repair.options(old)

    def test_only_fresh_replay_with_matching_ledger_accepted(self):
        before = dict(seedRaw=55, firstDelivery=80)
        result = dict(before, phase='live', error=None, pending=0, applied=201, raw=90)
        with patch.object(repair.ct, 'status', return_value=result), patch.object(repair.ct, 'show'), \
                patch.object(repair,'docker',side_effect=['201 90','200 90','201 89']):
            repair.wait_live(before, 200, 89)
            for _ in range(2):
                with self.assertRaises(repair.Refused):
                    repair.wait_live(before, 200, 89)
