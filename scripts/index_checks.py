"""Verify small companion indexes without downloading all of their data files hourly."""
from datetime import date
from hashlib import sha256
import json
import re
from urllib.parse import urlsplit

from import_checks import count, digest, unique, REGIONS
from data_integrity import SPECTRUM_KINDS, source_totals
from community_imports import COMPANIONS as COMMUNITY
from linked_imports import COMPANIONS as LINKED
from extension_imports import COMPANIONS as EXTENSION
from snapshot_imports import COMPANIONS as SNAPSHOT
from paired_imports import COMPANIONS as PAIRED
from reference_imports import COMPANIONS as REFERENCE
from regional_imports import COMPANIONS as REGIONAL
from resource_imports import COMPANIONS as RESOURCE
from series_imports import COMPANIONS as SERIES
from edition_imports import COMPANIONS as EDITIONS
from popular_imports import COMPANIONS as POPULAR
from network_imports import HISTORY_COMPANIONS
from expansion_imports import COMPANIONS as EXPANSIONS
from verification_imports import COMPANIONS as VERIFICATION


def annual(rows, start):
    if not isinstance(rows, dict) or not rows:
        raise ValueError('Missing annual counts')
    for year, total in rows.items():
        if not re.fullmatch(r'[0-9]{4}', year) or int(year) < start or not count(total):
            raise ValueError('Invalid annual coverage')
    return sum(rows.values())


def licences(status, index):
    # A source ID is an array position on every licence row. The feeds
    # overlap, and changing their order silently attributes older records
    # to the wrong city edition.
    feeds = ['business-licences', 'business-licences-2013-to-2024', 'business-licences-1997-to-2012']
    if [u.split('?')[0] for u in index['urls']] != [
        'https://opendata.vancouver.ca/api/explore/v2.1/catalog/datasets/'+f+'/exports/csv' for f in feeds
    ]:
        raise ValueError('City sources changed')
    names = unique(s for s, _, _ in index['streets'])
    total = 0
    for name, key, n in index['streets']:
        if not name.strip() or key != sha256(name.encode()).hexdigest()[:2] or not count(n):
            raise ValueError('Wrong street file')
        total += n
    years = index['totals']
    if (len(names) != count(status['streets']) or
            annual(years, 1997) != total or total != count(status['records'])):
        raise ValueError('Street or year totals disagree')
    return sorted(years)


# Canadian and FAO crop identifiers can coincide. They are unique only within a source.
CROPS = {'ca': 'https://www150.statcan.gc.ca/n1/tbl/csv/32100359-eng.zip',
         'fao': 'https://bulks-faostat.fao.org/production/Production_Crops_Livestock_E_All_Data_(Normalized).zip'}


def harvest(status, index):
    if index.keys() != CROPS.keys():
        raise ValueError('Crop sources changed')
    total, keys = 0, []
    for kind, group in index.items():
        crops, places = group['crops'], group['places']
        if (not isinstance(places, dict) or not places or not unique(c['id'] for c in crops)
                or group['url'] != CROPS[kind] or not digest(group['sha256'])):
            raise ValueError('Missing crop source or invalid archive identity')
        for name, aggregate in places.values():
            if not name.strip() or type(aggregate) is not bool:
                raise ValueError('Unknown place or grouping')
        edition = date.fromisoformat(group['edition'])
        subtotal = 0
        for crop in crops:
            first, last, n = count(crop['first']), count(crop['last']), count(crop['count'])
            if (not re.fullmatch(r'[0-9]+',crop['id']) or not crop['name'].strip()
                    or not 0 < first <= last <= edition.year or not 0 < n <= len(places)*(last-first+1)):
                raise ValueError('Check crop file and reporting years')
            subtotal += n
            keys.append(kind+'-'+crop['id'])
        if (count(group['first']) != min(c['first'] for c in crops)
                or count(group['last']) != max(c['last'] for c in crops)
                or subtotal != count(group['records'])):
            raise ValueError('Crop coverage differs from source summary')
        total += subtotal
    if total != count(status['records']):
        raise ValueError('Crop rows differ from total')
    return sorted(keys)


PACKAGES = {'travel':'009f9a49-c2d9-4d29-a6d4-1a228da335ce','hospitality':'b9f51ef4-4605-4ef2-8231-62a2edda1b54'}


def expenses(status, index):
    if index['sources'].keys() != PACKAGES.keys() or not index['orgs']:
        raise ValueError('Missing expense source')
    total, keys = 0, []
    for kind, package in PACKAGES.items():
        source = index['sources'][kind]
        path = urlsplit(source['csv'])
        if (source['url'] != 'https://open.canada.ca/data/en/dataset/'+package
                or path.scheme != 'https' or path.netloc != 'open.canada.ca'
                or not re.fullmatch('/data/dataset/'+package+'/resource/[a-f0-9-]{36}/download/'+kind+r'q\.csv',path.path)):
            raise ValueError('Wrong federal disclosure file')
        # Only accepted rows are represented in the year files. Older records
        # and identified padded duplicates are accounted for separately.
        count(source['omitted_before_start'])
        count(source['consolidated_padded_refs'])
        total += annual(source['years'], count(index['first_year']))
        keys.extend(kind+'-'+year for year in source['years'])
    if total != count(status['count']):
        raise ValueError('Expense years do not sum to the retained disclosures')
    return sorted(keys)


def authorizations(status, doc):
    edges = doc['edges']
    if (len(edges) != count(status['count']) or not edges
            or set(doc['sources']) != SPECTRUM_KINDS - {'terrestrial'}):
        return False
    last = 0
    for low, high in edges:
        if low != last or not low < high:
            return False
        last = high
    for kind, source in doc['sources'].items():
        info = source['report']
        source_totals(info)
        if set(info['regions']) != REGIONS or len(source['bands']) != len(edges):
            return False
        totals = dict.fromkeys(REGIONS, 0)
        for band in source['bands']:
            for province, (rows, sites) in band.items():
                if not 0 < count(sites) <= count(rows):
                    return False
                totals[province] += rows
        if (sum(totals.values()) != info['withTx']
                or any(n > info['regions'][p] for p, n in totals.items())):
            return False
        # Catch the original coverage gap even when nationwide totals balance.
        if kind == 'broadcast':
            for frequency in (600, 100000):  # kHz
                if not any(band for (low, high), band in zip(edges, source['bands'])
                           if low <= frequency < high):
                    return False
    return True


def breach_records(status, index):
    # Check the same file visitors search, including equal-count substitutions.
    # Never store names or summaries in the hourly monitor.
    rows = index['records']
    if not rows or len(unique(r['id'] for r in rows)) != count(status['count']):
        return False
    unknown = 0
    for r in rows:
        if (r['url'] != 'https://cybersecuritynews.ca/breaches/' + r['id']
                or date.fromisoformat(r['disclosed']) > date.fromisoformat(r['record_updated'])):
            return False
        if r['users_affected'] is None:
            unknown += 1
        else:
            count(r['users_affected'])
    raw = json.dumps(rows, sort_keys=True, ensure_ascii=False, separators=(',', ':')).encode()
    return (sha256(raw).hexdigest() == status['recordsSha256'] == index['recordsSha256']
            and len(rows) == count(index['count'])
            and unknown == count(status['unknownCount']) == count(index['unknownCount'])
            and min(r['disclosed'] for r in rows) == status['firstDisclosure']
            and max(r['disclosed'] for r in rows) == status['lastDisclosure']
            and max(r['record_updated'] for r in rows) == status['sourceDate'])


CHECKS = {
    'licencestreets': ('licence source order, street file IDs, annual counts and total rows', licences),
    'harvestcompare': ('source-specific crop IDs, reporting years, place limits and record totals', harvest),
    'expensereceipt': ('travel and hospitality files, publication years and disclosure totals', expenses),
}


# The read list comes exclusively from reviewed paths, never from remote documents.
PAIRS = {}
for group in (VERIFICATION, HISTORY_COMPANIONS, POPULAR, EXPANSIONS, EDITIONS, COMMUNITY, PAIRED, REFERENCE, REGIONAL, RESOURCE, SERIES, LINKED, EXTENSION, SNAPSHOT):
    for path, (related, label, check) in group.items():
        if path in PAIRS or path == related:
            raise ValueError('Duplicate file rule: ' + path)
        if (not related.startswith(path.split('/')[0]+'/')
                or not re.fullmatch(r'[a-z0-9-]+/(?:[\w-]+/)*[\w.-]+\.json', related)):
            raise ValueError('Unexpected companion file path: ' + related)
        PAIRS[path] = ('https://coolcode.ca/'+related, label, check)


def rule(slug, url):
    prefix = 'https://coolcode.ca/'
    if not url.startswith(prefix+slug+'/'):
        return None
    if url == prefix + 'breachledger/data/status.json':
        return (prefix + 'breachledger/data/latest.json',
                'published breach IDs, missing counts and record fingerprint', breach_records)
    if slug == 'spectrum-explorer' and url == prefix + slug + '/data/status.json':
        return (prefix + slug + '/data/authorizations.json',
                'ISED transmitter counts by band, including AM and FM coverage', authorizations)
    if slug in CHECKS and url == prefix+slug+'/data/status.json':
        return (prefix+slug+'/data/index.json', *CHECKS[slug])
    return PAIRS.get(url[len(prefix):])


def history(slug, result, doc):
    # Restrict persistent comparisons to series expected to grow. Dynamic
    # directories, latest-only reports and rolling windows can lose rows.
    if slug in CHECKS:
        return result
    if slug == 'langleychanges':
        # Current permits can disappear. Previously recorded transitions are
        # append-only. Save fingerprints rather than permit numbers and values.
        return sorted(sha256(json.dumps([key, event], separators=(',', ':')).encode()).hexdigest()[:24]
                      for key, events in doc['history'].items() for event in events)
    if slug == 'drawledger':
        return sorted(row['number'] for row in doc)
    if slug == 'collisionledger':
        return sorted(str(row['year']) for row in doc)
    if slug == 'crtcfile':
        return [sha256(json.dumps(ed, sort_keys=True, separators=(',', ':')).encode()).hexdigest()[:24]
                for ed in doc]
    return []
