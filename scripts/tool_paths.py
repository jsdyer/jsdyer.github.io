"""Editorial paths are separate from examples that actually transfer a result."""
from collections import defaultdict
from measurement import with_sections
import json
import re
from urllib.parse import urlsplit


def paths(root, tools):
    src = root / 'connections/paths.json'
    if not src.exists():
        return {}
    ids = {t["id"] for t in with_sections(tools)}

    def distinct(pairs):
        if len(dict(pairs)) != len(pairs):
            raise ValueError('Duplicate path name')
        return dict(pairs)

    groups = json.loads(src.read_text(), object_pairs_hook=distinct)
    seen = set()
    for label, keys in groups.items():
        if (not label.strip() or not isinstance(keys, list) or len(keys) < 2 or
                any(not isinstance(k, str) or k not in ids for k in keys) or
                len(set(keys)) != len(keys) or frozenset(keys) in seen):
            raise ValueError('Review the tools in ' + label)
        seen.add(frozenset(keys))
    return groups


def links(root, tools, examples):
    # Prioritize actual transfers, in the direction in which they work.
    # Prefer a shared task over an incoming-only example.
    # Related tools open a fresh search and never receive a visitor's URL.
    edges = defaultdict(dict)

    def add(key, other, weight):
        if key != other:
            edges[key][other] = max(weight, edges[key].get(other, 0))

    for group in paths(root, tools).values():
        for key in group:
            for other in group:
                add(key, other, 2)
    for row in examples:
        add(row['from_id'], row['to_id'], 3)
        add(row['to_id'], row['from_id'], 1)
    return edges


def directory(root, tools):
    groups = paths(root, tools)
    if not groups:
        return ''
    # Include installations in this directory only. Their URLs are reviewed
    # catalogue entries. No typed input, URL or fragment becomes a link.
    records = {}
    for t in with_sections(tools):
        key = t['id']
        install = t['access'] == 'install'
        url = t['url']
        u = urlsplit(url)
        if not re.fullmatch(r'[a-z0-9-]+', key) or (
                (u.scheme != 'https' or u.netloc != 'github.com' or not u.path.startswith('/jsdyer/'))
                if install else url != '/' + key + '/'):
            raise ValueError('Unreviewed path destination ' + key)
        name = t.get('brand_name') or t['title']
        action = t.get('task_label')
        if not action or action.casefold() == name.casefold():
            action = t['description'].split('. ')[0]
        records[key] = [name, url, action.rstrip('.'), install]
    payload = json.dumps([records, groups], ensure_ascii=False, separators=(',', ':')).replace('<', r'\u003c')
    return f"""<section id="tool-paths" aria-labelledby="path-title" hidden>
<h2 id="path-title">Start with a tool</h2>
<p>Find a connection that carries a result, or explore related tools from scratch.</p>
<div class="path-search" role="search" aria-label="Related tools">
<label for="path-query">Tool or topic</label>
<input id="path-query" type="search" maxlength="100" placeholder="Try coffee, an MP or an airport" autocomplete="off" spellcheck="false">
<button type="button" id="path-clear" hidden>Clear</button>
</div>
<div id="path-choices"></div>
<div id="path-count" role="status"></div>
<div id="path-view"></div>
</section>
<script type="application/json" id="path-data">{payload}</script>"""
