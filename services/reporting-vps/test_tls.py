from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch

import tls

SITES = """VirtualHost configuration:
*:443                  is a NameVirtualHost
         default server example.test (/etc/httpd/conf.d/ssl.conf:9)
         port 443 namevhost example.test (/etc/httpd/conf.d/ssl.conf:9)
         port 443 namevhost other.example.test (/etc/httpd/conf.d/other.conf:4)
                 alias site.example.test
*:80                   example.test (/etc/httpd/conf.d/main.conf:2)
Main DocumentRoot: "/var/www/html"
"""


class Vhosts(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = root = Path(tmp.name)
        self.enterContext(patch.multiple(tls, ROOT=root, CHALLENGE=root / 'port80.conf',
                                         HTTPS=root / 'port443.conf', ROUTES=root / 'intake.routes'))
        self.enterContext(patch.object(tls.apache, 'run'))
        self.web = self.enterContext(patch.object(tls, 'webroot', return_value=root))
        self.site = self.enterContext(patch.object(tls.subprocess, 'check_output', return_value=SITES))
        self.run = self.enterContext(patch.object(tls.subprocess, 'run'))
        self.verify = self.enterContext(patch.object(tls, 'verify'))
        # Keep files separate from the placeholder webroot.
        tls.ROOT = root / 'root'
        (tls.ROOT / '.well-known').mkdir(parents=True)

    def test_health_check_and_certbot_webroot(self):
        self.assertEqual(tls.survey()[0]['80'], 'example.test (/etc/httpd/conf.d/main.conf:2)')
        tls.install()
        http = tls.CHALLENGE.read_bytes()
        https = tls.HTTPS.read_bytes()
        self.assertNotIn(b'IncludeOptional', http)
        self.assertIn(b'IncludeOptional', https)
        for host in [http, https]:
            self.assertIn(b'ServerName intake.coolcode.ca', host)
            self.assertIn(b'CustomLog /dev/null', host)
            self.assertIn(b'ErrorLog /dev/null', host)
            self.assertIn(b'ProxyPassInherit Off', host)
            self.assertNotIn(b'Listen ', host)
        self.assertIn('--webroot', self.run.call_args.args[0])
        self.assertIn('--deploy-hook', self.run.call_args.args[0])
        self.assertNotIn('--apache', self.run.call_args.args[0])
        self.assertEqual([x.args[1] for x in self.verify.call_args_list], [False, True])

    def test_existing_global_http_no_new_default(self):
        self.site.return_value = SITES.replace('*:80', '*:81')
        tls.install()
        self.assertFalse(tls.CHALLENGE.exists())
        self.assertEqual(self.verify.call_args_list[0].args, (Path('/var/www/html'), False))

    def test_reject_existing_alias_or_name_or_no_default(self):
        for case in [SITES.replace('alias site.example.test', 'wild alias *.coolcode.ca'),
                     SITES.replace('other.example.test', tls.INTAKE),
                     SITES.replace('*:443', '*:8443')]:
            self.site.return_value = case
            with self.assertRaises(tls.Refused):
                tls.install()
        self.run.assert_not_called()
        self.assertFalse(tls.CHALLENGE.exists())
        self.assertFalse(tls.HTTPS.exists())

    def test_roll_back_new_files_after_challenge_or_https_failure(self):
        self.verify.side_effect = tls.Refused()
        with self.assertRaises(tls.Refused):
            tls.install()
        self.run.assert_not_called()
        self.assertFalse(tls.CHALLENGE.exists())
        self.verify.side_effect = [None, tls.Refused()]
        with self.assertRaises(tls.Refused):
            tls.install()
        self.assertFalse(tls.CHALLENGE.exists())
        self.assertFalse(tls.HTTPS.exists())

    def test_cannot_replace_changed_default_or_someone_elses_site(self):
        self.site.side_effect = [SITES, SITES.replace('default server example.test', 'default server changed.test')]
        with self.assertRaises(tls.Refused):
            tls.install()
        self.run.assert_not_called()
        self.assertFalse(tls.CHALLENGE.exists())
        self.site.side_effect = None
        tls.CHALLENGE.write_bytes(b'existing')
        with self.assertRaises(tls.Refused):
            tls.install()
        self.assertEqual(tls.CHALLENGE.read_bytes(), b'existing')

    def test_certbot_failure_keeps_preexisting_configuration(self):
        tls.CHALLENGE.write_bytes(tls.virtualhost(False))
        self.run.side_effect = subprocess.CalledProcessError(1, 'certbot')
        with self.assertRaises(subprocess.CalledProcessError):
            tls.install()
        self.assertTrue(tls.CHALLENGE.exists())
        self.assertFalse(tls.HTTPS.exists())


if __name__ == '__main__':
    unittest.main()
