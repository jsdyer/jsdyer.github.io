"""Present recorded tool changes separately from dated source checks."""
import json
import re
from datetime import date
from html import escape
from measurement import DIRECTORY, unlisted_tools


def load_changes(root):
    path = root / 'data/tool-changes.json'
    return json.loads(path.read_text()) if path.exists() else {}


def pretty(value):
    d = date.fromisoformat(value)
    return f'{d.day} {d:%b %Y}'


def home_stamp(changes, tools):
    latest = max((changes[t['id']]['date'] for t in tools if t['id'] in changes), default=None)
    label = f'Tool updates · <time datetime="{latest}">{pretty(latest)}</time>' if latest else 'Tool and data dates'
    return f'<a class="last-update" href="/updates/">{label}</a>'


def evidence(p):
    value = p.get('value')
    if not value:
        return 'Check unavailable' if p.get('unavailable') else ''
    match = re.fullmatch(r'(\d{4}-\d\d-\d\d)( \d\d:\d\d UTC)?', value)
    if match:
        value = pretty(match[1]) + (match[2] or '')
    return p['label'] + ' ' + value + (' (last known)' if p.get('unavailable') else '')


def stamps(tool, changes):
    change = changes.get(tool['id'])
    code = 'Tool last updated ' + pretty(change['date']) if change else ''
    probes = tool.get('data_info', {}).get('probes', [])
    data = next((evidence(p) for p in probes if evidence(p)), '')
    if any(p.get('notice') or p.get('unavailable') for p in probes):
        data += ' · See source notes'
    elif data and len(probes) > 1:
        data += ' · More dates'
    return code, data


def stamp_link(tid, labels):
    text = ' · '.join(filter(None, labels))
    return f'<small class="update-line"><a href="/updates/#{escape(tid)}">{escape(text)}</a></small>' if text else ''


def entry(tool, change, features=()):
    lines = []
    if change:
        url = change['url']
        if not re.fullmatch(r'https://github\.com/[\w.-]+/[\w.-]+/commit/[a-f0-9]{40}', url):
            raise ValueError('Invalid tool change link')
        day = change['date']
        lines.append(f'<a href="{url}">Tool last updated <time datetime="{day}">{pretty(day)}</time></a>')
    for feature in features:
        key = escape(feature["id"])
        href = escape(tool["url"]) + key + "/"
        lines.append(f'<span id="{key}"><a href="{href}">{escape(feature["title"])}</a></span>')
    info = tool['data_info']
    if info.get('cadence'):
        lines.append('Schedule · ' + escape(info['cadence']))
    for probe in info.get('probes', []):
        if evidence(probe):
            lines.append(escape(evidence(probe)))
        if probe.get('notice'):
            lines.append('<strong>' + escape(probe['notice']) + '</strong>')
    if not lines:
        lines.append('No dated change or check recorded yet.')
    body = ''.join('<li>' + line + '</li>' for line in dict.fromkeys(lines))
    return (f'<section id="{escape(tool["id"])}"><h2><a href="{escape(tool["url"])}">{escape(tool["title"])}</a></h2>'
            f'<ul>{body}</ul><p>{escape(info["detail"])}</p>'
            '<a class="back" href="#top">Find another tool ↑</a></section>')


def write_updates(stage, root, tools):
    changes = load_changes(root)
    ordered = sorted(tools, key=lambda t: t['title'].casefold())
    ordered.sort(key=lambda t: changes.get(t['id'], {}).get('date', ''), reverse=True)
    features = {}
    for feature in unlisted_tools(root, tools):
        if feature.get('parent'):
            features.setdefault(feature['parent'], []).append(feature)
    if 'directory' in features:
        ordered.append(DIRECTORY)
    rows = '\n'.join(entry(t, changes.get(t['id']), features.get(t['id'], ())) for t in ordered)
    target = stage / 'updates'
    target.mkdir(exist_ok=True)
    page = (root / 'templates/updates.html').read_text()
    (target / 'index.html').write_text(page.replace('{{ENTRIES}}', rows))
