"""Publish homepage sections at the site root while honouring earlier bookmarks."""
from html import escape
import json
from pathlib import Path
import re
import shutil
from urllib.parse import quote

ORIGIN = 'https://coolcode.ca'


def forward(page, destination, social=''):
    """GitHub Pages serves static files. Carry search and fragment in the browser."""
    if not destination.startswith('/') or destination.startswith('//'):
        raise ValueError('Expected an absolute local path')
    href = escape(destination, quote=True)
    page.parent.mkdir(parents=True, exist_ok=True)
    page.write_text(f"""<!doctype html>
<html lang="en-CA"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta name="robots" content="noindex,follow">
<title>Continue to CoolCode.ca</title>
<link rel="canonical" href="{ORIGIN}{href}">
{social}
<script>location.replace({json.dumps(destination)} + location.search + location.hash)</script>
<noscript><meta http-equiv="refresh" content="0;url={href}"></noscript>
</head><body data-no-coolcode-layout><a href="{href}">Continue to CoolCode.ca</a></body></html>
""", encoding='utf-8')


def keep_bookmark(old, current, stage):
    if current.name == 'index.html':
        relative = current.parent.relative_to(stage)
        destination = '/' if not relative.parts else '/' + quote(relative.as_posix()) + '/'
        # Old postcard links still get a preview when a reader shares one.
        social = '\n'.join(re.findall(r'<meta (?:property="og:|name="twitter:)[^>]*>',
                                      current.read_text(encoding='utf-8')))
        forward(old, destination, social)
    else:
        # Feed readers, embedded images and JSON clients need the actual bytes.
        old.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(current, old)


def publish_home(stage, tools):
    """The private staging folder scopes optional features and asset versioning."""
    source = stage / 'v2'
    taken = {row['url'].strip('/').split('/')[0] for row in tools if row['url'].startswith('/')}
    sections = {p.parent.name for p in source.glob('*/index.html')}
    for entry in source.iterdir():
        if entry.name in taken or (entry.name != 'assets' and (stage / entry.name).exists()):
            raise ValueError(f'Homepage route would replace an existing destination: {entry.name}')
    for old in list(source.rglob('*')):
        if not old.is_file():
            continue
        relative = old.relative_to(source)
        current = stage / relative
        if current.exists():
            raise ValueError(f'Duplicate homepage asset: {relative}')
        current.parent.mkdir(parents=True, exist_ok=True)
        old.rename(current)
        if relative == Path('assets/home-desk.css'):
            old = source / 'assets/desk.css'
        keep_bookmark(old, current, stage)
    return sections
