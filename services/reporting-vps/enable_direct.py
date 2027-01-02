#!/usr/bin/env python3
"""Prepare a site source change after checking public intake and fencing D1.

Dry run by default. --verified is the operator's confirmation that the HTTPS
receiver, retry handling and legacy traffic route have been tested. This edits
the source checkout only. Review, test, build and publish it as one release.
No network calls or credential files are used.
"""
import argparse
import os
from pathlib import Path
import tempfile

ROOT = Path(__file__).resolve().parents[2]
INTAKE = 'https://intake.coolcode.ca'
PREVIEW = 'https://coolcode-preview-counter.jeffdyer.workers.dev/total'
VISITOR = 'https://coolcode-visitor-api.jeffdyer.workers.dev/event'
TOTAL = (PREVIEW, INTAKE + '/total', 1)
VERSION = ('page-count.mjs?v=4', 'page-count.mjs?v=6', 1)
# The shared service module still serves reports, polls and Admin. Replace
# only the bridge's import and pin the bridge's outbound connections.
CHANGES = {
    'metrics/bridge.mjs': [
        ("import {SERVICE} from '../assets/service.mjs';", f"const SERVICE = '{INTAKE}';", 1),
    ],
    'metrics/bridge.html': [
        ('<title>CoolCode aggregate counter</title>',
         f'''<meta http-equiv="Content-Security-Policy" content="connect-src 'self' {INTAKE}/event https://api.coolcode.ca/event-backup https://api.coolcode.ca/share-office https://api.coolcode.ca/share-ai"><title>CoolCode aggregate counter</title>''', 1),
        ('bridge.mjs?v=20261230-tool-visits', 'bridge.mjs?v=direct-7', 1),
    ],
    'assets/page-count.mjs': [],
    'v2/assets/retro.js': [VERSION],
    'admin/count-check.mjs': [VERSION],
    'scripts/audit_pageviews.py': [(VISITOR, INTAKE + '/event', 1)],
    'tests/count-check.test.mjs': [TOTAL],
    'tests/report_browser.py': [TOTAL],
    'tests/retro_browser.py': [VERSION],
}


def prepare(root, verified=False):
    # Both files intentionally reference the old counter for outages. Do
    # not blindly replace it or attempt to rewrite a pre-failover reader.
    for filename in ('assets/page-count.mjs', 'tests/retro_browser.py'):
        source = (root / filename).read_text(encoding='utf-8')
        if PREVIEW not in source or INTAKE + '/total' not in source:
            raise ValueError('Use the current primary and backup counter release.')
    staged = {}
    for filename, edits in CHANGES.items():
        path = root / filename
        if path.is_symlink() or not path.is_file():
            raise ValueError(f'Missing regular site source file {filename}')
        original = path.read_text(encoding='utf-8')
        text = original
        for old, new, count in edits:
            if text.count(new) == count and text.replace(new, '').count(old) == 0:
                continue
            if text.count(old) != count or new in text:
                raise ValueError(f'Unexpected version of {filename}. Review before switching.')
            text = text.replace(old, new)
        if original != text:
            staged[path] = text
    if verified:
        for path, text in staged.items():
            with tempfile.NamedTemporaryFile(dir=path.parent, mode='w', encoding='utf-8', delete=False) as tmp:
                tmp.write(text)
            try:
                os.chmod(tmp.name, path.stat().st_mode & 0o777)
                os.replace(tmp.name, path)
            finally:
                Path(tmp.name).unlink(missing_ok=True)
    return len(staged)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--verified', action='store_true', help='Apply the verified direct route in this checkout.')
    args = parser.parse_args()
    try:
        changed = prepare(ROOT, args.verified)
    except (OSError, ValueError) as exc:
        parser.error(str(exc))
    if args.verified:
        print(f'Updated {changed} site files. Test and publish together. No production deployment performed.')
    else:
        print(f'Dry run. {changed} files would change. No files written.')
