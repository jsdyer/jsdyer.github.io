"""Offline only. Temporary test identity, no SSH, no real keys or reporting files."""
from pathlib import Path
import io
import os
import subprocess
import sys
import tarfile
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import remote


class RoundTrip(unittest.TestCase):
    def test_export_and_repeated_pull(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            vault = root / 'vault'
            vault.mkdir(mode=0o700)
            key = root / 'recipient.pem'
            private = root / 'test.key'
            subprocess.run(['openssl', 'req', '-x509', '-newkey', 'rsa:2048', '-noenc',
                            '-subj', '/CN=Fixture', '-keyout', private, '-out', key,
                            '-days', '1'], check=True, stderr=subprocess.PIPE)
            fixture = root / 'fixture'
            fixture.write_bytes(b'private data for the offline test')
            latest = root / 'latest'
            for day in (1, 2):
                remote.pack([(fixture, 'config/inbox')], 'a'*40, f'2027010{day}T110000Z',
                            key, root, os.getgid())
                self.assertNotIn(fixture.read_bytes(), latest.read_bytes())
                for _ in range(2):
                    remote.pull(['cat', str(latest)], vault)
                self.assertEqual(len(list(vault.iterdir())), day)
            saved = sorted(vault.iterdir())[-1]
            data = subprocess.check_output(['openssl', 'cms', '-decrypt', '-binary', '-inform', 'DER',
                                            '-in', saved, '-recip', key, '-inkey', private])
            with tarfile.open(fileobj=io.BytesIO(data)) as tar:
                self.assertEqual(tar.extractfile('config/inbox').read(), fixture.read_bytes())
                self.assertEqual(tar.extractfile('RELEASE').read(), b'a'*40 + b'\n')
            with self.assertRaises(ValueError):
                remote.pull(['sh', '-c', 'cat "$1"; exit 1', 'test', str(latest)], vault)
            saved.write_bytes(b'damaged')
            with self.assertRaises(ValueError):
                remote.pull(['cat', str(latest)], vault)
            self.assertEqual(saved.read_bytes(), b'damaged')
            prior = latest.read_bytes()
            with self.assertRaises(ValueError):
                remote.pack([(fixture.parent, 'wrong')], 'a'*40, '20270103T110000Z',
                            key, root, os.getgid())
            self.assertEqual(latest.read_bytes(), prior)
            for bad in [latest.read_bytes()[:-1], b'invalid\n', b'CC1 ../../bad\n']:
                latest.write_bytes(bad)
                with self.assertRaises(ValueError):
                    remote.pull(['cat', str(latest)], vault)
            self.assertEqual(len(list(vault.iterdir())), 2)


if __name__ == '__main__':
    unittest.main()
