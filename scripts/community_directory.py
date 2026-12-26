"""Build the editorial directory as a static page from its public resource listings."""
from html import escape
import json
import re
from string import Template
import subprocess
import sys
import unicodedata
from urllib.parse import unquote, urlsplit

SLUG = re.compile(r'[a-z0-9]+(?:-[a-z0-9]+)*\Z')


def entry_anchor(entry):
    if 'id' in entry:
        return entry['id']
    plain = unicodedata.normalize('NFKD', entry['name']).encode('ascii', 'ignore').decode()
    return re.sub(r'[^a-z0-9]+', '-', plain.lower()).strip('-')


def text(value):
    return isinstance(value, str) and bool(value.strip())


def related_links(record):
    anchors = []
    for link in record.get('related', []):
        url = link['url']
        if (not text(link['label']) or not url.startswith('/') or url.startswith('//')
                or '\\' in url or any(c.isspace() for c in url)):
            raise ValueError(f"Invalid related CoolCode link on {record['name']}")
        anchors.append(f'<a href="{escape(url)}">{escape(link["label"])}</a>')
    if not anchors:
        return ''
    return '<p class="related"><span>On CoolCode</span> ' + ' <span aria-hidden="true">·</span> '.join(anchors) + '</p>'


def check_tools(entry, tool_paths):
    """Every listing needs its own reviewed route, even with JavaScript off."""
    seen = set()
    for link in entry.get('related', []):
        url = link['url']
        path = unquote(urlsplit(url).path)
        if (not any(path == root or path.startswith(root.rstrip('/') + '/') for root in tool_paths)
                or '..' in path.split('/') or '\\' in path or url in seen):
            raise ValueError(f"Unknown or duplicate directory tool on {entry['name']}: {url}")
        seen.add(url)
    if not seen:
        raise ValueError(f"Choose a related CoolCode tool for {entry['name']}")


def render_entry(entry, anchor):
    name = escape(entry['name'])
    url = entry['url']
    address = urlsplit(url)
    if (address.scheme not in ('http', 'https') or not address.hostname or address.username is not None
            or address.password is not None or '\\' in url or any(c.isspace() for c in url)):
        raise ValueError(f'Invalid public URL on {name}')
    return f'''<li class="resource" id="{anchor}">
      <div class="resource-source"><span>{escape(address.hostname.removeprefix('www.'))}</span><a class="permalink" href="#{anchor}" aria-label="Directory link to {name}" title="Link to this listing">Permalink</a></div>
      <h3><a href="{escape(url)}">{name}</a></h3>
      <p>{escape(entry['description'])}</p>{related_links(entry)}
    </li>'''


def write_community_directory(stage, root):
    data = json.loads((root / 'data/community-directory.json').read_text(encoding='utf-8'))
    categories, entries = data['categories'], data['entries']
    tools = json.loads((root / 'data/tools.json').read_text(encoding='utf-8'))
    tool_paths = {urlsplit(t['url']).path for t in tools if t['url'].startswith('/')}
    guide = root / 'merged/doctorcompass'
    menu = ''
    if guide.is_dir():
        tool_paths.add('/directory/doctorcompass/')
        config = json.loads((guide / 'web/config.json').read_text())
        options = ''.join(f'<option value="{escape(r["code"])}">{escape(r["name"])}</option>'
                          for r in sorted(config['regions'], key=lambda r: r['name']))
        menu = f'''<aside id="primary-care" aria-label="Doctor Compass">
          <strong>Find primary care</strong>
          <p>Choose a province or territory for local services or the official physician register.</p>
          <select aria-label="Province or territory" hidden><option value="">Choose a region</option>{options}</select>
          <a data-goal="care" href="/directory/doctorcompass/#goal=care">Find care</a>
          <a data-goal="check" href="/directory/doctorcompass/#goal=check">Check a physician</a>
        </aside>'''

    sections = {category['id']: [] for category in categories}
    if not entries or not sections or len(sections) != len(categories):
        raise ValueError('The directory requires resources and distinct subjects')
    anchors = {'main', 'directory-search', 'directory-status', 'clear-search', 'directory-subjects', 'no-results'}
    for category in categories:
        key = category['id']
        if not SLUG.fullmatch(key) or not text(category['name']) or key in anchors:
            raise ValueError(f'Invalid directory subject {key!r}')
        anchors.add(key)
    resources = sorted(entries, key=lambda item: item['name'].casefold())
    urls = set()
    for entry in resources:
        anchor = entry_anchor(entry)
        if (not SLUG.fullmatch(anchor) or anchor in anchors or entry['category'] not in sections
                or not text(entry['name']) or not text(entry['description']) or entry['url'] in urls):
            raise ValueError(f"Invalid or duplicate directory resource: {entry['name']}")
        anchors.add(anchor)
        urls.add(entry['url'])
        check_tools(entry, tool_paths)
        sections[entry['category']].append(render_entry(entry, anchor))
    navigation, groups = [], []
    for category in categories:
        key, name = category['id'], escape(category['name'])
        resources = sections[key]
        if not resources:
            raise ValueError(f'Directory subject has no entries: {key}')
        count = len(resources)
        navigation.append(f'<li><a href="#{key}"><span>{name}</span><span class="subject-count">{count}</span></a></li>')
        intro = f'<p class="subject-intro">{escape(category["description"])}</p>' if category.get('description') else ''
        groups.append(f'''<section class="subject" id="{key}"><header class="subject-heading"><h2>{name}</h2></header>
          {intro}{related_links(category)}<ul class="resources">{''.join(resources)}</ul></section>''')
    template = Template((root / 'templates/community-directory.html').read_text(encoding='utf-8'))
    page = template.substitute(navigation='\n'.join(navigation), groups='\n'.join(groups),
                               count=len(entries), category_count=len(categories))
    page = page.replace('<!-- PRIMARY_CARE -->', menu)
    destination = stage / 'directory'
    destination.mkdir()
    if guide.is_dir():
        subprocess.run([sys.executable, str(guide / 'scripts/build.py'), str(destination / 'doctorcompass')],
                       check=True)
    (destination / 'index.html').write_text(page, encoding='utf-8')
