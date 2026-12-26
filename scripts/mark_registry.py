"""One registry for tab icons, directory entries and search destinations."""
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
GROUPS = ('install', 'field-note', 'topic', 'connection', 'fact', 'interactive', 'gallery', 'record', 'ask')
SECTIONS = {'field-notes':'field-note', 'topics':'topic', 'facts':'fact', 'connections':'connection',
            'places':'connection', 'sources':'record', 'datasets':'record', 'results':'ask', 'ask':'ask', 'directory':'topic'}

def group_icon(kind):
    return '/assets/result-icons/' + kind + '.svg' if kind in GROUPS else '/favicon.svg'

def sources(root=ROOT):
    paths = {}
    for folder in ('tool-marks', 'browser-icons'):
        for file in (root / 'assets' / folder).glob('*.svg'):
            paths[file.stem] = '/' + file.relative_to(root).as_posix()
    manifest = root / 'data/catalogue-marks.json'
    if manifest.exists():
        paths.update(json.loads(manifest.read_text()))
    retained = root / 'data/unlisted-tools.json'
    if retained.exists():
        for entry in json.loads(retained.read_text()):
            if entry.get('parent'):
                paths.pop(entry['id'], None)
    for key, path in paths.items():
        if not re.fullmatch(r'[a-z0-9-]+',key) or not re.fullmatch(r'/[a-zA-Z0-9_./-]+\.(svg|png|webp)(\?v=[\w-]+)?',path) or '..' in path:
            raise ValueError((key,path))
    return dict(sorted(paths.items()))

def section_kind(path):
    if path.startswith('facts/try/') or path.startswith('topics/interactive-canada/'):
        return 'interactive'
    return SECTIONS.get(path.split('/')[0])

ICON = re.compile(r"""<link\b(?=[^>]*\brel=["'](?:shortcut )?icon["'])[^>]*>""", re.I)
GENERIC = re.compile(r"""\bhref=["'](?:https://coolcode.ca)?(?:\.\.?/|/)*favicon\.(?:svg|ico)(?:\?[^"']*)?["']""", re.I)

def stamp_pages(stage, marks, local):
    # Preserve page-specific artwork chosen by the author.
    for section in set(SECTIONS) | set(local):
        for page in (stage / section).rglob('*.html'):
            route = page.relative_to(stage).as_posix()
            icon = marks.get(section) or group_icon(section_kind(route))
            html = page.read_text()
            tags = ICON.findall(html)
            if '</head>' not in html or any(not GENERIC.search(tag) for tag in tags):
                continue
            tag = '<link rel="icon" href="' + icon + '">'
            page.write_text(ICON.sub('',html).replace('</head>',tag+'\n</head>',1))
