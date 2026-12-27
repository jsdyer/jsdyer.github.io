"""Register measured, unlisted tools independently of public discovery."""
import json
import re


# The Community Directory is a site section. Its tools keep their own IDs.
DIRECTORY = dict(id='directory', title='Community Directory', url='/directory/',
                 source='https://github.com/jsdyer/jsdyer.github.io',
                 category='places', access='browser',
                 data_info=dict(detail='Doctor Compass lists official services and physician registers for all 13 jurisdictions.'),
                 description='Find primary care and look up a physician in the provincial or territorial register.',
                 tags=['Doctor Compass', 'family doctor', 'physician', 'primary care', 'registration'],
                 use_cases=[dict(title='Find primary care or verify a physician', path='doctorcompass/')])


def with_sections(tools):
    """Include editorial destinations for cross-links, without creating extra listings."""
    return tools if any(t['id'] == 'directory' for t in tools) else [*tools, DIRECTORY]


def unlisted_tools(root, tools):
    path = root / 'data/unlisted-tools.json'
    entries = json.loads(path.read_text()) if path.exists() else []
    if not isinstance(entries, list):
        raise ValueError('Unlisted tools must be an array')
    known = {t['id'] for t in tools}
    for entry in entries:
        if (not isinstance(entry, dict) or set(entry) not in ({'id', 'title', 'source'}, {'id', 'title', 'source', 'parent'})
                or ('parent' in entry and entry['parent'] not in {t['id'] for t in tools if t.get('access')=='browser'}
                    and (entry['parent'], entry.get('id')) != ('directory', 'doctorcompass'))
                or not isinstance(entry['id'], str)
                or not re.fullmatch(r'[a-z0-9]+(?:-[a-z0-9]+)*', entry['id'])
                or entry['id'] in known or entry['id'] == 'site'
                or not isinstance(entry['title'], str) or not entry['title'].strip()
                or entry['source'] != 'https://github.com/jsdyer/' + entry['id']):
            raise ValueError('Invalid, duplicate or publicly listed unlisted tool')
        known.add(entry['id'])
    return entries


# Keep additional routes separate from source repositories, public tool IDs
# and redirects. The parent ID is always the fallback for unassigned pages.
def traffic_sections(root, tools):
    path = root / 'data/traffic-sections.json'
    entries = json.loads(path.read_text()) if path.exists() else []
    if not isinstance(entries, list):
        raise ValueError('Traffic sections must be an array')
    if not entries:
        return []
    merged = unlisted_tools(root, tools)
    reserved = {'site', 'directory', 'about', 'topics', 'places', 'sources', 'results',
                'datasets', 'facts', 'ask', 'field-notes', 'pwncheck-kanon', 'noticeguide'}
    ids = reserved | {t['id'] for t in [*tools, *merged]}
    parents = {t['id'] for t in tools if t.get('access') == 'browser'} - reserved
    prefixes = list(feature_routes(root, tools).values())
    for row in entries:
        if (not isinstance(row, dict) or set(row) != {'parent', 'id', 'title', 'path'}
                or not all(isinstance(s, str) and s.strip() == s and s for s in row.values())
                or row['parent'] not in parents or row['id'] in ids
                or len(row['id']) > 48 or not re.fullmatch(r'[a-z0-9]+(?:-[a-z0-9]+)*', row['id'])
                or not re.fullmatch(r'(?:[a-z0-9]+(?:-[a-z0-9]+)*/)+', row['path'])):
            raise ValueError('Invalid traffic section or reused ID')
        prefix = '/' + row['parent'] + '/' + row['path']
        if any(p.startswith(prefix) or prefix.startswith(p) for p in prefixes):
            raise ValueError('Overlapping traffic sections at ' + prefix)
        ids.add(row['id'])
        prefixes.append(prefix)
    return entries


def measurement_ids(root, tools):
    return sorted(t['id'] for t in [*tools, *unlisted_tools(root, tools), *traffic_sections(root, tools)])


def feature_routes(root, tools):
    """Map historical public IDs to their registered nested paths, excluding prototypes."""
    return {entry['id']: '/' + entry['parent'] + '/' + entry['id'] + '/'
            for entry in unlisted_tools(root, tools) if entry.get('parent')}


def record_owner(root, tools, url):
    """A moved record retains its original source and measurement identity."""
    from urllib.parse import urlsplit
    path = urlsplit(url).path
    for key, route in feature_routes(root, tools).items():
        if path.startswith(route):
            return key
    return path.split('/')[1]
