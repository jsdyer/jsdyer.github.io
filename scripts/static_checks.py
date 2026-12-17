"""Check undated reference files against the reviewed editions, without inventing freshness."""
from http.client import HTTPException
import math
import re


SUPPORTED = {'radonregions', 'watershedjourney'}
REGIONS = dict(zip('10 11 12 13 24 35 46 47 48 59 60 61 62'.split(),
                   'NL PE NS NB QC ON MB SK AB BC YT NT NU'.split()))
# The 2012 Table 5 and measurement download have different denominators.
# Reviewed totals are documented in radonregions/README.md.
RADON = (121, 13807, 13814, 2585, 28)  # regions, tested, CSV, censored, differing regions
# Current fixed network files. Review the inventories with any replacement edition.
NETWORKS = {'bc': ('FWA', 3984, 8022), 'nb': ('CHN', 438, 1173), 'ns': ('CHN', 607, 1512)}


def percentage(value):
    return type(value) in (float, int) and 0 <= value <= 100


def radon(doc):
    rows = doc['records']
    ids = set()
    tested = csv_rows = censored = differing = 0
    for row in rows:
        code = row['code']
        if (not re.fullmatch('[0-9]{4}', code) or code in ids
                or code[:2] not in REGIONS or REGIONS[code[:2]] != row['province']):
            return 'Missing, duplicate or mismatched region code'
        ids.add(code)
        n, m, c = row['tested'], row['csv_n'], row['censored']
        if any(type(v) is not int for v in (n, m, c)) or min(n, m) < 1 or not 0 <= c <= m:
            return 'Invalid sample or censored count'
        tested += n
        csv_rows += m
        censored += c
        differing += n != m
        low, mid, high, above = (row[k] for k in ('below', 'mid', 'high', 'above'))
        # Bands are published to one decimal place, so their sum can differ by 0.1.
        if (not all(map(percentage, (low, mid, high, above)))
                or abs(low + above - 100) > 0.100001 or abs(mid + high - above) > 0.100001):
            return 'Survey percentage bands disagree'
    if (len(ids), tested, csv_rows, censored, differing) != RADON:
        return 'Survey or measurement totals differ from the reviewed edition'
    weighted = doc['people_above_200_pct']
    if set(weighted) != set(REGIONS.values()) | {'Canada'} or not all(map(percentage, weighted.values())):
        return 'Incomplete population estimates'


def network(doc, region):
    source, expected_starts, expected_legs = NETWORKS[region]
    starts, legs = doc['starts'], doc['legs']
    if not isinstance(legs, dict) or doc['source'] != source or len(starts) != len(set(starts)):
        return 'Wrong source, invalid network or duplicate starting point'
    endings = {'end', 'fork'} if source == 'FWA' else {'end', 'outlet'}
    if endings.intersection(legs):
        return 'A reach ID collides with a route ending'
    # Each reach has just one downstream link. Stop at a completed path so
    # shared portions of long rivers are checked once, without recursion.
    done = set()
    for start in starts:
        if start not in legs or not legs[start][0]:
            return 'Missing or unnamed starting reach'
        path = set()
        key = start
        while key not in done:
            if key in path:
                return 'Circular downstream path'
            path.add(key)
            _, _, distance, link, points, _ = legs[key]
            if (not isinstance(key, str) or not key.strip() or type(distance) not in (int, float)
                    or not math.isfinite(distance) or distance <= 0 or not isinstance(points, list)
                    or len(points) < 4 or len(points) % 2 or any(type(n) is not int for n in points)):
                return 'Invalid reach identifier, length or coordinates'
            if link in endings:
                break
            if link not in legs:
                return 'Missing downstream reach'
            if points[-2:] != legs[link][4][:2]:
                return 'Downstream coordinates do not meet'
            key = link
        done.update(path)
    if len(done) != len(legs):
        return 'Unreachable river reaches'
    if (len(starts), len(legs)) != (expected_starts, expected_legs):
        return 'Network counts differ from the reviewed edition'


def snapshot(slug, fetch):
    if slug not in SUPPORTED:
        return []
    files = [('Radon survey regions', 'data/catalogue.json', 'records', 'regions', None)]
    if slug == 'watershedjourney':
        files = [(k.upper() + ' stream network', 'network/' + k + '.json', 'starts', 'starts', k)
                 for k in NETWORKS]
    result = []
    for label, path, field, unit, region in files:
        url = 'https://coolcode.ca/' + slug + '/' + path
        count = None
        try:
            doc = fetch(url)
            if not isinstance(doc[field], list):
                raise ValueError
            count = len(doc[field])
            issue = network(doc, region) if region else radon(doc)
        except (OSError, HTTPException, RecursionError):
            issue = 'Could not read the reference file'
        except (KeyError, IndexError, TypeError, ValueError, OverflowError):
            issue = 'Invalid reference file or record layout'
        result.append(dict(label=label, url=url, unit=unit, count=count, issues=[issue] if issue else []))
    return result
