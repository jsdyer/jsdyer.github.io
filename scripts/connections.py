"""Generate cross-tool guides and their incoming links from one definition."""
from html import escape as e
from hashlib import sha256
import json
import re
import shutil
from urllib.parse import quote, urlsplit

ORIGIN = 'https://coolcode.ca'
BASE = '/connections/'
TITLE = 'Explore Canadian public data across tools'
INTRO = ('Follow a charity from its tax return to federal awards, compare bus timing with rain, '
         'or trace a Halifax street through maps and directories. Each guide explains which records line up.')


def guides(root):
    items = []
    for file in sorted((root / 'connections').glob('*/info.json')):
        slug = file.parent.name
        item = json.loads(file.read_text())
        if not re.fullmatch('[a-z0-9]+(-[a-z0-9]+)*', slug) or not all(
                isinstance(item.get(k), str) and item[k].strip()
                for k in ('title', 'description', 'intro', 'method', 'type', 'question', 'link')):
            raise ValueError(f'Invalid connection metadata in {file}')
        items.append(dict(item, slug=slug, href=BASE + slug + '/'))
    return items


def related(root):
    links = {}
    for item in guides(root):
        for _, path in item['tools']:
            links.setdefault(urlsplit(path).path.strip('/'), []).append(dict(label=item['question'], href=item['href']))
    return links


def page(title, description, path, content, entity, script=''):
    crumbs = [('CoolCode', '/'), ('Public data connections', BASE)]
    if path != BASE:
        crumbs.append((title, path))
    url = ORIGIN + path
    data = {'@context': 'https://schema.org', '@type': 'CollectionPage' if path == BASE else 'WebPage',
            'name': title, 'url': url, 'description': description, 'inLanguage': 'en-CA',
            'isPartOf': {'@id': ORIGIN + '/#website'}, 'mainEntity': entity,
            'breadcrumb': {'@type': 'BreadcrumbList', 'itemListElement': [
                {'@type': 'ListItem', 'position': n, 'name': label, 'item': ORIGIN + route}
                for n, (label, route) in enumerate(crumbs, 1)]}}
    structured = json.dumps(data, ensure_ascii=False).replace('<', r'\u003c')
    return f'''<!doctype html>
<html lang="en-CA"><head>
<meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{e(title)} · CoolCode</title>
<meta name="description" content="{e(description)}"><link rel="canonical" href="{url}">
<meta property="og:type" content="website"><meta property="og:site_name" content="CoolCode">
<meta property="og:title" content="{e(title)}"><meta property="og:description" content="{e(description)}">
<meta property="og:url" content="{url}"><meta property="og:image" content="{ORIGIN}/assets/coolcode-share.png">
<meta name="twitter:card" content="summary_large_image"><meta name="referrer" content="strict-origin-when-cross-origin">
<link rel="icon" href="/favicon.svg"><link rel="stylesheet" href="/assets/desk.css">
<link rel="stylesheet" href="/assets/connections.css">
<script type="application/ld+json">{structured}</script>{script}
</head><body><a class="skip" href="#main">Skip to content</a>
<header><div class="bar"><a class="brand" href="/">CoolCode.ca</a>
<nav aria-label="Site"><a href="/connections/">Public data connections</a><a href="/ask/">Ask the Record</a>
<a href="/#workbench">All tools</a></nav></div></header>
<main id="main">{content}
<footer><a href="/connections/">All connections</a><a href="/datasets/">Datasets</a>
<a href="/field-notes/">Field Notes</a><a href="/about/">By Jeffrey Dyer</a></footer>
</main></body></html>'''


def listing(pairs):
    return {'@type': 'ItemList', 'itemListElement': [
        {'@type': 'ListItem', 'position': n, 'name': name, 'url': ORIGIN + url}
        for n, (name, url) in enumerate(pairs, 1)]}


def write_connections(stage, root, tools):
    valid = {t['url'] for t in tools if t['access'] == 'browser'}
    items = guides(root)
    if not items:
        return
    folder = stage / 'connections'
    folder.mkdir()
    cards = []
    for item in items:
        pairs = item['tools']
        paths = {urlsplit(path).path for _, path in pairs if path.startswith('/') and not path.startswith('//')}
        if len(paths) != len(pairs) or len(paths) < 2 or not paths <= valid:
            raise ValueError(f'Check catalogue paths for {item["slug"]}: {paths - valid}')
        source = root / 'connections' / item['slug']
        target = folder / item['slug']
        target.mkdir()
        for asset in source.rglob('*'):
            if (not asset.is_file() or asset.name == 'info.json' or
                asset.suffix not in {'.js', '.css', '.json', '.csv', '.svg', '.webp', '.gz', '.mjs'}
                or 'tests' in asset.parts or '.test.' in asset.name):
                continue
            dest = target / asset.relative_to(source)
            dest.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(asset, dest)
        version = sha256((target / 'app.js').read_bytes()).hexdigest()[:12]
        script = f'<script defer src="/assets/connection-answer.js"></script><script defer src="app.js?v={version}"></script>'
        links = ' · '.join(f'<a href="{e(path)}">{e(name)}</a>' for name, path in pairs)
        names = ' + '.join(e(name) for name, _ in pairs)
        kind = f'<p class="kind">{e(item["type"])}</p>'
        question = e(item['question'])
        cards.append(f'<article>{kind}<h2><a href="{item["href"]}">{question}</a></h2>'
                     f'<p>{e(item["description"])}</p><small>{names}</small></article>')
        body = f'''{kind}<h1>{question}</h1><p class="lead">{e(item["intro"])}</p>
<nav class="sources" aria-label="Participating tools">{links}</nav>
<div id="comparison-answer" role="status" aria-atomic="true" hidden></div>
<div id="explorer"><noscript>Enable JavaScript for the interactive comparison, or open the linked tools above.</noscript></div>
<aside class="method"><h2>How to read the records</h2><p>{e(item["method"])}</p></aside>'''
        if item.get('contract_examples'):
            body += '<section><h2>Three Adobe disclosures under reseller names</h2><p>These fixed examples come from the December 2026 review. They stay here when you change the website search. Older records can move outside the rolling Contract Patterns window.</p>'
            for label, note, department, reference in item['contract_examples']:
                url = 'https://search.open.canada.ca/contracts/record/' + quote(department + ',' + reference, safe='')
                body += f'<h3>{e(label)}</h3><p>{e(note)} <a href="{url}">Federal disclosure {e(reference)}</a></p>'
            body += '</section>'
        (target / 'index.html').write_text(page(item['title'], item['description'], item['href'],
                                                body, listing(pairs), script))
    body = ('<p class="kind">Public data connections</p><h1>What can two records tell you?</h1>'
            f'<p class="lead">{INTRO}</p><div class="guide-list">' + ''.join(cards) + '</div>')
    (folder / 'index.html').write_text(page(TITLE, INTRO, BASE, body,
                                            listing((i['question'], i['href']) for i in items)))
