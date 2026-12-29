#!/usr/bin/env python3
"""Read-only workflow/output observations for the admin; never dispatch or ping alerts."""
from concurrent.futures import ThreadPoolExecutor
import argparse
import base64
from croniter import croniter
import copy
import datetime as dt
import hashlib
import json
from functools import partial
from http.client import HTTPException
from urllib.error import HTTPError
import os
from pathlib import Path
import re
import sys
from time import monotonic
from threading import Event, Lock
from urllib.parse import quote, urlencode
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

import watchdog as wd
from lobby_receipt import verify_lobby_receipt

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'scripts'))
from refresh_dates import record_count, fetch_metadata, parse_metadata
import integrity_monitor
import visitor_checks
import delivery_checks
import render_checks
import provider_health
import verification

ACTIVE = wd.ACTIVE
FAILED = {'failure', 'timed_out', 'cancelled', 'action_required', 'startup_failure'}


# These collectors keep the first timestamp when a repeat check on the same
# UTC day keeps the same edition. Scope the exception to the reviewed file.
DAILY_EDITION = {
    ('jsdyer/occurrenceatlas', 'refresh-feature.yml'): ('pipeline-incidents/status.json', 'Publish checked records'),
    ('jsdyer/pollutantledger', 'pages.yml'): ('data/index.json', 'Save verified capture'),
    ('jsdyer/saraatlas', 'pages.yml'): ('data/index.json', 'Save verified capture'),
    ('jsdyer/terminalpulse', 'pages.yml'): ('data/index.json', 'Save verified capture'),
    ('jsdyer/ballothistory', 'pages.yml'): ('data/index.json', 'Save verified capture'),
    ('jsdyer/burstboard', 'pages.yml'): ('data/status.json', 'Save verified catalogue check'),
    ('jsdyer/consultationwatch', 'pages.yml'): ('data/index.json', 'Save verified capture'),
    ('jsdyer/researchgrants', 'pages.yml'): ('data/index.json', 'Save verified capture'),
    ('jsdyer/gridpulse', 'refresh-feature.yml'): ('monthly-generation/status.json', 'Publish checked records'),
    ('jsdyer/libraryworkbench', 'refresh-feature.yml'): ('provincial-library-statistics/status.json', 'Publish checked records'),
}


def matches_daily_edition(http, documents, row, check, start):
    repo = row['repo']
    policy = DAILY_EDITION.get((repo, row['workflow']))
    run = row['execution'].get('latest_collection') or {}
    if not policy or run.get('conclusion') != 'success' or not row['execution'].get('save_passed'):
        return False
    path, _ = policy
    url = 'https://coolcode.ca/' + repo.split('/')[1] + '/' + path
    if (check['url'] != url or check['status'] != 'fresh' or check.get('cached')
            or wd.timestamp(check['timestamp']).date() != start.date()):
        return False
    try:
        saved = http.request('GET', f'/repos/{repo}/contents/web/{path}?ref=main')
        if saved.get('encoding') != 'base64':
            return False
        raw = base64.b64decode(''.join(saved['content'].split()), validate=True)
        return parse_metadata(raw) == documents.documents[url]
    except (wd.SafeError, AttributeError, KeyError, TypeError, ValueError):
        return False


def reuse_reason(row, probe, check, start, documents):
    """Match exact collector gates. An allowed reuse never advances the reading."""
    ex = row['execution']
    run = ex.get('latest_collection') or ex.get('latest_refresh') or {}
    if run.get('conclusion') != 'success' or check['status'] != 'fresh':
        return None
    repo, workflow = row['repo'], row['workflow']
    base = 'https://coolcode.ca/' + repo.split('/')[1] + '/'
    path = check['url'].removeprefix(base)
    if not check['url'].startswith(base):
        return None
    checked = wd.timestamp(check['timestamp'])
    if ((repo, workflow) == ('jsdyer/fuelwindow', 'fuelcheck.yml') and path == 'data/nsw.json'
            and run['event'] == 'schedule' and start - checked < dt.timedelta(hours=12)):
        return 'Scheduled NSW checks reuse a verified edition for less than 12 hours.'
    if workflow != 'pages.yml':
        return None
    if (repo == 'jsdyer/bidwindow' and path in ('sources/chile.json', 'sources/nigeria.json')
            and (start.date() - checked.date()).days < 7):
        return 'This comparison refreshes every seventh UTC date.'
    if (repo == 'jsdyer/govgrade' and path == 'performance/captures/freshness.json'
            and probe['json_path'] in (['crux'], ['pagespeed'])
            and checked >= wd.due_at({'crons': ['43 7 * * 0']}, start, 0)):
        return 'Captured since the latest Sunday 07:43 UTC check was due.'
    doc = documents.documents.get(check['url'])
    if not isinstance(doc, dict):
        return None
    if (repo == 'jsdyer/warningreplay' and path == 'data/uk-archive.json'
            and probe['json_path'] == ['checked'] and run.get('event') in wd.REFRESH_EVENTS
            and dt.timedelta(0) <= start - checked < dt.timedelta(days=7)):
        # uk_library.py checks the age hourly but downloads the index only after seven days.
        from nature_imports import warnings
        try:
            if wd.timestamp(doc['checked']) == checked and warnings(doc):
                return 'The UK warning library is within its seven-day refresh interval. Hourly feeds are checked separately.'
        except (wd.SafeError, AttributeError, KeyError, IndexError, TypeError, ValueError, OverflowError):
            return None
    if (repo == 'jsdyer/gridpulse' and path == 'market-data/captures/aeso.json'
            and doc.get('source') == 'aeso' and isinstance(doc.get('tables'), list)
            and len(doc['tables']) == 2 and start.date() == checked.date()):
        # AESO's settlement date changes at Alberta midnight, after UTC midnight.
        try:
            zone = ZoneInfo('America/Edmonton')
        except ZoneInfoNotFoundError:
            return None
        if start.astimezone(zone).date() == checked.astimezone(zone).date():
            return 'Both AESO tables were checked on the same date as this run in UTC and Alberta.'
    if (repo == 'jsdyer/bankrates' and path in ('thailand.json','international.json') and run['event'] == 'push'
            and ex.get('due_at') and checked >= wd.timestamp(ex['due_at'])
            and ex.get('latest_refresh') and ex['latest_refresh'].get('conclusion') == 'success'
            and checked >= wd.timestamp(ex['latest_refresh']['at'])):
        if path == 'international.json':
            fields = probe['json_path']
            if len(fields) != 2 or fields[0] not in ('chile','turkiye','repo') or fields[1] != 'checkedAt':
                return None
            doc = doc.get(fields[0])
        if (isinstance(doc, dict) and doc.get('status') == 'ok' and doc.get('lastSuccessAt')
                and doc.get('lastSuccessAt') == doc.get('checkedAt')):
            return 'This push reused a successful rate check from the current weekday interval.'
    if (repo == 'jsdyer/headlinevault' and path == 'coverage/captures/freshness.json'
            and run['event'] == 'schedule' and doc.get('weeks') == 12):
        # source_views.week_starts leaves out the last three days and the partial week.
        cutoff = start.date() - dt.timedelta(days=3)
        through = cutoff - dt.timedelta(days=cutoff.weekday() + 1)
        if doc.get('through') == through.isoformat() and checked.date() > through:
            return 'The verified Media Cloud sample already covers all 12 expected weeks.'
    return None


def expected_subset(row, documents):
    """Explain an intentional skip only with separate, successful full-run evidence."""
    ex, out = row['execution'], row['output']
    latest, full = ex.get('latest') or {}, ex.get('latest_collection') or {}
    reviewed = ex.get('latest_step_check') or {}
    if (latest.get('conclusion') != 'success' or ex.get('collection_result') != 'success'
            or full.get('conclusion') != 'success' or full.get('event') not in wd.REFRESH_EVENTS
            or full == latest or out['status'] != 'recent' or ex.get('due_unobserved')
            or not ex.get('due_at') or out.get('run_alignment') not in ('at_or_after_start', 'date_only', 'permitted_cache')):
        return None
    repo = row['repo']
    passed = [s['name'] for s in reviewed.get('steps', []) if s['conclusion'] == 'success']
    skipped = [s['name'] for s in reviewed.get('steps', []) if s['conclusion'] == 'skipped']
    due = wd.timestamp(ex['due_at'])
    prior = wd.timestamp(ex.get('collection_started_at') or full['at'])
    if (row['workflow'] == 'pages.yml' and latest['event'] == 'push' and prior >= due
            and full == ex.get('latest_refresh') and not ex.get('incomplete_due_check')):
        if (repo == 'jsdyer/airpair' and reviewed.get('refresh_job_skipped')
                and reviewed.get('missing_steps') == ['Pair Taiwan MOENV and Langley particle readings']
                and passed == ['Check Washington AirNow coverage'] and len(reviewed['steps']) == 1):
            return 'The push ran AirNow. The Taiwan job only runs on scheduled and manual checks.'
        if reviewed.get('status') == 'partial':
            if (repo == 'jsdyer/fxreceipt' and passed == ['Check Bank of Thailand exchange rates']
                    and skipped == ['Refresh Bank of Canada annual rates']):
                return 'The push ran the Thai rate step. The Canadian step only runs on scheduled and manual checks.'
            if (repo == 'jsdyer/headlinevault' and passed == ['Collect public source tables']
                    and skipped == ['Collect a complete GDELT sample']):
                return 'The push ran the public tables step. GDELT runs on schedule or by request.'
    if ((repo, row['workflow']) == ('jsdyer/weatherarchive', 'uk.yml') and latest['event'] == 'schedule'
            and reviewed.get('status') == 'partial' and reviewed.get('rain_gate_passed')
            and passed == ['Archive UK weather and model runs']
            and skipped == ['Estimate town precipitation rates from the midnight grid']):
        start = wd.timestamp(reviewed['models_started_at'])
        base = 'https://coolcode.ca/weatherarchive/uk/data/'
        rain = documents.documents.get(base + 'rain.json')
        models = [wd.timestamp(c['timestamp']) for c in out['checks'] if c['url'] == base + 'models.json']
        if (start >= due and prior.date() == start.date() and prior < start
                and isinstance(rain, dict) and rain.get('run') == start.strftime('%Y-%m-%dT00:00:00Z')
                and len(models) == 2 and min(models) >= start - dt.timedelta(minutes=5)
                and all(wd.timestamp(c['timestamp']).date() == start.date() for c in out['checks'])):
            return 'The scheduled run updated both model checks. The midnight rain grid for that UTC day was already saved.'
    return None


def run_record(run, repo):
    if not isinstance(run, dict) or not isinstance(run.get('id'), int):
        return None
    created = wd.timestamp(run.get('run_started_at') or run['created_at'])
    return {'id': run['id'], 'attempt': run.get('run_attempt', 1), 'at': wd.stamp(created), 'event': str(run.get('event', 'unknown')),
            'status': str(run.get('status', 'unknown')), 'conclusion': run.get('conclusion'),
            'url': f"https://github.com/{repo}/actions/runs/{run['id']}"}


class MetadataTransfer:
    """Count only completed, parsed CoolCode documents in this observation."""
    def __init__(self):
        self.lock = Lock()
        self.totals = {'files': 0, 'body_bytes': 0, 'decoded_bytes': 0}

    def measure(self, body, decoded):
        with self.lock:
            self.totals['files'] += 1
            self.totals['body_bytes'] += body
            self.totals['decoded_bytes'] += decoded

    def publish(self, report):
        report['read_transfer'] = report['history'][0]['read_transfer'] = self.totals.copy()
        if path := os.getenv('GITHUB_STEP_SUMMARY'):
            with open(path, 'a', encoding='utf-8') as out:
                print('\n## CoolCode metadata downloads\n', file=out)
                print(f"{self.totals['files']:,} parsed responses · {self.totals['body_bytes']:,} bytes "
                      f"transferred · {self.totals['decoded_bytes']:,} bytes after decompression. "
                      "Excludes headers, failed reads, HTML and browser checks.", file=out)


def public_metadata(url, client, measure=None):
    """Apply the same completeness checks before sharing a read with the integrity pass."""
    for attempt in range(3):
        try:
            return fetch_metadata(url, timeout=client.timeout, redirects=wd.NoRedirect(), measure=measure)
        except HTTPError as error:
            if error.code < 500 or attempt == 2:
                kind = {401: 'authentication_failed', 403: 'permission_denied', 429: 'rate_limited'}
                raise wd.SafeError(kind.get(error.code, 'http_error'), error.code) from None
        except (OSError, HTTPException):
            if attempt == 2:
                raise wd.SafeError('network_error') from None
        except (ValueError, RecursionError):
            raise wd.SafeError('invalid_json') from None
        client.retry_delay(attempt)


class ReportHTTP:
    """Stop the whole observation on a shared GitHub limit, before replacing the report."""
    def __init__(self, client, stopped, public_reads=None, measure=None):
        self.measure = measure
        self.client, self.stopped, self.public_reads = client, stopped, public_reads

    def request(self, method, path, **kwargs):
        if self.stopped.is_set():
            raise RuntimeError('GitHub observation stopped. Keeping the previous dated report.')
        try:
            if self.public_reads is not None and kwargs.get('public') and method == 'GET':
                result = public_metadata(path, self.client, self.measure)
                self.public_reads.setdefault(path, result)
                return result
            return self.client.request(method, path, **kwargs)
        except wd.SafeError as exc:
            if exc.kind != 'rate_limited' or kwargs.get('public'):
                raise
            self.stopped.set()
            retry = wd.stamp(exc.retry_at) if exc.retry_at else 'the next scheduled check'
            print(f'::error::GitHub limited workflow reads. Keeping the previous dated report. Retry after {retry}.', flush=True)
            raise RuntimeError('Incomplete observation due to GitHub API limit') from exc


def previous_steps(previous, candidate, names, save_step):
    """Reuse only the same completed attempt and the same reviewed step names."""
    execution = (previous or {}).get('execution', {})
    evidence = execution.get('latest_step_check') or {}
    if (previous and previous.get('repo') == 'jsdyer/weatherarchive'
            and previous.get('workflow') == 'uk.yml' and evidence.get('status') == 'partial'
            and 'rain_gate_passed' not in evidence):
        return None  # Recheck reports saved before the midnight-grid gate was observed.
    if (not candidate or candidate['status'] != 'completed' or execution.get('latest') != candidate
            or evidence.get('status') not in ('success', 'skipped', 'failure', 'partial')
            or evidence.get('missing_steps') or evidence.get('error')
            or sorted(step['name'] for step in evidence.get('steps', [])) != sorted(names)
            or evidence.get('save_step') != save_step):
        return None
    return copy.deepcopy(evidence)


class PublicDocuments:
    """One target's public responses, reused for timestamp and count reads."""
    def __init__(self, http):
        self.http, self.documents = http, {}

    def request(self, method, url, *, public=False):
        assert method == 'GET' and public
        if url not in self.documents:
            self.documents[url] = self.http.request('GET', url, public=True)
        return self.documents[url]


MLAB_JOBS = ('query', 'record')


def sample_jobs(run, jobs):
    """Only a completed record job can confirm an M-Lab sample was saved."""
    steps = [{'name': job['name'], 'conclusion': job.get('conclusion')} for job in jobs]
    if run.get('conclusion') in FAILED or any(step['conclusion'] in FAILED for step in steps):
        return {'status': 'failure', 'steps': steps}
    if sorted(step['name'] for step in steps) != list(MLAB_JOBS):
        return {'status': 'unavailable', 'error': 'unrecognized_sample_jobs'}
    results = {step['name']: step['conclusion'] for step in steps}
    if run.get('conclusion') == 'success' and results == dict(query='success', record='success'):
        return {'status': 'success', 'steps': steps}
    if results == dict(query='success', record='skipped'):
        return {'status': 'skipped', 'steps': steps, 'no_sample': True}
    return {'status': 'unavailable', 'error': 'unverified_sample_jobs'}


def collection_check(http, repo, run, names, save_step=None):
    """Only reviewed source steps can prove that a push performed collection."""
    if not run or run['status'] != 'completed':
        return {'status': 'pending'}
    try:
        jobs = http.request('GET', f"/repos/{repo}/actions/runs/{run['id']}/jobs?filter=latest&per_page=100")
        if not isinstance(jobs, dict) or not isinstance(jobs.get('jobs'), list):
            return {'status': 'unavailable', 'error': 'invalid_job_response'}
        if repo == 'jsdyer/lastmilepercentile' and names == MLAB_JOBS:
            return sample_jobs(run, jobs['jobs'])
        steps = [step for job in jobs['jobs'] for step in (job.get('steps') or [])
                 if step.get('name') in names]
        missing = sorted(set(names) - {step['name'] for step in steps})
        results = {step.get('conclusion') for step in steps}
        if results & FAILED:
            status = 'failure'
        elif missing or len(steps) != len(names):
            status = 'unavailable'
        elif results == {'success'}:
            status = 'success'
        elif results == {'skipped'}:
            status = 'skipped'
        elif results == {'success', 'skipped'}:
            status = 'partial'
        else:
            status = 'unavailable'
        result = {'status': status, 'steps': [{'name': s['name'], 'conclusion': s.get('conclusion')} for s in steps]}
        if repo == 'jsdyer/airpair' and run['event'] == 'push' and missing:
            result['refresh_job_skipped'] = [job.get('conclusion') for job in jobs['jobs']
                                             if job.get('name') == 'refresh'] == ['skipped']
        if repo == 'jsdyer/weatherarchive' and status == 'partial' and run['event'] == 'schedule':
            gates = [s.get('conclusion') for job in jobs['jobs'] for s in (job.get('steps') or [])
                     if s.get('name') == 'Check for a new UK midnight precipitation file']
            starts = [s.get('started_at') for s in steps if s['name'] == 'Archive UK weather and model runs']
            result['rain_gate_passed'] = gates == ['success'] and len(starts) == 1 and bool(starts[0])
            if result['rain_gate_passed']:
                result['models_started_at'] = wd.stamp(wd.timestamp(starts[0]))
        if save_step:
            result['save_step'] = save_step
            saves = [step.get('conclusion') for job in jobs['jobs'] for step in (job.get('steps') or [])
                     if step.get('name') == save_step]
            result['save_passed'] = saves == ['success']
        if missing:
            result['missing_steps'] = missing
        if status in ('success', 'failure') and all(s.get('started_at') for s in steps):
            result['started_at'] = wd.stamp(min(wd.timestamp(s['started_at']) for s in steps))
        if status == 'failure' and all(s.get('completed_at') for s in steps):
            result['completed_at'] = wd.stamp(max(wd.timestamp(s['completed_at']) for s in steps))
        return result
    except wd.SafeError as error:
        return {'status': 'unavailable', 'error': error.kind}
    except (AttributeError, KeyError, TypeError, ValueError):
        return {'status': 'unavailable', 'error': 'invalid_job_response'}


def port_coverage(document, now):
    """Separate unavailable and retained schedules from ports awaiting publication."""
    names = dict(VAN='Vancouver', VIC='Victoria', JNU='Juneau', HAL='Halifax',
                 CHT='Charlottetown', SJN='Saint John', SYD='Sydney', LOU='Louisbourg')
    ports = document['ports']
    if not isinstance(ports, list) or not ports or len(ports) != document['configured_port_count']:
        raise ValueError('Incomplete port status')
    coverage = {status: [] for status in ('ok', 'retained', 'unavailable', 'pending')}
    seen = set()
    for port in ports:
        code = port['code']
        if not re.fullmatch(r'[A-Z0-9_-]{1,32}', code) or code in seen:
            raise ValueError('Invalid port code')
        seen.add(code)
        name = names.get(code, code)
        status = port['status']
        if status not in ('ok', 'retained', 'unavailable', 'pending'):
            raise ValueError('Invalid port status')
        coverage[status].append(name)
        if port.get('check_outcome') == 'policy':
            if status not in ('unavailable', 'retained'):
                raise ValueError('A port access issue cannot confirm a schedule or release notice')
            coverage.setdefault('policy', []).append(name)
        if status == 'retained' and port.get('check_outcome') == 'pending':
            coverage['pending'].append(name)
        if status == 'retained' and port.get('targeted_checked_at'):
            stamp = wd.timestamp(port['targeted_checked_at'])
            if stamp > now or stamp != wd.timestamp(port['checked_at']):
                raise ValueError('Invalid targeted check')
            coverage.setdefault('targeted', []).append(dict(area=name, checked_at=wd.stamp(stamp)))
    return coverage


def regulator_coverage(doc, now):
    """A successful publication can retain individual registers or notice feeds."""
    names = dict(aglc='Alberta', agco='Ontario', kahnawake='Kahnawà:ke', tobique='Tobique',
                 mgcb='Michigan', ngc='Nevada', njccc='New Jersey', ksa='Netherlands',
                 ukgc='Great Britain', acma='Australia', mga='Malta', cga='Curaçao')
    fields = ('failed_sources', 'failed_notice_indexes', 'failed_warning_lists')
    if any(not isinstance(doc[k], list) for k in fields) or not isinstance(doc['source_checks'], dict):
        raise ValueError('Invalid regulator coverage')
    kept, dates, issues = [], [], []
    for key in doc['failed_sources']:
        if not isinstance(key, str) or not re.fullmatch(r'[a-z0-9_-]{1,40}', key):
            raise ValueError('Invalid regulator identifier')
        area = names.get(key, key.upper())
        value = doc['source_checks'].get(key)
        if value is None:
            issues.append(dict(name=area, status='failed', detail='No verified register date available'))
            continue
        checked = wd.timestamp(value)
        if checked > now + dt.timedelta(minutes=5):
            raise ValueError('Future regulator check')
        kept.append(area)
        item = dict(area=area, checked_at=wd.stamp(checked))
        reviews = doc.get('independent_checks', {})
        if not isinstance(reviews, dict):
            raise ValueError('Invalid independent checks')
        review = reviews.get(key)
        if isinstance(review, dict) and review.get('kind') == 'direct':
            if wd.timestamp(review['checked_at']) != checked:
                raise ValueError('Independent download and retained register dates differ')
            item['independent_checked_at'] = wd.stamp(checked)
        if isinstance(review, dict) and review.get('kind') == 'partial':
            reviewed = wd.timestamp(review['checked_at'])
            if reviewed > now + dt.timedelta(minutes=5):
                raise ValueError('Future regulator review')
            if reviewed >= checked:
                item['partial_review_at'] = wd.stamp(reviewed)
        dates.append(item)
    for field, label in [('failed_notice_indexes', 'Notice indexes'), ('failed_warning_lists', 'Warning lists')]:
        if doc[field]:
            issues.append(dict(name=label, status='failed', detail='Latest collection was incomplete'))
    # Individual CGA certificates can fail even when both PDF editions advanced.
    certificates = doc.get('certificate_checks', [])
    if not isinstance(certificates, list) or len(certificates) > 40:
        raise ValueError('Invalid certificate receipt')
    for check in certificates:
        permit = check['licence_id']
        if not re.fullmatch(r'(OGL|CGA)/[0-9]{4}/[0-9]{1,8}/[0-9]{1,8}', permit) or check['state'] not in ('verified','invalid','unavailable'):
            raise ValueError('Unrecognized certificate check')
        if check['state'] != 'verified':
            day = dt.date.fromisoformat(check['attempted'])
            issues.append(dict(name='Curaçao certificate ' + permit, status='failed',
                               detail=f"Separate check {check['state']} on {day}. See the dated roster."))
    result = dict(retained_areas=kept, retained_checks=dates, sources=issues)
    # A policy pause has its own history. It cannot suppress a real failure or
    # share a current receipt with a register that is still being fetched.
    paused = doc.get('paused_sources', {})
    if not isinstance(paused, dict):
        raise ValueError('Invalid regulator pause list')
    for key, pause in sorted(paused.items()):
        if (key not in names or not isinstance(pause, dict) or key in doc['source_checks']
                or key in doc.get('independent_checks', {}) or any(key in doc[k] for k in fields)):
            raise ValueError('Invalid or conflicting regulator pause')
        since = dt.date.fromisoformat(pause['since'])
        register = wd.timestamp(pause['register_checked_at'])
        warnings = dt.date.fromisoformat(pause['warnings_checked_at'])
        if (since > now.date() or register.date() > since or warnings > since
                or register > now + dt.timedelta(minutes=5)):
            raise ValueError('Invalid regulator pause dates')
        result.setdefault('paused_sources', []).append(dict(
            name=names[key], since=since.isoformat(), register_checked_at=wd.stamp(register),
            warnings_checked_at=warnings.isoformat()))
    return result


def retained_checks(document, areas, now):
    """Keep full checks distinct from reviews of indexed copies. Omit diagnostics."""
    retained = document['retained_sources']
    sources = {}
    for source in document.get('sources', []):
        key = source['id']
        if key not in retained:
            continue
        if key in sources:
            raise ValueError('Duplicate retained directory')
        item = {'area': areas[key]}
        for field in ('checked_at', 'independent_checked_at', 'indexed_review_at'):
            if field != 'checked_at' and source.get(field) is None:
                continue
            stamp = wd.timestamp(source[field])
            if stamp > now + dt.timedelta(minutes=5):
                raise ValueError('Future directory review')
            item[field] = wd.stamp(stamp)
        receipt = source.get('independent_check')
        if (isinstance(receipt, dict) and re.fullmatch(r'[0-9a-f]{64}', str(source.get('sha256')))
                and receipt.get('sha256') == source['sha256'] and receipt.get('url') == source.get('url')
                and source.get('url')):
            stamp = wd.timestamp(receipt['at'])
            if wd.timestamp(source['checked_at']) <= stamp <= now + dt.timedelta(minutes=5):
                item['independent_checked_at'] = wd.stamp(stamp)
        sources[key] = item
    return [sources[key] for key in retained]


def classify(row):
    execution, output = row['execution'], row['output']
    issues = []
    if execution.get('state') not in (None, 'active'):
        issues.append('Workflow is ' + execution['state'].replace('_', ' '))
    if execution.get('error'):
        issues.append('Workflow results could not be read')
    if execution.get('due_unobserved'):
        if execution.get('refresh_since_due'):
            issues.append('A workflow ran, but no new collection was confirmed for this scheduled check. Review skipped steps and retries.')
        else:
            issues.append('No ' + ('scheduled/manual ' if row['output']['status'] != 'not_configured' else '') + 'run observed for the latest due time')
    latest = execution.get('latest')
    refresh = execution.get('latest_collection', execution.get('latest_refresh'))
    collection_result = execution.get('collection_result')
    if latest and latest.get('conclusion') in FAILED:
        issues.append('Latest workflow run ' + latest['conclusion'].replace('_', ' '))
    if output.get('retained_areas'):
        issues.append('Using earlier records for ' + ', '.join(output['retained_areas']))
    ports = output.get('port_coverage', {})
    policy_note = ('Automated access could not be confirmed for ' + ', '.join(ports['policy'])
                   + '. The collector stopped before requesting the schedule.') if ports.get('policy') else ''
    if ports.get('retained'):
        issues.append('Using earlier schedules for ' + ', '.join(ports['retained']))
    if output['status'] in ('stale', 'unavailable', 'invalid'):
        issues.append('Published check ' + output['status'])
    if any(x.get('error') for x in row.get('counts', [])):
        issues.append('A published record count could not be verified')
    failed_sources = [s['name'] for s in output.get('sources', []) if s['status'] != 'ok']
    if failed_sources:
        issues.append('Published capture reports source problems: ' + ', '.join(failed_sources))
    if output.get('source_status_error'):
        issues.append('Published source results could not be verified')
    if collection_result == 'failure' and refresh == latest and latest and latest.get('conclusion') not in FAILED:
        issues.append('Reviewed source collection steps failed, despite the workflow result')
    if refresh and refresh != latest and collection_result == 'failure':
        if latest and latest.get('conclusion') == 'success' and execution.get('latest_step_check', {}).get('status') == 'skipped':
            issues.append('The last GitHub download failed. The later site build passed, but collection was skipped. Check the published dates for separate updates.')
        elif latest and latest.get('status') in ACTIVE:
            issues.append('The previous collection failed. A new run is queued or in progress.')
        else:
            issues.append('The last verified collection failed. A later run has not confirmed recovery.')
    # A successful push also executes the reviewed workflow-only checks.
    # Preserve the older manual attempt in history. A dataset build still needs
    # evidence that collection ran before it can clear an earlier failure.
    elif (refresh and refresh != latest and collection_result is None and refresh.get('conclusion') in FAILED
          and not (output['status'] == 'not_configured' and latest and (latest.get('conclusion') == 'success' or latest.get('status') in ACTIVE))):
        issues.append('Latest scheduled or manual refresh workflow failed')
    if issues:
        if ports.get('unavailable'):
            issues.append('No readable schedule for ' + ', '.join(ports['unavailable']) + '.')
        if policy_note:
            issues.append(policy_note)
        return 'attention', issues
    if latest and latest['status'] in ACTIVE:
        return 'running', ['Workflow is queued or running; output result is independent']
    if not latest or latest.get('conclusion') != 'success':
        return 'limited', ['A successful latest execution was not observed']
    if unreadable := execution.get('unreadable_step_run'):
        return 'limited', [f"Could not verify the check steps for run {unreadable['id']}: " + execution['step_read_error'].replace('_', ' ')]
    if output['status'] == 'not_configured':
        return 'workflow_only', ['This registered check does not publish a dataset; inspect its run for check details']
    latest_check = execution.get('incomplete_due_check') or execution.get('latest_step_check', {})
    if execution.get('collection_unconfirmed') or (latest_check.get('status') in ('unavailable', 'partial')
                                                  and not execution.get('expected_subset')):
        if latest_check.get('missing_steps'):
            return 'limited', ['The workflow ran. GitHub has no matching step for ' + ', '.join(latest_check['missing_steps']) +
                               ' in that run. It may predate a new or renamed step. Check the next collection.']
        if latest_check.get('status') == 'partial':
            skipped = [s['name'] for s in latest_check['steps'] if s['conclusion'] == 'skipped']
            reason = 'The workflow skipped ' + ', '.join(skipped) + '. The other reviewed steps passed.'
            if collection_result == 'success' and refresh:
                day = wd.timestamp(refresh['at']).strftime('%Y-%m-%d')
                reason += f' All reviewed steps passed together in the {day} UTC run.'
            return 'limited', [reason]
        if latest_check.get('status') == 'skipped':
            if latest_check.get('no_sample'):
                return 'limited', ['The record job was skipped. No saved sample was confirmed in the inspected runs.']
            return 'limited', ['The latest build skipped collection. None of the inspected runs confirmed all current steps. Check the next collection run.']
        return 'limited', ['Could not verify all configured collection steps from GitHub']
    if output.get('blocked_retries'):
        return 'limited', ['Document Trail reused earlier readings after blocked retries. The dates below show when each source was last read.']
    if output.get('run_alignment') == 'mixed':
        return 'limited', ['Some published source checks predate the collection run: ' + ', '.join(output['older_checks'])]
    if output.get('run_alignment') == 'predates_success':
        return 'limited', ['The published check is earlier than the collection run. Compare the dates below to see whether an older capture is still in use.']
    if not refresh:
        return 'limited', ['No scheduled/manual execution found in the latest 20 runs']
    if ports.get('unavailable'):
        if policy_note:
            return 'limited', [policy_note, 'No readable schedule for ' + ', '.join(ports['unavailable']) + '.']
        return 'limited', ['The collector could not read the schedule for ' + ', '.join(ports['unavailable']) + '.']
    if execution.get('expected_subset'):
        return 'checked', [execution['expected_subset'] + ' All reviewed steps passed together on ' +
                           refresh['at'][:10] + ' UTC.']
    if output.get('run_alignment') == 'same_day_edition':
        return 'checked', ['Collection passed. The published status matches the repository and keeps an earlier check time from the same UTC day.']
    if latest_check.get('no_sample'):
        return 'checked', ['The latest run saved no sample. The displayed date belongs to the last recorded sample.']
    return 'checked', ['Workflow and configured published checks are available']


# Reviewed against the linked public job, keyed to one attempt. Never carry a
# diagnosis into a rerun. The report publishes fixed prose, never raw log text.
REVIEWED_FAILURES = {
    ('jsdyer/abusepulse', 50700047268, 1): (156446578822, 'Both CRTC report indexes returned HTTP 403 to GitHub. The published date can reflect an independent check.'),
    ('jsdyer/recallradar', 50690697309, 1): (156417074543, 'The Transport Canada seat notice check returned HTTP 403. The earlier review date still applies.'),
    ('jsdyer/lobbytrail', 50691468479, 1): (156419506562, 'Both GitHub downloads of the federal lobbying export returned HTTP 403.'),
    ('jsdyer/beachsheet', 50689309765, 1): (156412618286, 'The Metro Vancouver beach site request timed out while retrieving the station list.'),
    ('jsdyer/lawdelta', 50699478076, 1): (156444796517, 'The source capture returned HTTP 502. The previous edition was retained.'),
    ('jsdyer/exportneighbours', 50675390450, 1): (156368648571, 'WTO Time Series returned HTTP 500. Check the provider before changing the key.'),
    ('jsdyer/schoolcompass', 50702926661, 1): (156455752941, 'The directory download returned HTTP 503. The previous publication remains available.'),
    ('jsdyer/gc-domain-graveyard', 48529628291, 1): (149093353640, 'The Library and Archives Canada highlights failed the format check again. Check the response for missing entries or a changed layout.'),
    ('jsdyer/abusepulse', 48521008209, 1): (149063431794, 'The CRTC refused the English and French report requests from GitHub (HTTP 403).'),
    ('jsdyer/lobbytrail', 48509346865, 1): (149023300429, 'The federal lobbying registry refused both download attempts from GitHub (HTTP 403).'),
    ('jsdyer/lawdelta', 48525233509, 1): (149078117700, 'The BC Laws document request returned HTTP 502. The collector kept the previous edition.'),
    ('jsdyer/gridpulse', 48525233093, 1): (149078112994, 'The November 2026 NB Power file failed the minimum hourly record count. Grid Pulse kept the saved New Brunswick data.'),
    ('jsdyer/gc-domain-graveyard', 48524511667, 1): (149075594918, 'The collector found fewer than six expected highlights on the Library and Archives Canada page. An incomplete response or a layout change could explain this.'),
}


def failed_job_evidence(http, repo, latest, jobs):
    """Expose useful evidence without copying arbitrary annotations or private URLs."""
    reviewed = REVIEWED_FAILURES.get((repo, latest['id'], latest['attempt']))
    result = []
    for job in jobs:
        identifier = job.get('id')
        if job.get('conclusion') != 'failure' or type(identifier) is not int or identifier <= 0:
            continue
        item = {'id': identifier}
        if reviewed and reviewed[0] == identifier:
            item['reviewed'] = reviewed[1]
        # GitHub often reports only an exit code. In that case show the failed
        # step and link, leaving the underlying cause unknown.
        try:
            annotations = http.request('GET', f'/repos/{repo}/check-runs/{identifier}/annotations?per_page=30')
            if isinstance(annotations, list):
                codes = {code for a in annotations if isinstance(a, dict) and a.get('annotation_level') == 'failure'
                         for code in re.findall(r'\bHTTP(?: Error| status)?[ :]+([45]\d\d)\b', str(a.get('message','')), re.I)}
                if codes:
                    item['http_codes'] = sorted(codes)[:5]
        except wd.SafeError:
            pass
        result.append(item)
        if len(result) == 4:
            break
    return result


def observe(target, tools, now, http, previous=None, fresh=False):
    repo, workflow = target['repo'], str(target['workflow'])
    row = {'repo': repo, 'workflow': workflow, 'titles': [t['title'] for t in tools],
           'tool_ids': [t['id'] for t in tools], 'observed_at': wd.stamp(now), 'execution': {}, 'counts': [],
           'workflow_url': f'https://github.com/{repo}/actions/workflows/{workflow}'}
    cadence = wd.cadence_minutes(target, now)
    due = wd.due_at(target, now, target.get('grace_minutes', min(cadence / 2, 120)))
    row['execution']['due_at'] = wd.stamp(due)
    row['execution']['next_schedule'] = wd.stamp(min(
        croniter(expr, now).get_next(dt.datetime) for expr in target['crons']))
    daily = DAILY_EDITION.get((repo, workflow))
    prefix = f'/repos/{repo}/actions/workflows/{quote(workflow, safe="")}'
    try:
        metadata = http.request('GET', prefix)
        if not isinstance(metadata, dict) or not isinstance(metadata.get('state'), str):
            raise wd.SafeError('invalid_workflow_response')
        row['execution']['state'] = metadata['state']
        # A new workflow cannot miss a cron occurrence before GitHub created it.
        # Edits and dispatches never reset the schedule's observation window.
        created_at = metadata.get('created_at')
        schedule_due = not created_at or due >= wd.timestamp(created_at)
        if not schedule_due:
            row['execution']['due_at'] = None
        payload = http.request('GET', prefix + '/runs?' + urlencode({'branch': target['branch'], 'per_page': 20}))
        runs = payload.get('workflow_runs') if isinstance(payload, dict) else None
        if not isinstance(runs, list):
            raise wd.SafeError('invalid_workflow_runs_response')
        runs = sorted((r for r in runs if r.get('head_branch') == target['branch']),
                      key=lambda r: wd.timestamp(r['created_at']), reverse=True)
        row['execution']['latest'] = run_record(runs[0], repo) if runs else None
        refreshes = [r for r in runs if r.get('event') in wd.REFRESH_EVENTS]
        row['execution']['latest_refresh'] = run_record(refreshes[0], repo) if refreshes else None
        row['execution']['history_limit'] = 20
        # A data publisher may only build retained data on push. The six reviewed
        # workflow-only targets perform their checks on push too, so a recent
        # push execution is valid evidence that those checks actually ran.
        due_runs = refreshes if target.get('freshness') else runs
        row['execution']['due_unobserved'] = schedule_due and not any(wd.timestamp(r['created_at']) >= due for r in due_runs)
        latest = row['execution']['latest']
        names = target.get('collection_steps', [])
        if (repo, workflow) == ('jsdyer/lastmilepercentile', 'nightly.yml'):
            names = MLAB_JOBS
        if names:
            collection, collection_result = None, None
            latest_evidence = {'status': 'unavailable'}
            incomplete = None
            # A README/build push can follow a failed collector push. Inspect the
            # bounded run history, not just the latest run and latest dispatch.
            for index, source_run in enumerate(runs):
                candidate = run_record(source_run, repo)
                save_step = daily and daily[1]
                # A manual refresh still rereads the run list and public files.
                # The jobs for a completed attempt are immutable. Rechecking
                # them all can exhaust the repository budget before publication.
                evidence = None if index else previous_steps(previous, candidate, names, save_step)
                if evidence is None:
                    evidence = collection_check(http, repo, candidate, names, save_step)
                if index == 0:
                    latest_evidence = evidence
                if evidence.get('error'):
                    # The run may have executed its source steps. An older
                    # success cannot establish what happened in this one.
                    row['execution']['unreadable_step_run'] = candidate
                    row['execution']['step_read_error'] = evidence['error']
                    break
                # A scheduled run can predate newly added step names. Its
                # existence is certain even when its collection is unverified.
                # Keep this evidence across later build-only pushes.
                if (not incomplete and source_run.get('event') in wd.REFRESH_EVENTS
                        and wd.timestamp(source_run['created_at']) >= due
                        and evidence['status'] in ('unavailable', 'partial')):
                    incomplete = dict(evidence, run=candidate)
                if evidence['status'] in ('success', 'failure'):
                    collection, collection_result = candidate, evidence['status']
                    if daily:
                        row['execution']['save_passed'] = evidence.get('save_passed', False)
                    if evidence.get('started_at'):
                        row['execution']['collection_started_at'] = evidence['started_at']
                    if evidence.get('completed_at'):
                        row['execution']['collection_failed_at'] = evidence['completed_at']
                    break
            row['execution']['latest_step_check'] = latest_evidence
            row['execution']['latest_collection'] = collection
            row['execution']['collection_result'] = collection_result
            row['execution']['collection_unconfirmed'] = collection is None
            # A deployment-only retry reuses the earlier successful build. Its
            # new run start is neither a new collection nor a new due occurrence.
            observed_attempt = collection and wd.timestamp(row['execution'].get('collection_started_at') or collection['at']) >= due
            pending_refresh = any(r.get('event') in wd.REFRESH_EVENTS and r.get('status') in ACTIVE
                                  and wd.timestamp(r['created_at']) >= due for r in runs)
            unreadable = row['execution'].get('unreadable_step_run')
            unknown_attempt = unreadable and wd.timestamp(unreadable['at']) >= due
            unresolved = schedule_due and not (observed_attempt or pending_refresh or unknown_attempt)
            if unresolved and incomplete:
                row['execution']['incomplete_due_check'] = incomplete
            row['execution']['due_unobserved'] = unresolved and not incomplete
            if row['execution']['due_unobserved']:
                row['execution']['refresh_since_due'] = any(wd.timestamp(r['created_at']) >= due for r in refreshes)
        if latest and latest.get('conclusion') in FAILED:
            try:
                jobs = http.request('GET', f"/repos/{repo}/actions/runs/{latest['id']}/jobs?filter=latest&per_page=100")
                # A later quality check can fail even after Pages deployed.
                # Only describe the job result. Live data has independent checks.
                for job in jobs.get('jobs', []):
                    if (str(job.get('name', '')).lower() in ('deploy', 'deploy pages', 'deploy to github pages')
                            and job.get('conclusion') == 'success' and type(job.get('id')) is int and job['id'] > 0):
                        row['execution']['passed_deploy_job'] = job['id']
                        break
                row['execution']['failed_jobs'] = failed_job_evidence(http, repo, latest, jobs.get('jobs', []))
                row['execution']['failed_steps'] = [str(step['name'])[:200] for job in jobs.get('jobs', [])
                    for step in (job.get('steps') or []) if step.get('conclusion')=='failure'][:10]
            except (wd.SafeError, KeyError, TypeError, ValueError):
                row['execution']['step_details_unavailable'] = True
    except wd.SafeError as error:
        row['execution']['error'] = error.kind
    except (ValueError, KeyError, TypeError):
        row['execution']['error'] = 'invalid_workflow_response'

    documents = PublicDocuments(http)
    probes = target.get('freshness', [])
    count_specs = [p for t in tools for p in t.get('data_info', {}).get('probes', []) if p.get('count_at')]
    marker = hashlib.sha256(json.dumps({'run': row['execution'].get('latest'),
        'counts': [{k: p.get(k) for k in ('url', 'label', 'count_at')} for p in count_specs]}, sort_keys=True).encode()).hexdigest()
    # Unresolved evidence must be re-read: a separate publication workflow or
    # a verified local import can repair it without changing this workflow's ID.
    # Read timestamps and coverage from the same edition of each small status document.
    needs_document = (repo, workflow) in {('jsdyer/buildingreport', 'refresh.yml'),
                                          ('jsdyer/bikecounts', 'refresh.yml'), ('jsdyer/schoolcompass', 'pages.yml'),
                                          ('jsdyer/beachsheet', 'refresh.yml'), ('jsdyer/beachsheet', 'montevideo.yml'),
                                          ('jsdyer/gridpulse', 'pages.yml'), ('jsdyer/bankrates', 'pages.yml'),
                                          ('jsdyer/headlinevault', 'pages.yml'), ('jsdyer/warningreplay', 'pages.yml'),
                                          ('jsdyer/weatherarchive', 'uk.yml'), ('jsdyer/fuelwindow', 'pages.yml')}
    reread = fresh or bool(daily) or needs_document or repo in ('jsdyer/documenttrail', 'jsdyer/highwayframe', 'jsdyer/portwindow', 'jsdyer/gamblingregulatorwatch', 'jsdyer/carecompass', 'jsdyer/corporateghosts', 'jsdyer/waitatlas', 'jsdyer/dincompare', 'jsdyer/inspectiontrail') or (previous or {}).get('status') in ('attention', 'limited')
    row['probe_cache'] = {} if reread else copy.deepcopy((previous or {}).get('probe_cache', {}))
    checks = wd.freshness_checks(target, documents, now, cadence, cache=row['probe_cache'], refresh_marker=marker, due=row['execution']['due_at'])
    for result, probe in zip(checks, probes):
        result.update(label=probe['label'], url=probe['url'], precision=probe.get('precision', 'timestamp'))
    states = {x['status'] for x in checks}
    status = ('not_configured' if not checks else 'invalid' if 'future_timestamp' in states
              else 'unavailable' if 'error' in states else 'stale' if 'stale' in states else 'recent')
    row['output'] = {'status': status, 'checks': checks}
    if (repo, workflow) == ('jsdyer/buildingreport', 'refresh.yml') and checks:
        # New Toronto evaluations can be valid while the three order files
        # still describe different editions. Keep their evidence separate.
        try:
            city = documents.documents['https://coolcode.ca/buildingreport/data/status.json']['toronto']
            retained = city['enforcement_retained']
            checked = wd.timestamp(city['enforcement_checked_at'])
            edition = wd.timestamp(city['enforcement_updated_at'])
            retrieved = wd.timestamp(city['checked_at'])
            if (type(retained) is not bool or not edition <= checked <= retrieved
                    or retrieved > now + dt.timedelta(minutes=5)):
                raise ValueError('Invalid Toronto order dates or retention flag')
            kept = [dict(area='Toronto enforcement orders', checked_at=wd.stamp(checked))] if retained else []
            row['output'].update(retained_areas=[item['area'] for item in kept], retained_checks=kept)
        except (KeyError, TypeError, ValueError, OverflowError):
            row['output']['source_status_error'] = True
    if (repo, workflow) == ('jsdyer/bankrates', 'pages.yml') and checks:
        try:
            rates = documents.documents['https://coolcode.ca/bankrates/international.json']
            for source in ('chile', 'turkiye', 'repo'):
                record = rates[source]
                if (record['status'] != 'ok' or not record['checkedAt']
                        or record['lastSuccessAt'] != record['checkedAt']
                        or not isinstance(record['observations'], list) or not record['observations']):
                    raise ValueError('Unverified international rate check')
        except (KeyError, TypeError, ValueError):
            row['output']['source_status_error'] = True
    if (repo, workflow) == ('jsdyer/warningreplay', 'pages.yml') and checks:
        try:
            polar = documents.documents['https://coolcode.ca/warningreplay/data/polar.json']
            last = polar['samples'][-1]
            if (polar['status'] != 'ok' or not polar['checked']
                    or not (polar['last_attempt'] == polar['checked'] == last['at'])
                    or not isinstance(last['sent'], list) or type(polar['count']) is not int
                    or polar['count'] != len(last['sent'])):
                raise ValueError('Unverified polar low sample')
        except (IndexError, KeyError, TypeError, ValueError):
            row['output']['source_status_error'] = True
    if repo == 'jsdyer/documenttrail' and checks:
        try:
            status_doc = documents.documents[probes[0]['url']]
            # Keep only reviewed IDs. Never copy provider responses to the report.
            blocked = []
            for key in ('crtc-intervene', 'crtc-unlocking', 'wireless-code', 'internet-code'):
                error = (status_doc['documents'].get(key) or {}).get('error')
                if (isinstance(error, str) and re.fullmatch(r'HTTP Error 403(?:: .*)?', error)
                        and key + ' · ' + error in status_doc['errors']):
                    blocked.append(key)
            if blocked:
                row['output']['crtc_blocked'] = blocked
            if status_doc['errors'] != [] or not status_doc['documents']:
                raise ValueError('Incomplete document check')
            reused = []
            for item in status_doc['documents'].values():
                if item.get('error'):
                    raise ValueError('Document check failed')
                if item.get('retry_note'):
                    reused.append(dict(name=item['name'], checked=wd.stamp(wd.timestamp(item['checked']))))
            if reused:
                row['output']['blocked_retries'] = reused
        except (AttributeError, KeyError, TypeError, ValueError):
            row['output']['source_status_error'] = True
    if repo == 'jsdyer/highwayframe' and checks:
        labels = dict(ns='Nova Scotia', nl='Newfoundland and Labrador', bc='British Columbia',
                      van='Vancouver', surrey='Surrey', toronto='Toronto', calgary='Calgary')
        try:
            areas = documents.documents[probes[0]['url']]['areas']
            if not isinstance(areas, dict) or not labels.keys() <= areas.keys():
                raise ValueError('Missing camera areas')
            kept = []
            for code, area in areas.items():
                if not isinstance(area.get('retained'), bool):
                    raise ValueError('Missing camera retention status')
                checked = wd.timestamp(area['retrieved'])
                if checked > now:
                    raise ValueError('Future camera check')
                if area['retained']:
                    kept.append(dict(area=labels.get(code, code), checked_at=wd.stamp(checked)))
            row['output'].update(retained_checks=kept, retained_areas=[item['area'] for item in kept])
        except (AttributeError, KeyError, TypeError, ValueError):
            row['output']['source_status_error'] = True
    if repo == 'jsdyer/gamblingregulatorwatch' and checks:
        try:
            row['output'].update(regulator_coverage(documents.documents[probes[0]['url']], now))
        except (KeyError, TypeError, ValueError, OverflowError):
            row['output']['source_status_error'] = True
    if repo == 'jsdyer/portwindow' and checks:
        try:
            row['output']['port_coverage'] = port_coverage(documents.documents['https://coolcode.ca/portwindow/data/status.json'], now)
        except (KeyError, TypeError, ValueError):
            row['output']['source_status_error'] = True
    if (repo, workflow) == ('jsdyer/beachsheet', 'montevideo.yml') and checks:
        try:
            doc = documents.documents[probes[0]['url']]
            if (doc['ok'] is not True or doc['error'] is not None or
                    doc['checked_at'] != doc['attempted_at'] or
                    type(doc['count']) is not int or doc['count'] <= 0):
                raise ValueError('Unverified station snapshot')
        except (KeyError, TypeError, ValueError):
            row['output']['source_status_error'] = True
    if (repo in ('jsdyer/dincompare', 'jsdyer/inspectiontrail') or
            (repo, workflow) in {('jsdyer/fuelwindow', 'pages.yml'), ('jsdyer/beachsheet', 'refresh.yml')}) and checks:
        try:
            if repo == 'jsdyer/dincompare':
                doc = documents.request('GET', 'https://coolcode.ca/dincompare/data/coverage/status.json', public=True)
                flags = [(name, doc[key + '_retained'], doc[key + '_checked_at'])
                         for key, name in [('sk', 'Saskatchewan'), ('nb', 'New Brunswick')]]
            elif repo == 'jsdyer/beachsheet':
                doc = documents.documents['https://coolcode.ca/beachsheet/data/status.json']
                # Earlier captures have neither metadata field. Verify the
                # retained date against the separately published archive.
                flags = []
                if 'metro_retained' in doc or 'metro_checked_at' in doc:
                    archive = documents.documents['https://coolcode.ca/beachsheet/data/metro-vancouver.json']
                    if doc['metro_checked_at'] != archive['checked']:
                        raise ValueError('Different Metro Vancouver editions')
                    at = wd.timestamp(doc['metro_checked_at']) if 'T' in doc['metro_checked_at'] else dt.datetime.combine(
                        dt.date.fromisoformat(doc['metro_checked_at']), dt.time(), tzinfo=wd.UTC)
                    flags = [('Metro Vancouver', doc['metro_retained'], wd.stamp(at))]
            elif repo == 'jsdyer/fuelwindow':
                doc = documents.documents['https://coolcode.ca/fuelwindow/data/prices.json']
                labels = {'ns': 'Nova Scotia', 'pei': 'Prince Edward Island', 'nb': 'New Brunswick'}
                # The configured freshness probes read the provincial rows by position.
                if ([s['id'] for s in doc['sources']] != list(labels)
                        or any(s['status'] not in ('ok', 'retained') for s in doc['sources'])):
                    raise ValueError
                flags = [(labels[s['id']], s['status'] == 'retained', s['checked_at']) for s in doc['sources']]
            else:
                doc = documents.request('GET', 'https://coolcode.ca/inspectiontrail/data/quebec-status.json', public=True)
                flags = [('Québec food convictions', doc['retained'], doc['checked_at'])]
            if any(type(flag) is not bool for _, flag, _ in flags):
                raise ValueError
            row['output']['retained_areas'] = [name for name, flag, _ in flags if flag]
            kept = []
            for name, flag, checked in flags:
                if flag:
                    stamp = wd.timestamp(checked)
                    if stamp > now + dt.timedelta(minutes=5):
                        raise ValueError
                    kept.append(dict(area=name, checked_at=wd.stamp(stamp)))
            row['output']['retained_checks'] = kept
        except (wd.SafeError, KeyError, TypeError, ValueError):
            row['output']['source_status_error'] = True
    # A green build can publish a mix of previous and current sources. Read
    # the flags from the same document as the timestamp, even inside the TTL.
    if (repo, workflow) in {('jsdyer/bikecounts', 'refresh.yml'), ('jsdyer/schoolcompass', 'pages.yml')} and checks:
        try:
            kept = []
            if repo == 'jsdyer/bikecounts':
                doc = documents.documents['https://coolcode.ca/bikecounts/data/index.json']
                cities = doc['cities']
                labels = {'vancouver': 'Vancouver', 'montreal': 'Montréal', 'halifax': 'Halifax'}
                if set(cities) != set(labels):
                    raise ValueError('Review changed city coverage')
                for key, label in labels.items():
                    source = cities[key]
                    day = dt.date.fromisoformat(source['checked_at'])
                    if type(source['retained']) is not bool or day > now.date():
                        raise ValueError('Invalid city check')
                    if source['retained']:
                        kept.append(dict(area=label, checked_at=day.isoformat()))
            else:
                doc = documents.documents['https://coolcode.ca/schoolcompass/data/status.json']
                sources = doc['sources']
                if (not isinstance(sources, list) or len(set(s['id'] for s in sources)) != len(sources)
                        or not any(s['id'] == 'ab-schools' for s in sources)
                        or any(type(s['records']) is not int or s['records'] < 1 for s in sources)
                        or sum(s['records'] for s in sources) != doc['records']
                        or min(wd.timestamp(s['retrieved_at']) for s in sources) != wd.timestamp(doc['checked_at'])):
                    raise ValueError('Inconsistent school directory coverage')
                for source in sources:
                    checked = wd.timestamp(source['retrieved_at'])
                    if checked > now + dt.timedelta(minutes=5):
                        raise ValueError('Future directory check')
                    if 'retained' in source:
                        detail = source['retained']
                        if not isinstance(detail, dict):
                            raise ValueError('Invalid school directory receipt')
                        if (source['id'] == 'ab-schools' and detail.get('http_status') == 503
                                and set(detail) == {'attempted_at', 'http_status'}):
                            area = 'Alberta schools'
                        elif (source['id'] == 'nl-schools' and detail.get('reason') == 'timeout'
                                and set(detail) == {'attempted_at', 'reason'}):
                            area = 'Newfoundland and Labrador · NLSchools'
                        else:
                            raise ValueError('Unverified retained school directory')
                        if not checked < wd.timestamp(detail['attempted_at']) <= now + dt.timedelta(minutes=5):
                            raise ValueError('Invalid school directory check time')
                        kept.append(dict(area=area, checked_at=wd.stamp(checked)))
            row['output'].update(retained_areas=[item['area'] for item in kept], retained_checks=kept)
        except (KeyError, TypeError, ValueError, OverflowError):
            row['output']['source_status_error'] = True
    if repo == 'jsdyer/corporateghosts' and checks:
        # A successful federal build can still carry an older regional extract.
        names = {'alberta': 'Alberta non-profits', 'quebec': 'Québec co-operatives',
                 'money': 'FINTRAC incorporation records'}
        try:
            regional = documents.request('GET', 'https://coolcode.ca/corporateghosts/data/regional.json', public=True)
            if any(type(regional[key]['retained']) is not bool for key in names):
                raise ValueError
            row['output']['retained_areas'] = [name for key, name in names.items() if regional[key]['retained']]
            dates = [(name, dt.date.fromisoformat(regional[key]['checked'])) for key, name in names.items()
                     if regional[key]['retained']]
            if any(day > now.date() for _, day in dates):
                raise ValueError
            row['output']['retained_checks'] = [dict(area=name, checked_at=day.isoformat()) for name, day in dates]
        except (wd.SafeError, KeyError, TypeError, ValueError):
            row['output']['source_status_error'] = True
    if repo in ('jsdyer/carecompass', 'jsdyer/waitatlas') and checks:
        # Explain which directories need a new check, without publishing
        # download diagnostics or treating the other provinces as stale.
        areas = dict(yt='Yukon', nu='Nunavut', nt='Northwest Territories', bc='British Columbia',
                     ns='Nova Scotia', nb='New Brunswick', on='Ontario', ab='Alberta', qc='Quebec',
                     mb='Manitoba', nl='Newfoundland and Labrador', sk='Saskatchewan', pe='Prince Edward Island')
        try:
            slug = repo.split('/')[1]
            status_doc = documents.request('GET', f'https://coolcode.ca/{slug}/data/status.json', public=True)
            if slug == 'waitatlas':
                areas = {'ab': 'Alberta', 'sk': 'Saskatchewan', 'on': 'Ontario',
                         'nb': 'New Brunswick', 'nl': 'Newfoundland and Labrador',
                         'qc': 'Québec', 'ns': 'Nova Scotia', 'bc-historical': 'BC historical',
                         'bc-interim': 'BC interim', 'mb-cataract': 'Manitoba cataracts',
                         'mb-hipknee': 'Manitoba hip and knee', 'mb-cardiac': 'Manitoba cardiac'}
                flagged = []
                for source in status_doc['sources']:
                    if type(source['retained']) is not bool:
                        raise ValueError
                    if source['retained']:
                        flagged.append(source['id'])
                if sorted(flagged) != sorted(status_doc['retained_sources']):
                    raise ValueError
            retained = status_doc['retained_sources']
            if not isinstance(retained, list) or not all(key in areas for key in retained):
                raise ValueError
            row['output']['retained_areas'] = [areas[key] for key in retained]
            if retained and 'sources' in status_doc:
                row['output']['retained_checks'] = retained_checks(status_doc, areas, now)
        except (wd.SafeError, KeyError, TypeError, ValueError):
            row['output']['source_status_error'] = True
    if (repo, workflow) == ('jsdyer/lobbytrail', 'refresh.yml'):
        row['output']['federal_export_receipt'] = verify_lobby_receipt(documents, now)
    refresh = row['execution'].get('latest_collection', row['execution'].get('latest_refresh'))
    collected = row['execution'].get('collection_result', refresh and refresh.get('conclusion')) == 'success'
    if refresh and collected and checks and all(c.get('timestamp') for c in checks):
        collection_start = wd.timestamp(row['execution'].get('collection_started_at') or refresh['at'])
        precise = [c for c in checks if c['precision'] != 'date' and c.get('timestamp')]
        early = [(c, p) for c, p in zip(checks, probes) if c in precise and
                 wd.timestamp(c['timestamp']) < collection_start - dt.timedelta(minutes=5)]
        if early:
            matched = [c for c, _ in early if matches_daily_edition(http, documents, row, c, collection_start)]
            if matched:
                row['output']['same_day_checks'] = [c['label'] for c in matched]
            for c, p in early:
                if reason := reuse_reason(row, p, c, collection_start, documents):
                    c['reuse'] = reason
            older = [c['label'] for c, p in early if c not in matched and not c.get('reuse')
                     if not isinstance(p.get('cache_max_age_seconds'), (int, float))
                     or (collection_start - wd.timestamp(c['timestamp'])).total_seconds() > p['cache_max_age_seconds']]
            if older:
                row['output']['older_checks'] = older
                row['output']['run_alignment'] = 'mixed' if len(older) < len(precise) else 'predates_success'
            elif matched:
                row['output']['run_alignment'] = 'same_day_edition'
            else:
                row['output']['run_alignment'] = 'permitted_cache'
                windows = [p['cache_max_age_seconds'] for c, p in early if not c.get('reuse')]
                if windows:
                    row['output']['cache_max_age_seconds'] = min(windows)
        elif any(c['precision'] == 'date' for c in checks):
            row['output']['run_alignment'] = 'date_only'
        else:
            row['output']['run_alignment'] = 'at_or_after_start'
    for probe in probes:
        if 'source_status_path' not in probe:
            continue
        try:
            document = documents.request('GET', probe['url'], public=True)
            statuses = wd.json_value(document, probe['source_status_path'])
            if not isinstance(statuses, dict) or not statuses or not all(isinstance(k, str) and isinstance(v, str) for k, v in statuses.items()):
                raise ValueError('Invalid source status map')
            row['output'].setdefault('sources', []).extend(
                {'name': name[:100], 'status': 'ok' if result == 'ok' else 'failed',
                 'detail': result[:300]} for name, result in sorted(statuses.items()))
        except (wd.SafeError, KeyError, IndexError, TypeError, ValueError):
            row['output']['source_status_error'] = True
    # Use only reviewed catalogue count definitions on the documents already read.
    # Do not download every dataset again, guess a minimum count, or infer freshness
    # from an observation year or a changed count.
    seen = set()
    for tool in tools:
        for probe in tool.get('data_info', {}).get('probes', []):
            url, spec = probe['url'], probe.get('count_at')
            if not spec:
                continue
            key = json.dumps([url, spec], sort_keys=True)
            if key in seen:
                continue
            seen.add(key)
            if url not in documents.documents:
                if any(c['url']==url and c.get('cached') for c in checks):
                    row['counts'].extend(copy.deepcopy(c) for c in (previous or {}).get('counts', [])
                        if c.get('definition')==key and not c.get('error'))
                continue
            count = {'label': probe['label'], 'unit': spec.get('unit', 'records'), 'url': url,
                     'definition': key, 'read_at': wd.stamp(now)}
            try:
                value = record_count(documents.documents[url], spec)
                if value is None:
                    raise ValueError('Invalid count')
                count['value'] = value
            except (ValueError, KeyError, TypeError):
                count['error'] = 'count_missing_or_invalid'
            row['counts'].append(count)
    for url, document in documents.documents.items():
        if isinstance(document, dict) and document.get('status') == 'awaiting_publication':
            row['output']['note'] = 'Official catalogue checked; next archive is awaiting publication'
    if checks and all(c.get('cached') for c in checks) and (previous or {}).get('output', {}).get('note'):
        row['output']['note'] = previous['output']['note']
    if subset := expected_subset(row, documents):
        row['execution']['expected_subset'] = subset
        row['execution'].pop('incomplete_due_check', None)
    row['status'], row['reasons'] = classify(row)
    return row


def observation_signature(row):
    return {'status': row['status'], 'output': row['output']['status'],
            'latest_id': (row['execution'].get('latest') or {}).get('id'),
            'latest_attempt': (row['execution'].get('latest') or {}).get('attempt'),
            'latest_result': (row['execution'].get('latest') or {}).get('conclusion'),
            'refresh_id': (row['execution'].get('latest_refresh') or {}).get('id'),
            'refresh_attempt': (row['execution'].get('latest_refresh') or {}).get('attempt'),
            'refresh_result': (row['execution'].get('latest_refresh') or {}).get('conclusion'),
            'state': row['execution'].get('state'), 'error': row['execution'].get('error'),
            'due_unobserved': row['execution'].get('due_unobserved'),
            'run_alignment': row['output'].get('run_alignment'),
            'older_checks': row['output'].get('older_checks', []),
            'sources': row['output'].get('sources', []),
            **({'port_coverage':row['output']['port_coverage']} if row['output'].get('port_coverage') else {}),
            **({'retained_areas':row['output']['retained_areas']} if row['output'].get('retained_areas') else {}),
            **({'retained_checks':row['output']['retained_checks']} if row['output'].get('retained_checks') else {}),
            **({'paused_sources':row['output']['paused_sources']} if row['output'].get('paused_sources') else {}),
            **({'blocked_retries':row['output']['blocked_retries']} if row['output'].get('blocked_retries') else {}),
            'source_status_error': row['output'].get('source_status_error'),
            'federal_export_receipt': row['output'].get('federal_export_receipt'),
            'collection_result': row['execution'].get('collection_result'),
            'step_read_error': row['execution'].get('step_read_error'),
            'counts': [{k: c[k] for k in ('label', 'value', 'error') if k in c} for c in row.get('counts', [])]}


def assemble(rows, now, previous=None, run_id=None):
    report = {'version': 1, 'checked_at': wd.stamp(now), 'expected_interval_seconds': 3600,
              'stale_after_seconds': 10800, 'rows': rows, 'changes': []}
    if run_id and re.fullmatch(r'[1-9][0-9]*', run_id):
        report['run_url'] = f'https://github.com/jsdyer/jsdyer.github.io/actions/runs/{run_id}'
    report['summary'] = {s: sum(r['status'] == s for r in rows) for s in ('attention', 'running', 'limited', 'workflow_only', 'checked')}
    old = {(r['repo'], r['workflow']): r for r in (previous or {}).get('rows', [])}
    for row in rows:
        before = old.get((row['repo'], row['workflow']))
        if before and observation_signature(before) != observation_signature(row):
            report['changes'].append({'repo': row['repo'], 'workflow': row['workflow'],
                                      'before': observation_signature(before), 'after': observation_signature(row)})
    entry = {k: report[k] for k in ('checked_at', 'summary', 'changes')}
    if 'run_url' in report:
        entry['run_url'] = report['run_url']
    report['history'] = [entry, *[h for h in (previous or {}).get('history', []) if h.get('checked_at') != entry['checked_at']]][:24]
    return report


def force_fresh(requested, env):
    """The watchdog fills scheduled slots using the same dispatch endpoint as Admin."""
    recovery = (env.get('GITHUB_ACTIONS') == 'true'
                and env.get('GITHUB_REPOSITORY') == 'jsdyer/jsdyer.github.io'
                and env.get('GITHUB_EVENT_NAME') == 'workflow_dispatch'
                and env.get('GITHUB_ACTOR') == 'jsdyer-coolcode-watchdog[bot]')
    return requested and not recovery


class WorkflowHeaders:
    """Collect only quota fields from the same requests the other repositories see."""
    def __init__(self, opener):
        self.opener = opener
        self.readings = []

    def open(self, *args, **kwargs):
        response = self.opener.open(*args, **kwargs)
        left = response.headers.get('X-RateLimit-Remaining', '')
        reset = response.headers.get('X-RateLimit-Reset', '')
        if re.fullmatch('[0-9]{1,12}', left) and re.fullmatch('[0-9]{1,12}', reset):
            self.readings.append((int(left), int(reset)))
        return response


def workflow_budget(client, target):
    # /rate_limit can describe a different allowance from cross-repository
    # reads. Probe the actual workflow metadata and run history with the
    # existing no-redirect client, before any concurrent use of that client.
    prefix = '/repos/' + target['repo'] + '/actions/workflows/' + quote(target['workflow'], safe='')
    query = urlencode({'branch': target['branch'], 'per_page': 20})
    headers = WorkflowHeaders(client.opener)
    client.opener = headers
    try:
        client.request('GET', prefix)
        client.request('GET', prefix + '/runs?' + query)
    finally:
        client.opener = headers.opener
    return min(headers.readings, default=None)


def check_read_budget(client, targets):
    """Wait at most once, before starting any site checks or observation clocks."""
    target = next((t for t in targets if t['repo'] != 'jsdyer/jsdyer.github.io'), None)
    if not target:
        return
    # Metadata + history for every target. Allow additional step, retry and
    # failure-detail reads, without requiring a worst-case cold-cache budget.
    minimum = 2 * len(targets) + (len(targets) + 3) // 4
    for attempt in range(2):
        try:
            reading = workflow_budget(client, target)
        except wd.SafeError as error:
            if error.kind == 'rate_limited' and error.retry_at:
                reset = int(error.retry_at.timestamp())
            elif error.kind in ('network_error', 'http_error', 'invalid_json', 'permission_denied'):
                # A single missing or inaccessible workflow is assessed in the normal pass.
                print('::warning::Read budget unavailable. Live API limits still apply.', flush=True)
                return
            else:
                raise
        else:
            if not reading:
                print('::warning::Unrecognized read budget. Live API limits still apply.', flush=True)
                return
            remaining, reset = reading
            print(f'Workflow read budget {remaining} remaining. Estimated requirement {minimum}.', flush=True)
            if remaining >= minimum:
                return
        wait = max(1, reset - int(client.now().timestamp()) + 5)
        if attempt or wait > 15 * 60:
            raise RuntimeError('Insufficient GitHub read budget. Previous report retained. '
                               'Retry after the next available quota window.')
        print(f'::warning::Low GitHub read budget. Waiting {wait}s for reset before checking tools.', flush=True)
        client.sleep(wait)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--previous', type=Path)
    parser.add_argument('--fresh', action='store_true', help='Read published metadata again instead of using the saved probe cache')
    args = parser.parse_args()
    fresh = force_fresh(args.fresh, os.environ)
    if args.fresh and not fresh:
        print('Watchdog recovery uses the normal hourly check schedule.')
    config = json.loads((ROOT / 'services/refresh-watchdog/targets.json').read_text())
    wd.validate_config(config)
    tools = json.loads((ROOT / 'data/tools.json').read_text())
    previous = json.loads(args.previous.read_text()) if args.previous and args.previous.exists() else None
    old = {(r['repo'], r['workflow']): r for r in (previous or {}).get('rows', [])}
    actions = (os.getenv('GITHUB_ACTIONS') == 'true'
               and os.getenv('GITHUB_REPOSITORY') == 'jsdyer/jsdyer.github.io')
    if actions:
        check_read_budget(wd.HTTP(os.environ.get('GH_TOKEN'), timeout=15), config['targets'])
    started = monotonic()
    stopped = Event()
    public_reads = {}
    transfer = MetadataTransfer()
    def check(target):
        matched = [t for t in tools if t['source'].rstrip('/') == 'https://github.com/' + target['repo']]
        http = ReportHTTP(wd.HTTP(os.environ.get('GH_TOKEN'), timeout=15), stopped, public_reads, transfer.measure)
        result = observe(target, matched, dt.datetime.now(wd.UTC), http,
                         old.get((target['repo'], str(target['workflow']))), fresh=fresh)
        print(target['repo'], target['workflow'], result['status'], flush=True)
        return result
    # Run the browser in parallel with the normal read-only observations.
    # Never launch from a local watchdog install or during an offline replay.
    browser = None
    with ThreadPoolExecutor(max_workers=5) as independent:
        if actions:
            prior = (previous or {}).get('verification') or {}
            started_at = dt.datetime.now(wd.UTC)
            # Push triggers are restricted to monitoring changes. Confirm the new
            # rules on current evidence before trusting results from older code.
            repeat = fresh or os.getenv('GITHUB_EVENT_NAME') == 'push'
            pages = independent.submit(delivery_checks.observe, tools, prior.get('delivery'), started_at, repeat)
            editions = independent.submit(verification.compare_editions, prior, started_at, repeat)
            credentials = independent.submit(provider_health.observe, prior.get('credentials'))
            renders = independent.submit(render_checks.observe, tools, prior.get('renders'), started_at)
            # An unrelated monitoring push should not replay every public page.
            # The browser suite validates its code and target routes separately.
            # Explicit operator dispatch still forces fresh evidence.
            browser = independent.submit(visitor_checks.observe, (previous or {}).get('visitor_checks'),
                                         dt.datetime.now(wd.UTC), fresh)
        with ThreadPoolExecutor(max_workers=4) as pool:
            rows = list(pool.map(check, config['targets']))
        if stopped.is_set():
            raise RuntimeError('Incomplete workflow observation. Previous report retained.')
        report = assemble(rows, dt.datetime.now(wd.UTC), previous, os.environ.get('GITHUB_RUN_ID'))
        report['read_mode'] = 'fresh' if fresh else 'cached_where_unchanged'
        # Do not persist source documents or send a token to a data URL. The
        # integrity pass also covers unscheduled tools and bypasses old cached reads.
        integrity = integrity_monitor.run(tools, report['checked_at'], (previous or {}).get('integrity'),
                                          fetch=partial(fetch_metadata, measure=transfer.measure),
                                          sections=integrity_monitor.SECTION_PROBES,
                                          shared=public_reads, budget=min(360, 720 - (monotonic() - started)))
    transfer.publish(report)
    if browser:
        report['visitor_checks'] = browser.result()
        visitor_checks.summary(report['visitor_checks'])
    report['integrity'] = integrity
    integrity_monitor.publish_summary(integrity)
    if browser:
        verification.record(tools, report, previous, pages, editions, args.output.parent,
                            dt.datetime.now(wd.UTC), renders.result(), credentials.result())
    wd.atomic_json(args.output, report)
    print(json.dumps(report['summary']))
    # Observed failures belong in the report; failure to produce/save the report
    # fails this monitoring job. The existing watchdog owns recovery and alerts.


if __name__ == '__main__':
    main()
