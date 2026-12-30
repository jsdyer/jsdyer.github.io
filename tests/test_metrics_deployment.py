"""Verify the upload contains the RPC entry point and its HTTP implementation."""
from email import policy
from email.parser import BytesParser
import json
from pathlib import Path
import runpy
import unittest


COMPANION = Path(__file__).resolve().parents[1] / 'services' / 'cloudflare-admin'


class MetricsDeployment(unittest.TestCase):
    def test_upload_includes_both_modules_and_existing_bindings(self):
        deploy = runpy.run_path(str(COMPANION / 'deploy.py'))
        body, content_type = deploy['upload_body']('test-db')
        message = BytesParser(policy=policy.default).parsebytes(
            f'Content-Type: {content_type}\r\nMIME-Version: 1.0\r\n\r\n'.encode() + body)
        self.assertEqual(len(list(message.iter_parts())), 3)
        parts = {part.get_param('name', header='content-disposition'): part for part in message.iter_parts()}
        metadata = json.loads(parts['metadata'].get_payload(decode=True))
        self.assertEqual(metadata['main_module'], 'entry.mjs')
        self.assertEqual(metadata['bindings'], [
            {'name': 'ANALYTICS_SQL', 'type': 'analytics'},
            {'name': 'COLLECTOR', 'type': 'service', 'service': 'coolcode-visitor-api'},
            {'name': 'REPORTS_DATABASE_ID', 'type': 'plain_text', 'text': 'test-db'},
        ])
        for filename in ('entry.mjs', 'worker.mjs'):
            self.assertEqual(parts[filename].get_content_type(), 'application/javascript+module')
            self.assertEqual(parts[filename].get_payload(decode=True), (COMPANION / filename).read_bytes())
