"""Generate the Worker allowlists and pure classifiers without external imports.

Run python3 services/cloudflare-edge/generate_inventory.py after catalogue,
missing-page or visitor classifier updates. Pass --check to detect stale output.
Only reviewed names go below. Never train this list from incoming requests.
"""
import argparse
import json
import re
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]

# Stage 1 public downloads, at least 10,000,000 source bytes at review.
# Keep previous destinations after a migration so their history remains legible.
ORIGINAL = {
    'carecompass': ['data/latest.json'],
    'charityflows': ['index.json', 'nonprofits/history.json'],
    'cloud-ledger': ['data/contracts.json'],
    'contaminatedplaces': ['data/sites.json'],
    'contractpatterns': ['data/current.json'],
    'dockdiary': ['data/bixi-toronto.json', 'data/mobibikes.json'],
    'flightweather': ['data/ledger.json'],
    'fraudpulse': ['data/business.json', 'data/cafc.json'],
    'hiddenwater': ['data/water.json'],
    'importtrail': ['data/names-2023.json', 'data/names-2024.json'],
    'museumdrawer': ['data/bhl/titles.json.gz'],
    'plantatlas': ['data/plants.json'],
    'recallradar': ['notices.json', 'us/data/notices.json'],
    'researchgrants': ['data/group-53.json', 'data/group-59.json'],
    'researchledger': ['data/ledger.json'],
    'spectrumatlas': [
        'changes-on.json',
        'changes-qc.json',
        'landmobile-on.json',
        'terrestrial-ab.json',
        'terrestrial-bc.json',
        'terrestrial-on.json',
        'terrestrial-qc.json',
    ],
    'tradelicence': [
        'communities/qc/records.csv',
        'data/latest.json',
        'data/records.csv',
        'data/search.json',
    ],
    'transitreceipt': ['data/archive.json', 'data/index.json'],
    'weatherarchive': ['climate/stations.json'],
}

# Compressed equivalents and replacements. A star represents a variable
# build hash or a partition. The Worker only emits these fixed labels.
COMPANIONS = {
    'charityflows': ['index.json.gz', 'nonprofits/history-columns.json.gz', 'nonprofits/history.json.gz'],
    'cloud-ledger': ['data/edition.gz'],
    'contractpatterns': ['data/current.columns.json.gz', 'data/recipients.columns.json.gz', 'data/recipients.json'],
    'flightweather': ['data/stations/*.json', 'data/stations.zip'],
    'importtrail': ['data/names-2023.json.gz', 'data/names-2024.json.gz',
                    'data/names-2023.compact.gz', 'data/names-2024.compact.gz'],
    'museumdrawer': ['library/*/*.json', 'data/records.*.compact.gz'],
    'recallradar': ['notices.json.gz', 'us/data/notices.json.gz', 'current.json.gz', 'archived.json.gz'],
    'spectrumatlas': [p.removesuffix('.json') + '.columns.gz' for p in ORIGINAL['spectrumatlas']],
    'tradelicence': ['data/latest.json.gz', 'data/records.csv.gz', 'data/search-*.json'],
    'transitreceipt': ['data/index.json.gz', 'data/archive.json.gz', 'data/months/*.json.gz'],
}
for tool in ('carecompass', 'cloud-ledger', 'contaminatedplaces', 'dockdiary', 'fraudpulse',
             'hiddenwater', 'plantatlas', 'researchgrants', 'researchledger', 'weatherarchive'):
    COMPANIONS.setdefault(tool, []).extend(p.removesuffix('.json') + '.*.compact.gz' for p in ORIGINAL[tool])


def paths(mapping):
    return sorted('/' + tool + '/' + file for tool, files in mapping.items() for file in files)


def block(path, start, end=None):
    source = (ROOT / path).read_text(encoding='utf-8')
    first = source.index(start)
    return source[first:source.index(end, first) if end else None].strip()


def generate():
    tools = json.loads((ROOT / 'data/tools.json').read_text(encoding='utf-8'))
    ids = set()
    for item in tools:
        if item['access'] != 'browser':
            continue
        slug = item['id']
        if not re.fullmatch(r'[a-z0-9]+(?:-[a-z0-9]+)*', slug) or item['url'] != '/' + slug + '/':
            raise ValueError(f'Review route mapping for {slug}')
        ids.add(slug)
    # Only public modes moved under an existing browser tool keep a second
    # reviewed root. Never expose other unlisted projects to the archive.
    public_ids = ids.copy()
    nested = set()
    entries = json.loads((ROOT / "data/unlisted-tools.json").read_text(encoding="utf-8"))
    for entry in entries:
        if "parent" not in entry:
            continue
        parent, child = entry["parent"], entry["id"]
        if (not isinstance(parent, str) or (parent not in public_ids and (parent, child) != ('directory', 'doctorcompass'))
                or not isinstance(child, str) or child in ids or child == "site"
                or not re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", child)):
            raise ValueError("Review the parent and legacy ID of the merged tool")
        nested.add(f"/{parent}/{child}")
        ids.add(child)
    if not (ORIGINAL.keys() | COMPANIONS.keys()) <= ids:
        raise ValueError('Review watched downloads for a missing browser route')
    assets = ['/' + p.relative_to(ROOT).as_posix() for p in (ROOT / 'assets').iterdir()
              if p.is_file() and re.fullmatch(r'[a-zA-Z0-9_-]+\.(?:css|js|mjs|svg|png|webp)', p.name)]
    assets += ['/robots.txt', '/sitemap.xml', '/favicon.ico', '/favicon.svg', '/index.html',
               '/metrics/bridge.mjs', '/contractpatterns/data/overview.json',
               '/charityflows/manifest.json', '/recallradar/us/data/recent.json']
    # Ship the same logic as the existing counters without browser-side
    # effects, network calls or the visitor Worker's database bindings.
    missing = block('assets/missing-page.mjs', 'function parsePath(')
    families = block('services/cloudflare-visitor/worker.template.js',
                     'const crawlerFamilies=', 'const unnamedBot=')
    lines = ['// Generated by generate_inventory.py. Edit the sources, then regenerate.']
    for name, names in [('browserTools', ids), ('mergedRoots', nested),
                        ('originals', paths(ORIGINAL)),
                        ('companions', paths(COMPANIONS)), ('assets', assets)]:
        lines.append(f'export const {name}=new Set(' + json.dumps(sorted(names), indent=2) + ');')
    lines.extend([missing.replace('classify(', 'missingGroup('), families,
                  'export const agentFamilies=[...crawlerFamilies,...scriptFamilies];'])
    return '\n\n'.join(lines) + '\n'


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check', action='store_true')
    output = HERE / 'inventory.mjs'
    code = generate()
    if parser.parse_args().check:
        if not output.exists() or output.read_text(encoding='utf-8') != code:
            raise SystemExit('Regenerate inventory.mjs with generate_inventory.py')
    else:
        output.write_text(code, encoding='utf-8')
