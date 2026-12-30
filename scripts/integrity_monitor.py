"""Hourly public data checks. Keep suspect readings out of the comparison baseline."""
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from copy import deepcopy
from datetime import datetime
from hashlib import sha256
from html import escape
from http.client import HTTPException
import json
import os
from time import monotonic, sleep
from urllib.error import HTTPError, URLError

from data_integrity import ATLAS, EXPLORER, AUTHORIZATIONS, SPECTRUM_KINDS, MONITORED, PROPERTY, review_reason
from import_checks import import_rule, DRAWERS, check_import, instant, period_index, reviewed_camping_gaps, reviewed_wdi_gaps
import index_checks
import static_checks
from refresh_dates import TIMEOUT, check_url, fetch_metadata, refresh, update_probe

CATALOGUE_URL = 'https://coolcode.ca/assets/tool-catalog.json'

# Editorial sections have public source files but no standalone catalogue listing.
CARE_GUIDE = 'https://coolcode.ca/directory/doctorcompass/config.json'
RELOCATED_PROBES = {
    ('maplelabel', 'https://coolcode.ca/maplelabel/labelcompare/data/examples.json'):
        ('labelcompare', 'https://coolcode.ca/labelcompare/data/examples.json'),
    ('doctorcompass', CARE_GUIDE): ('doctorcompass', 'https://coolcode.ca/doctorcompass/config.json'),
    ('parkvisits', 'https://coolcode.ca/parkvisits/parkencounters/series.json'):
        ('parkencounters', 'https://coolcode.ca/parkencounters/series.json'),
    ('atlanticdial', 'https://coolcode.ca/atlanticdial/dialback/radio.json'):
        ('dialback', 'https://coolcode.ca/dialback/radio.json'),
}
SECTION_PROBES = (
    dict(id='doctorcompass', section='directory', data_info=dict(mode='reference', probes=[
        dict(url=CARE_GUIDE, path=['reviewed'], label='Guide reviewed', value='2026-12-08',
             count_at=dict(path=['regions'], measure='length', unit='regions'), count=13)
    ])),
)


def spectrum_disagreement(responses):
    """Monthly releases can overlap. Compare only matching source editions."""
    if ATLAS not in responses or AUTHORIZATIONS not in responses:
        return []
    try:
        for kind in sorted(SPECTRUM_KINDS - {'terrestrial'}):
            atlas = responses[ATLAS]['imports'][kind]
            explorer = responses[AUTHORIZATIONS]['sources'][kind]['report']
            if atlas['extractDate'] == explorer['extractDate'] and any(
                    atlas[k] != explorer[k] for k in ('csvSha256', 'sourceRows', 'mappedRows',
                    'recoveredRows', 'excludedByReason', 'regions', 'withTx', 'receiveOnly', 'withoutFrequency')):
                return ['Check conflicting ISED reports for the same edition · ' + kind]
    except (TypeError, KeyError, IndexError):
        pass  # Each file is independently checked for missing or invalid fields.
    return []


def identity(tool_id, probe):
    # A new file, coverage definition, counter, unit or explicit scope revision
    # starts its own series. Labels and the position in an array are cosmetic.
    spec = {k: probe[k] for k in ('url', 'path', 'precision', 'end_path', 'count_at', 'integrity_revision') if k in probe}
    # Continue the original baseline for reviewed relocations only. The fetch
    # and dashboard use the new URL. Scope and selector changes still reset it.
    previous = RELOCATED_PROBES.get((tool_id, spec['url']))
    if previous:
        tool_id, spec['url'] = previous
    return sha256(json.dumps([tool_id, spec], sort_keys=True).encode()).hexdigest()[:24]


def check_catalogue(tools, published):
    """Catch equal-size omissions, duplicates and IDs pointed at the wrong project."""
    if not isinstance(published, list) or not all(isinstance(t, dict) and isinstance(t.get('id'), str) for t in published):
        return {}, 'The published tool directory could not be verified.'
    counts = Counter(t['id'] for t in published)
    by_id = {t['id']: t for t in published}
    problems = {}
    for tool in tools:
        slug = tool['id']
        if not counts[slug]:
            problems[slug] = 'Missing from the published directory'
        elif counts[slug] > 1:
            problems[slug] = 'Duplicate tool ID in the published directory'
        elif any(tool[k] != by_id[slug].get(k) for k in ('url', 'access', 'source', 'title')):
            problems[slug] = 'Published tool name, destination or repository differs from the catalogue'
    extra = len(counts.keys() - {t['id'] for t in tools})
    return problems, (f'{extra} unexpected tool IDs in the published directory.' if extra else '')


def drawer_history(doc, previous, problems):
    """Compare accepted coverage by collection ID. Equal totals can hide losses.

    Called only after import_checks validates all IDs, times and counts. Keep
    the timeline boundaries, never the downloaded notes, errors or values.
    """
    latest = {key: [d['first'], d['last'], d['periods'], d['rows'], d['checked']]
              for key, d in doc['drawers'].items()}
    lost = previous.keys() - latest.keys()
    shrank, older = [], []
    for key in previous.keys() & latest.keys():
        first, last, periods, rows, checked = latest[key]
        a, b, n, total, stamp = previous[key]
        if (len(first) != len(a) or period_index(first) > period_index(a)
                or period_index(last) < period_index(b) or periods < n or rows < total):
            shrank.append(key)
        if instant(checked) < instant(stamp):
            older.append(key)
    for label, keys in [('Missing collections', lost), ('Reduced history', shrank),
                        ('Earlier collection checks', older)]:
        if keys:
            examples = ', '.join(sorted(keys)[:4])
            problems.append(f'{label} ({len(keys)}) · {examples}')
    return latest


def capture_index(slug, url):
    # Only immutable, newest-first captures. Some other indexes intentionally
    # revise old dates, so imposing append-only rules on them would be wrong.
    return ((slug in ('statusledger', 'filingdelta', 'malwarelineage', 'launchledger',
                      'chargegaps', 'orbitalcensus', 'marinenames')
             and url == f'https://coolcode.ca/{slug}/data/index.json')
            or (slug == 'roadpulse' and url.endswith('/index.json') and import_rule(slug, url) is not None))


def capture_history(document, previous, issues, slug=None):
    """Identify a swapped or lost entry inside the shared part of two rolling windows."""
    entries = []
    for row in document['captures']:
        key = row.get('capturedAt') or row.get('captured_at') or row['label']
        # The file check has already parsed the date and matched the public path.
        ref = [row.get('file', row.get('path')), row.get('sha256'), row.get('count', row.get('records'))]
        if slug in ('orbitalcensus', 'chargegaps'):
            # Compare the full source digest, not the truncated prefix in the filename.
            ref += [row.get('sourceSha256'), row.get('sourceCommit'), row.get('recordCount'),
                    row.get('sourceRecordCount'), row.get('sourceUpdatedAt'), row.get('bytes'),
                    row.get('expandedBytes'), json.dumps(row['coverage'], sort_keys=True)]
        fingerprint = sha256(json.dumps(ref, separators=(',', ':')).encode()).hexdigest()[:24]
        entries.append([instant(key).strftime('%Y%m%dT%H%M%SZ'), fingerprint])
    if previous:
        stop = previous[0][0]
        start = entries[-1][0]
        before = [e for e in previous if e[0] >= start]
        current = [e for e in entries if e[0] <= stop]
        if len(entries) < len(previous):
            issues.append('Fewer saved captures. Check the archive retention window.')
        elif current != before:
            issues.append('Earlier capture missing or changed within the retained history')
    return entries


def record(slug, probe, previous, problems, now):
    key = identity(slug, probe)
    old = previous.get(key)
    baseline = old['baseline'] if old else [probe.get('value'), probe.get('count')]
    observed = [probe.get('value'), probe.get('count')] if not probe.get('unavailable') else None
    result = dict(key=key, label=probe['label'], url=probe['url'], observed=observed, baseline=baseline)
    if 'count_at' in probe:
        result['unit'] = probe['count_at']['unit']
    if observed:
        fields = dict(date=[baseline[0], observed[0]], count=[baseline[1], observed[1]])
        reason = review_reason(dict(tool=slug, label=probe['label'], fields=fields))
        if reason:
            problems.append(reason)
        if not observed[0] and not probe.get('undated'):
            problems.append('Source date could not be verified')
        if probe.get('notice'):
            # A labelled sample can be normal. A designated failed refresh
            # needs review even when the saved copy still reconciles.
            if probe.get('notice_if', {}).get('review') is True:
                problems.append(probe['notice'])
            else:
                result['notice'] = probe['notice']
    if probe.get('undated'):
        result['undated'] = True
    if problems:
        result['issues'] = list(dict.fromkeys(problems))
        result['since'] = (old or {}).get('since', now)
        result['runs'] = (old or {}).get('runs', 0) + 1
    else:
        result['baseline'] = observed
    return result


def reconcile_outage_edition(probe, responses, index_url, validate, fetch, deadline):
    """Re-read a split deployment once, without changing shared workflow evidence."""
    url = probe['url']
    status, index = responses[url], responses[index_url]
    versions = (status['edition'], index['version'])
    if versions[0] == versions[1] or deadline - monotonic() < 2 * TIMEOUT:
        return False
    for version in versions:
        if len(version) != 14 or not version.isascii() or not version.isdecimal():
            raise ValueError
        datetime.strptime(version, '%Y%m%d%H%M%S')
    check_url(url)
    check_url(index_url)
    fresh = fetch(url)
    if (fresh['edition'] < max(versions) or instant(fresh['checked_at']) < instant(status['checked_at'])
            or check_import('powerreturn', url, fresh) or deadline - monotonic() < TIMEOUT):
        raise ValueError
    companion = fetch(index_url)
    if not validate(fresh, companion):
        raise ValueError
    update_probe(probe, fresh)
    responses[url], responses[index_url] = fresh, companion
    probe['notice'] = 'The files showed different editions on the first read. Both passed together on the second read.'
    return True


def run(tools, now, previous=None, fetch=fetch_metadata, shared=None, budget=360, *, sections=()):
    """Reuse only responses read this run. Never reuse a previous run's HTTP cache."""
    tools = deepcopy(tools)
    prior = previous or {}
    by_key = {x['key']: x for row in prior.get('tools', []) for x in row['checks']}
    # Limit the extra work if a host stops responding. Queued probes remain
    # unavailable until a real read succeeds, never silently passed or removed.
    deadline = monotonic() + budget
    responses = {}
    def read(url):
        check_url(url)
        if shared is not None and url in shared:
            doc = shared[url]
        elif monotonic() < deadline:
            doc = fetch(url)
        else:
            raise TimeoutError
        responses[url] = doc
        return doc

    try:
        directory = read(CATALOGUE_URL)
    except (HTTPException, OSError, ValueError, RecursionError):
        directory = None
    directory_errors, warning = check_catalogue(tools, directory)
    tools.extend(deepcopy(sections))
    # Seed before refreshing, including the first run after adding a new probe.
    for tool in tools:
        for p in tool['data_info'].get('probes', []):
            by_key.setdefault(identity(tool['id'], p), {'baseline': [p.get('value'), p.get('count')]})
    failures = {}
    refresh(tools, fetch=read, problems=failures)
    # A good status file cannot make up for a missing index. Group repeated
    # references and allow one bounded retry for intermittent network errors
    # on our own static site. Never retry a bad document to get a green check.
    related = {rule[0] for tool in tools for p in tool['data_info'].get('probes', [])
               if p['url'] in responses and (rule := index_checks.rule(tool['id'], p['url']))}
    companion_errors, recovered_reads = {}, set()
    def load_companion(url):
        for attempt in range(2):
            try:
                read(url)
                if attempt:
                    recovered_reads.add(url)
                return
            except (ValueError, RecursionError):
                companion_errors[url] = 'The accompanying index returned incomplete or invalid data'
                return
            except (HTTPException, OSError) as exc:
                reason = exc.reason if isinstance(exc, URLError) else exc
                transient = isinstance(reason, (TimeoutError, ConnectionResetError))
                if isinstance(exc, HTTPError):
                    transient = exc.code in (502, 503, 504) and not (exc.headers or {}).get('Retry-After')
                if (attempt or not transient or not url.startswith('https://coolcode.ca/')
                        or deadline - monotonic() < TIMEOUT + 1):
                    companion_errors[url] = 'The accompanying index could not be downloaded' + (
                        ' after one retry' if attempt else '')
                    return
                sleep(1)
    if related:
        with ThreadPoolExecutor(max_workers=4) as pool:
            list(pool.map(load_companion, sorted(related - responses.keys())))

    spectrum_issues = spectrum_disagreement(responses)
    rows, cleared, observed_keys = [], [], set()
    for tool in tools:
        slug = tool['id']
        info = tool['data_info']
        row = dict(id=slug, mode=info['mode'], checks=[])
        if 'section' in tool:
            row['section'] = tool['section']
        if slug in directory_errors:
            row['directory'] = directory_errors[slug]
        evidence = {}
        probes = list(info.get('probes', []))
        if slug in static_checks.SUPPORTED:
            row['reconciled'] = True
            for item in static_checks.snapshot(slug, read):
                probes.append(dict(undated=True, url=item['url'], label=item['label'],
                                   count_at={'unit': item['unit']}, count=item['count'],
                                   unavailable=item['count'] is None, issues=item['issues']))
        for i, p in enumerate(probes):
            url = p['url']
            rule = import_rule(slug, url)
            companion = index_checks.rule(slug, url)
            # Two independent imports share this status file. The crossing
            # samples say nothing about the separate mapped stream segments.
            if slug == 'hiddenwater' and p.get('path') != ['crossing_retrieved']:
                companion = None
            if url in MONITORED or rule or companion:
                row['reconciled'] = True
            issues = list(p.get('issues', []))
            if p.get('unavailable') and not issues and (slug, i) not in failures:
                issues.append('Published file could not be read')
            if (slug, i) in failures:
                issues.append(failures[slug, i])
            if url in responses and url not in evidence:
                evidence[url] = check_import(slug, url, responses[url])
            issues.extend(evidence.get(url, []))
            if url in (EXPLORER, ATLAS):
                issues.extend(spectrum_issues)
            history = candidate = None
            sealed = False
            if slug == 'datadrawer' and url == 'https://coolcode.ca/' + DRAWERS:
                accepted = by_key[identity(slug, p)]
                history = accepted.get('collections', {})
                sealed = accepted.get('sealed', False)
                if not issues and not p.get('unavailable') and url in responses:
                    candidate = drawer_history(responses[url], history, issues)
                    if reviewed_camping_gaps(responses[url]['drawers'].get('campdays', {})):
                        p['notice'] = (p.get('notice', '') + ' Camp Calendar review · 12 historical RV comparisons '
                                       'withheld after equipment reclassification.').strip()
                    reviewed = [f"{k} ({r['newly_blank']})" for k, r in sorted(responses[url]['drawers'].items())
                                if reviewed_wdi_gaps(k, r)]
                    if reviewed:
                        p['notice'] = (p.get('notice', '') + ' World Bank blanks confirmed in CSV and JSON · '
                                       + ', '.join(reviewed) + '. Earlier editions remain available.').strip()
                    if sealed and not all('archive_sha256' in d for d in responses[url]['drawers'].values()):
                        issues.append('Archive checksums disappeared')
            index_keys = accepted_keys = None
            if companion:
                index_url, scope, validate = companion
                accepted_keys = by_key[identity(slug, p)].get('index_keys', [])
                if not issues and not p.get('unavailable') and url in responses:
                    try:
                        if index_url not in responses:
                            raise OSError
                        result = (slug == 'powerreturn' and reconcile_outage_edition(
                            p, responses, index_url, validate, fetch, deadline))
                        if not result:
                            result = validate(responses[url], responses[index_url])
                        if not result:
                            raise ValueError
                        index_keys = index_checks.history(slug, result, responses[index_url])
                        if set(accepted_keys).difference(index_keys):
                            issues.append('Previously listed years, identifiers or editions disappeared from the index')
                    except (HTTPException, OSError):
                        issues.append(companion_errors.get(index_url, 'The accompanying index could not be downloaded'))
                    except (AttributeError, IndexError, KeyError, TypeError, ValueError,
                            ArithmeticError, RecursionError, StopIteration):
                        issues.append('Check ' + scope)
            retained = series = None
            if capture_index(slug, url):
                retained = by_key[identity(slug, p)].get('captures', [])
                if not issues and not p.get('unavailable') and url in responses:
                    try:
                        series = capture_history(responses[url], retained, issues, slug)
                    except (AttributeError, IndexError, KeyError, TypeError, ValueError, ArithmeticError, RecursionError):
                        issues.append('Check the saved capture identities and dates')
            reading = record(slug, p, by_key, issues, now)
            if retained is not None:
                reading['captures'] = retained if 'issues' in reading or series is None else series
            if companion:
                reading['scope'] = (rule[0] + ', ' if rule else '') + scope
                reading['index_url'] = index_url
                if index_url in recovered_reads:
                    reading['notice'] = (reading.get('notice', '') + ' Index downloaded on the second attempt.').strip()
                reading['index_keys'] = accepted_keys if 'issues' in reading or index_keys is None else index_keys
            elif rule:
                reading['scope'] = rule[0]
            elif url == PROPERTY:
                reading['scope'] = 'property source totals, retained listings and final count'
            elif p.get('undated') and slug in static_checks.SUPPORTED:
                reading['scope'] = ('region IDs, sample counts and reported percentages' if slug == 'radonregions'
                                    else 'river network IDs, connections and fixed edition totals')
            if history is not None:
                if 'issues' in reading or candidate is None:
                    reading.update(collections=history, sealed=sealed)
                else:
                    reading.update(collections=candidate, sealed=all(
                        'archive_sha256' in d for d in responses[url]['drawers'].values()))
            key = reading['key']
            if key in observed_keys:
                raise ValueError('Duplicate integrity measurement')
            observed_keys.add(key)
            before = by_key.get(key, {})
            if before.get('issues') and not reading.get('issues'):
                cleared.append(dict(id=slug, label=p['label'], issues=before['issues'], since=before['since'], at=now))
            row['checks'].append(reading)
        rows.append(row)
    # An accidental deletion of a probe must not count as a recovery.
    missing = {x['key']: dict(id=r['id'], label=x['label'], key=x['key'])
               for r in prior.get('tools', []) for x in r['checks'] if x['key'] not in observed_keys}
    return dict(version=1, checked_at=now, tools=rows, expected_checks=len(observed_keys), directory_warning=warning,
                changed_definitions=list(missing.values()), recovered=(cleared + prior.get('recovered', []))[:60])


def publish_summary(report):
    lines = []
    if report['directory_warning']:
        lines.append(report['directory_warning'])
    for row in report['tools']:
        if 'directory' in row:
            lines.append(row['id'] + ' · ' + row['directory'])
        for check in row['checks']:
            if 'issues' in check:
                lines.append(' · '.join((row['id'], check['label'], ', '.join(check['issues']))))
    if report['changed_definitions']:
        lines.append(f"{len(report['changed_definitions'])} measurements removed or redefined. Review catalogue changes.")
    if os.getenv('GITHUB_ACTIONS') == 'true':
        for line in lines[:25]:
            print('::warning title=Data integrity::' + line.replace('%','%25').replace('\r','%0D').replace('\n','%0A'))
    if path := os.getenv('GITHUB_STEP_SUMMARY'):
        with open(path, 'a', encoding='utf-8') as out:
            count = sum(len(row['checks']) for row in report['tools'])
            print('## Data integrity\n', file=out)
            print(f"{count} published measurements · {len(lines)} review items · [Open Admin](https://coolcode.ca/admin/#integrity)\n", file=out)
            if lines:
                print('<pre>' + escape('\n'.join(lines[:100])) + '</pre>', file=out)
