"""Generate cross-tool guides and their incoming links from one definition."""
from html import escape as e
from hashlib import sha256
import json
import re
import shutil
from urllib.parse import quote, urlsplit
import tool_paths

ORIGIN = 'https://coolcode.ca'
BASE = '/connections/'
TITLE = 'Explore Canadian public data across tools'
INTRO = ('Send a colour from a photo to a painting search, hear a bird from a checklist, '
         'or compare an MP’s speeches with their votes. Each example shows what the two tools share.')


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


def comparisons(root):
    """Include comparisons published in the participating projects, at their canonical URLs."""
    path = root / 'connections/projects.json'
    projects = json.loads(path.read_text()) if path.exists() else []
    seen = set()
    for item in projects:
        href = item['href']
        if (href in seen or 'slug' in item or not all(isinstance(item.get(k), str) and item[k].strip()
                for k in ('type', 'question', 'description', 'link'))):
            raise ValueError(f'Invalid or duplicate project comparison {href}')
        seen.add(href)
        if (not re.fullmatch(r'/[a-z0-9-]+/(?:[a-z0-9-]+/)+', href)
                or not any(href.startswith(url) for _, url in item['tools'])):
            raise ValueError(f'Invalid project comparison path {href}')
    return projects + guides(root)


def handoffs(root, tools):
    """Reviewed example links only. Runtime selections belong to the sending project."""
    path = root / 'connections/handoffs.json'
    if not path.is_file():
        return []
    from measurement import unlisted_tools, with_sections
    merged = [t for t in unlisted_tools(root, tools) if t.get('parent')]
    browser = {t['url']: t for t in with_sections(tools) if t['access'] == 'browser'}
    seen, rows = set(), []
    for entry in json.loads(path.read_text()):
        key = entry['id']
        if key in seen or not re.fullmatch('[a-z][a-z0-9-]*', key):
            raise ValueError('Invalid handoff ID')
        seen.add(key)
        data = dict(entry)
        for side in ('from', 'to'):
            url = entry[side]
            # No off-site target, path traversal, encoded paths or runtime redirects.
            route = urlsplit(url).path
            if (not re.fullmatch(r'/(?:[a-z0-9-]+/)+', route)
                    or not url.startswith(route) or not url.isprintable() or chr(92) in url):
                raise ValueError('Invalid handoff URL')
            tool = browser.get('/' + route.split('/')[1] + '/')
            if not tool:
                raise ValueError('Review handoff catalogue paths')
            feature = next((t for t in merged if route.startswith('/'+t['parent']+'/'+t['id']+'/')), None)
            data[side + '_id'] = tool['id']
            if feature:
                data[side + '_feature'] = feature['id']
            data[side + '_title'] = feature['title'].split(' · ')[0] if feature else tool['title']
        if (data['from_id'] == data['to_id'] and data.get('from_feature') == data.get('to_feature')) or not all(
                entry[field].strip() for field in ('label', 'question', 'action', 'example')):
            raise ValueError('Invalid handoff example')
        rows.append(data)
    return rows


def guide_pair(row):
    """Use the same reviewed examples as /connections/ in a topic's static HTML."""
    return ('<aside class="guide-pair" aria-label="Use two tools together">'
            f'<strong>{e(row["question"])}</strong>'
            f'<a href="{e(row["from"])}">Start in {e(row["from_title"])}</a>'
            f'<a href="{e(row["to"])}">{e(row["example"])} in {e(row["to_title"])}</a>'
            '</aside>')


def handoff_section(rows):
    if not rows:
        return ''
    examples = []
    for row in rows:
        topics = e(row.get('topics', ''))
        examples.append(
            f'<article id="pass-{row["id"]}" data-from="{row["from_id"]}" data-to="{row["to_id"]}" data-topics="{topics}"><p class="kind">{e(row["label"])}</p>'
            f'<h3>{e(row["question"])}</h3><p>{e(row["action"])}</p>'
            f'<div><a href="{e(row["from"])}">Start in {e(row["from_title"])}</a>'
            f'<a href="{e(row["to"])}">{e(row["example"])} in {e(row["to_title"])} →</a></div></article>')
    return ('<section id="together" class="handoffs"><h2>Take a result to another tool</h2>'
            '<p>Start with your own selection or jump straight to a worked example.</p>'
            '<div id="connection-filter" role="search" aria-label="Tool connections" hidden>'
            '<label for="connection-query">Find a tool or topic</label>'
            '<input type="search" id="connection-query" placeholder="Try groceries, transit or music" autocomplete="off">'
            '<button type="button" id="connection-clear" hidden>Clear</button>'
            '<span role="status" id="connection-count"></span></div>'
            '<div class="guide-list">' + ''.join(examples) + '</div></section>')


def related(root):
    links = {}
    for item in comparisons(root):
        for _, path in item['tools']:
            links.setdefault(urlsplit(path).path.split('/')[1], []).append(dict(label=item['question'], href=item['href']))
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
<a href="/topics/">All topics</a><a href="/#directory">All tools</a></nav></div></header>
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
    valid.update(t['url'] + c['path'] for t in tools for c in t.get('use_cases', []))
    items = comparisons(root)
    if not items:
        return
    folder = stage / 'connections'
    folder.mkdir()
    cards = []
    for item in items:
        pairs = item['tools']
        paths = {urlsplit(path).path for _, path in pairs if path.startswith('/') and not path.startswith('//')}
        if len(paths) != len(pairs) or len(paths) < 2 or not paths <= valid:
            raise ValueError(f'Check catalogue paths for {item["href"]}: {paths - valid}')
        names = ' + '.join(e(name) for name, _ in pairs)
        kind = f'<p class="kind">{e(item["type"])}</p>'
        question = e(item['question'])
        cards.append(f'<article>{kind}<h2><a href="{item["href"]}">{question}</a></h2>'
                     f'<p>{e(item["description"])}</p><small>{names}</small></article>')
        if 'slug' not in item:
            continue  # The project owns its page, data, refresh and sitemap.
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
        explorer = '<noscript>Enable JavaScript for the interactive comparison, or open the linked tools above.</noscript>'
        if (source / 'explorer.html').is_file():
            explorer = (source / 'explorer.html').read_text(encoding='utf-8')
            samples = json.loads((source / 'samples.json').read_text(encoding='utf-8'))
            payload = json.dumps(samples, separators=(',', ':')).replace('<', r'\u003c')
            explorer += f'<script type="application/json" id="connection-samples">{payload}</script>'
            css_version = sha256((source / 'style.css').read_bytes()).hexdigest()[:12]
            script += f'<link rel="stylesheet" href="style.css?v={css_version}">'
        links = ' · '.join(f'<a href="{e(path)}">{e(name)}</a>' for name, path in pairs)
        body = f'''{kind}<h1>{question}</h1><p class="lead">{e(item["intro"])}</p>
<nav class="sources" aria-label="Participating tools">{links}</nav>
<div id="comparison-answer" role="status" aria-atomic="true" hidden></div>
<div id="explorer">{explorer}</div>
<aside class="method"><h2>{e(item.get('method_heading', 'How to read the records'))}</h2><p>{e(item["method"])}</p></aside>'''
        example = source / 'example.html'
        if example.is_file():
            body += example.read_text(encoding='utf-8')
        if item.get('contract_examples'):
            body += '<section><h2>Three Adobe disclosures under reseller names</h2><p>These fixed examples come from the December 2026 review. They stay here when you change the website search. Older records can move outside the rolling Contract Patterns window.</p>'
            for label, note, department, reference in item['contract_examples']:
                url = 'https://search.open.canada.ca/contracts/record/' + quote(department + ',' + reference, safe='')
                body += f'<h3>{e(label)}</h3><p>{e(note)} <a href="{url}">Federal disclosure {e(reference)}</a></p>'
            body += '</section>'
        (target / 'index.html').write_text(page(item['title'], item['description'], item['href'],
                                                body, listing(pairs), script))
    examples = handoff_section(handoffs(root, tools))
    body = ('<p class="kind">Public data connections</p><h1>Where can you take a result?</h1>'
            f'<p class="lead">{INTRO}</p><p><a href="#together">Try two tools together ↓</a> · <a href="#comparisons">Browse comparisons ↓</a></p>'
            f'{tool_paths.directory(root, tools)}{examples}<h2 id="comparisons">Compare public records</h2><div class="guide-list">' + ''.join(cards) + '</div>')
    (folder / 'index.html').write_text(page(TITLE, INTRO, BASE, body,
                                            listing((i['question'], i['href']) for i in items),
                                            '<script defer src="/assets/connection-filter.js"></script><script defer src="/assets/tool-paths.js"></script>'))
