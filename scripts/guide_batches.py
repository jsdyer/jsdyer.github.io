"""Collect public README and tool.json blobs in small read-only GitHub queries."""
import json
import re
import subprocess
import time

from build import manifest_slug
from refresh_dates import parse_metadata


def get_batch(names, manifests):
    # Only the two reviewed root filenames are requested, never a caller's path.
    fields = '... on Blob { byteSize isTruncated isBinary text }'
    parts = []
    for i, name in enumerate(names):
        if not re.fullmatch(r'[a-zA-Z0-9_.-]+', name) or name in ('.', '..'):
            raise ValueError('Invalid project name')
        blob = 'manifest:object(expression:"HEAD:tool.json") {' + fields + '}' if name in manifests else ''
        parts.append('r%d:repository(owner:"jsdyer",name:%s){nameWithOwner visibility '
                     'guide:object(expression:"HEAD:README.md"){%s} %s}' % (i, json.dumps(name), fields, blob))
    query = 'query {' + ' '.join(parts) + '}'
    reply = subprocess.run(['gh', 'api', '--hostname', 'github.com', 'graphql', '--input', '-'],
                           input=json.dumps({'query':query}).encode(), stdout=subprocess.PIPE,
                           stderr=subprocess.DEVNULL, timeout=35)
    # GraphQL can return successful repositories alongside per-field errors.
    if not reply.stdout or len(reply.stdout) > 32_000_000:
        raise ValueError('No usable GitHub response')
    envelope = json.loads(reply.stdout)
    if not isinstance(envelope, dict) or not isinstance(envelope.get('data'), dict):
        raise ValueError('No GitHub data')
    return envelope['data']


def text_blob(blob):
    if not isinstance(blob, dict) or blob.get('isBinary') is not False or blob.get('isTruncated') is not False:
        return None
    value = blob.get('text')
    size = blob.get('byteSize')
    if isinstance(value, str) and type(size) is int and 0 < size <= 1_000_000 and len(value.encode()) == size:
        return value
    return None


def prefetch(tools, with_manifests):
    names, requested = [], set()
    for tool in tools:
        match = re.fullmatch(r'https://github[.]com/jsdyer/([a-zA-Z0-9_.-]+)', tool['source'])
        if not match or match[1] in ('.', '..', 'jsdyer.github.io'):
            continue
        names.append(match[1])
        if with_manifests and tool.get('sync_manifest') is True:
            requested.add(manifest_slug(tool))
    names = list(dict.fromkeys(names))
    saved, blocked = {}, set()
    failures = 0
    for start in range(0, len(names), 20):
        group = names[start:start+20]
        try:
            records = get_batch(group, requested)
        except (ValueError, OSError, subprocess.TimeoutExpired):
            failures += 1
            if failures >= 3:
                break
            time.sleep(2)
            continue
        for i, name in enumerate(group):
            repo = records.get('r'+str(i))
            if not isinstance(repo, dict):
                continue
            source = 'https://github.com/jsdyer/' + name
            if (repo.get('visibility') != 'PUBLIC' or
                    str(repo.get('nameWithOwner')).casefold() != ('jsdyer/' + name).casefold()):
                blocked.add(source)
                continue
            for field in ('guide', 'manifest') if name in requested else ('guide',):
                value = text_blob(repo.get(field))
                if value is not None:
                    saved[source, field] = value
    print(f'GitHub API returned {len(saved)} of {len(names)+len(requested)} requested public files.', flush=True)

    def reader(field, fallback):
        def read(tool):
            if tool['source'] in blocked:
                raise ValueError('GitHub project identity or visibility changed')
            value = saved.get((tool['source'], field))
            if value is None:
                return fallback(tool)
            return parse_metadata(value) if field == 'manifest' else value
        return read
    return reader
