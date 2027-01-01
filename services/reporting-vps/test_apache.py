"""Offline tests of the Apache installer, including a failed graceful reload."""
import email.message
import os
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch

import apache


class Apache(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name) / 'cc.conf'
        self.host = 'reports.example.test'
        self.data = apache.configuration(self.host)
        self.enterContext(patch.object(apache, 'DROP', self.path))
        self.run = self.enterContext(patch.object(apache, 'run'))
        self.probe = self.enterContext(patch.object(apache, 'probe'))
        self.enterContext(patch.object(apache.time, 'sleep'))

    def test_scope(self):
        for name in ['example.com/', '127.0.0.1', 'example.org\nRequire all granted', 'x.y:443', 'a.', '*.example.test']:
            with self.assertRaises(apache.Refused):
                apache.configuration(name)
        self.assertIn(b'<LocationMatch "^/coolcode-intake/v1$">', self.data)
        self.assertIn(b'ProxyPassMatch http://127.0.0.1:18761 ', self.data)
        self.assertIn(b"HTTPS} == 'on'", self.data)
        self.assertIn(b"ssl('SSL_TLS_SNI')", self.data)
        self.assertIn(b"req('Host')", self.data)
        self.assertIn(b'THE_REQUEST', self.data)
        self.assertIn(b'RequestHeader unset Authorization', self.data)
        self.assertIn(b'RequestHeader unset Cookie', self.data)
        self.assertNotIn(b'Listen ', self.data)
        self.assertNotIn(b'<VirtualHost', self.data)

    def test_dedicated_public_paths_and_peer(self):
        self.assertNotIn(b'^/event$', self.data)
        self.assertNotIn(b'^/total$', self.data)
        config = apache.configuration(apache.INTAKE)
        self.assertIn(b'<LocationMatch "^/event$">', config)
        self.assertIn(b'<LocationMatch "^/total$">', config)
        self.assertIn(b'(POST|OPTIONS) /event HTTP/', config)
        self.assertIn(b'(GET|OPTIONS) /total HTTP/', config)
        self.assertIn(b'(GET|OPTIONS) /poll HTTP/', config)
        self.assertNotIn(b'^/poll$', self.data)
        self.assertEqual(config.count(b'LimitRequestBody 1024'), 3)
        self.assertNotIn(b'no-store', config.split(b'<LocationMatch "^/total$">')[-1].split(b'</LocationMatch>')[0])
        self.assertEqual(config.count(b'RequestHeader set X-CC-Peer "expr=%{CONN_REMOTE_ADDR}"'), 3)
        self.assertEqual(config.count(b'RequestHeader unset CF-Connecting-IP'), 1)
        self.assertEqual(config.count(b'RequestHeader unset Cookie'), 4)
        self.assertEqual(config.count(b'RequestHeader unset Authorization'), 4)
        route = self.path.parent / 'cc.routes'
        with patch.object(apache, 'ROUTES', route):
            apache.install(apache.INTAKE)
            self.assertEqual(route.read_bytes(), config)
            self.assertFalse(self.path.exists())

    def test_upgrade_only_from_known_dedicated_routes(self):
        host = apache.INTAKE
        original = apache.configuration(host, poll=False)
        with patch.object(apache, 'ROUTES', self.path):
            self.path.write_bytes(original + b'# custom')
            with self.assertRaises(apache.Refused):
                apache.install(host)
            self.assertEqual(self.path.read_bytes(), original + b'# custom')
            self.path.write_bytes(original)
            apache.install(host)
            apache.install(host)
            self.assertEqual(self.path.read_bytes(), apache.configuration(host))
            self.assertEqual(sum('reload' in call.args for call in self.run.call_args_list), 1)

    def test_failed_managed_upgrade_restores_original(self):
        original = apache.configuration(apache.INTAKE, poll=False)
        with patch.object(apache, 'ROUTES', self.path):
            self.path.write_bytes(original)
            self.probe.side_effect = [None] + [apache.Refused('failed verification')]*4
            with self.assertRaises(apache.Refused):
                apache.install(apache.INTAKE)
            self.assertEqual(self.path.read_bytes(), original)
            self.assertEqual(sum('reload' in call.args for call in self.run.call_args_list), 2)

    def test_repeat_install_only_reloads_once(self):
        apache.install(self.host)
        self.assertEqual(self.path.read_bytes(), self.data)
        self.assertEqual(self.probe.call_args_list[1].kwargs, {'vacant':True})
        apache.install(self.host)
        self.assertEqual(sum('reload' in call.args for call in self.run.call_args_list), 1)
        self.assertEqual(self.probe.call_args.args, (self.host,))

    def test_never_replaces_existing_files(self):
        self.path.write_bytes(b'private')
        with self.assertRaises(apache.Refused):
            apache.install(self.host)
        self.assertEqual(self.path.read_bytes(), b'private')
        self.path.unlink()
        self.path.symlink_to('absent')
        with self.assertRaises(apache.Refused):
            apache.install(self.host)
        self.assertTrue(self.path.is_symlink())

    def test_bad_config_never_reloads(self):
        self.run.side_effect = [None, None, subprocess.CalledProcessError(1, 'httpd')]
        with self.assertRaises(subprocess.CalledProcessError):
            apache.install(self.host)
        self.assertFalse(self.path.exists())
        self.assertFalse(any('reload' in call.args for call in self.run.call_args_list))

    def test_cannot_replace_an_active_route(self):
        self.probe.side_effect = [None,apache.Refused('already occupied')]
        with self.assertRaises(apache.Refused):
            apache.install(self.host)
        self.assertFalse(self.path.exists())
        self.assertFalse(any('reload' in call.args for call in self.run.call_args_list))

    def test_rollback_on_failed_verification_or_reload(self):
        self.probe.side_effect = [None,None] + [apache.Refused('fail')]*4
        with self.assertRaises(apache.Refused):
            apache.install(self.host)
        self.assertFalse(self.path.exists())
        self.assertEqual(sum('reload' in call.args for call in self.run.call_args_list), 2)
        self.run.reset_mock()
        self.probe.side_effect = None
        self.run.side_effect = [None,None,None,subprocess.CalledProcessError(1,'systemctl'),None,None]
        with self.assertRaises(subprocess.CalledProcessError):
            apache.install(self.host)
        self.assertFalse(self.path.exists())
        self.assertEqual(sum('reload' in call.args for call in self.run.call_args_list), 2)

    def test_does_not_rollback_someone_elses_file(self):
        def replace(*args, **kwargs):
            if self.path.exists():
                os.unlink(self.path)
                self.path.write_bytes(b'new')
                raise apache.Refused('failed')
        self.probe.side_effect = replace
        with self.assertRaisesRegex(apache.Refused, 'changed'):
            apache.install(self.host)
        self.assertEqual(self.path.read_bytes(), b'new')


class Probe(unittest.TestCase):
    def test_verified_certificate_no_redirects_exact_health(self):
        with patch.object(apache.http.client, 'HTTPSConnection') as connection:
            client = connection.return_value
            response = client.getresponse.return_value
            response.headers = email.message.Message()
            response.headers['Content-Type'] = 'application/json'
            response.status = 302
            with self.assertRaises(apache.Refused):
                apache.probe('reports.example.test')
            self.assertTrue(connection.call_args.kwargs['context'].check_hostname)
            self.assertEqual(client.request.call_count, 1)
            response.status = 200
            for data in [b'{"service":"coolcode-reporting","version":true}',
                         b'{"service":"coolcode-reporting","version":1,"extra":true}',
                         b'<html>', b' ' * 1050]:
                response.read.return_value = data
                with self.assertRaises(apache.Refused):
                    apache.probe('reports.example.test')
            response.read.return_value = b'{"service":"coolcode-reporting","version":1}'
            apache.probe('reports.example.test')
            self.assertEqual(client.request.call_args.args, ('GET',apache.PATH))


if __name__ == '__main__':
    unittest.main()
