"""Check selected overdue public sources. A separate service owns dispatch."""
import base64
import datetime as dt
import gzip
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import watchdog as wd

REPORT = 'https://raw.githubusercontent.com/jsdyer/jsdyer.github.io/collector-outcomes-log/collector-outcomes.json'
APP = 'jsdyer-coolcode-watchdog[bot]'
RECEIVER = 'vps-recovery.yml'
# The public report can pause these jobs. It cannot specify a URL, command,
# workflow, repository, checkout or execution frequency.
POLICY = {
    'bikecounts': ('refresh.yml', 48),
    'langleychanges': ('refresh.yml', 22),
    'recallradar': ('seat-check.yml', 72),
    'carecompass': ('pages.yml', 22),
    'schoolcompass': ('pages.yml', 22),
    'gamblingregulatorwatch': ('pages.yml', 48),
    'abusepulse': ('refresh.yml', 144),
    'beachsheet': ('refresh.yml', 72),
    'bidwindow': ('pages.yml', 72),
    'documenttrail': ('pages.yml', 22),
    'waitatlas': ('refresh.yml', 72),
}


def now():
    return dt.datetime.now(wd.UTC).replace(microsecond=0)


def denied_crtc_index(run, out, at):
    # A genuine independent confirmation today supersedes a failed GitHub
    # connection for selection, without erasing the failed run in Admin.
    latest = run.get('latest') or {}
    if latest.get('conclusion') != 'failure' or 'Check the official CRTC report' not in run.get('failed_steps', []):
        return False
    for check in out.get('checks', []):
        if check.get('label') == 'Official CRTC report checked':
            try:
                return wd.timestamp(check['timestamp']).date() < at.date() and (
                    wd.timestamp(check['timestamp']).date() <= wd.timestamp(latest['at']).date())
            except (KeyError, ValueError, TypeError):
                return False
    return False


def allowed(report, at):
    """Return only relevant, active, unresolved sources from a recent inspection."""
    if not dt.timedelta(0) <= at - wd.timestamp(report['checked_at']) <= dt.timedelta(hours=6):
        raise ValueError('Wait for a new admin report')
    result = []
    for name, (workflow, _) in POLICY.items():
        matches = [r for r in report['rows'] if r['repo'] == 'jsdyer/' + name and r['workflow'] == workflow]
        if len(matches) != 1:
            continue
        r = matches[0]
        run = r['execution']
        if run.get('state') != 'active' or (run.get('latest') or {}).get('status') in wd.ACTIVE:
            continue
        out = r['output']
        areas = set(out.get('retained_areas', []))
        stale = [s['label'] for s in out.get('checks', []) if s['status'] == 'stale']
        needed = {
            'bikecounts': 'Vancouver' in areas or any('Burrard' in s for s in stale),
            'langleychanges': any('West Kelowna' in s for s in stale),
            'recallradar': bool(stale),
            'carecompass': bool(areas.intersection({'Yukon', 'Nunavut'})),
            'schoolcompass': 'Alberta schools' in areas,
            'gamblingregulatorwatch': bool(areas.intersection({'Australia', 'Michigan', 'Netherlands'})) or
                any('Curaçao certificate' in item['name'] for item in out.get('sources', [])),
            'abusepulse': bool(stale) or denied_crtc_index(run, out, at),
            'beachsheet': 'Metro Vancouver' in areas,
            'bidwindow': 'Procurement tribunal publications checked' in stale,
            'documenttrail': any(key in ('crtc-intervene', 'crtc-unlocking', 'wireless-code', 'internet-code')
                                 for key in out.get('crtc_blocked', [])),
            'waitatlas': 'Québec' in areas,
        }[name]
        if needed:
            result.append(name)
    return result


class AdapterFailure(ValueError):
    def __init__(self, reason):
        super().__init__('No usable evidence')
        self.reason = reason


def diagnosis(error):
    # Keep the sender independent of all source adapter modules.
    from adapter import FAILURES, REASONS, failure_code
    if isinstance(error, AdapterFailure):
        return error.reason if error.reason in REASONS else 'adapter_error'
    if isinstance(error, subprocess.TimeoutExpired):
        return 'adapter_timeout'
    return FAILURES[failure_code(error)]


def encode(name, evidence, checked_at):
    if name not in POLICY or type(evidence) is not dict or not evidence:
        raise ValueError('No evidence')
    body = json.dumps(dict(v=1, repo='jsdyer/' + name, checked_at=checked_at, evidence=evidence),
                      allow_nan=False, separators=(',', ':')).encode()
    if len(body) > 2_000_000:
        raise AdapterFailure('receipt_too_large')
    packed = base64.b64encode(gzip.compress(body, mtime=0)).decode()
    if len(packed) > 60_000:
        raise AdapterFailure('receipt_too_large')
    return packed


def check_one(name):
    from adapter import FAILURES
    if name not in POLICY:
        raise ValueError('Unknown source')
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / 'evidence.json'
        job = subprocess.run([sys.executable, '-I', '-B', str(HERE/'adapter.py'), name, str(path)],
                             cwd=tmp, env={'PATH': '/usr/bin:/bin', 'TZ': 'UTC', 'HOME': tmp,
                                  **{k: os.environ[k] for k in ('https_proxy','HTTPS_PROXY','SSL_CERT_FILE') if k in os.environ}},
                             stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=220)
        if job.returncode:
            raise AdapterFailure('adapter_terminated' if job.returncode < 0 else
                                 FAILURES.get(job.returncode, 'adapter_error'))
        if not path.is_file():
            raise AdapterFailure('adapter_error')
        if path.stat().st_size > 2_000_000:
            raise AdapterFailure('receipt_too_large')
        return json.loads(path.read_text())


def probe(selected=()):
    # Deliberately no GitHub access, writeback, queue or credential lookup.
    if set(selected).difference(POLICY):
        raise ValueError('Unknown source')
    for name in POLICY:
        if selected and name not in selected:
            continue
        start = time.monotonic()
        try:
            pack = encode(name, check_one(name), wd.stamp(now()))
            print(name, 'evidence ready for validation', len(pack), 'bytes', flush=True)
        except (OSError, ValueError, subprocess.TimeoutExpired) as error:
            print(name, diagnosis(error), 'after', round(time.monotonic() - start, 2), 's', flush=True)


def collect(state_dir):
    from adapter import REASONS
    out = state_dir / 'queue.json'
    wd.atomic_json(out, {})
    http = wd.HTTP(timeout=30)
    report = http.request('GET', REPORT, public=True)
    started = now()
    names = allowed(report, started)
    path = state_dir / 'checks.json'
    state = json.loads(path.read_text()) if path.exists() else {}
    queued, attempted = {}, []
    for name in names:
        at = now()
        if name in state and at - wd.timestamp(state[name]['attempted']) < dt.timedelta(hours=POLICY[name][1]):
            continue
        attempted.append(name)
        stamp = wd.stamp(at)
        state[name] = {'attempted': stamp, 'result': 'incomplete'}
        wd.atomic_json(path, state)
        start = time.monotonic()
        try:
            pack = encode(name, check_one(name), stamp)
            queued[name] = {'checked_at': stamp, 'receipt': pack}
            state[name]['result'] = 'collected'
        except (OSError, ValueError, subprocess.TimeoutExpired) as error:
            state[name]['result'] = 'unavailable_or_changed'
            state[name]['reason'] = diagnosis(error)
        state[name]['elapsed_ms'] = round((time.monotonic() - start) * 1000)
        wd.atomic_json(path, state)
        wd.log_progress('source_check', repo=name, result=state[name]['result'],
                        reason=state[name].get('reason'), elapsed_ms=state[name]['elapsed_ms'])
    wd.atomic_json(out, queued)
    # Retain just the last completed pass, separate from the receipt queue.
    rows = {}
    for name, (_, hours) in POLICY.items():
        latest = state.get(name, {})
        row = {'gate': 'attempted' if name in attempted else 'cooldown' if name in names else 'not_selected'}
        if latest:
            row.update(attempted=latest['attempted'], result=latest['result'],
                       retry_after=wd.stamp(wd.timestamp(latest['attempted']) + dt.timedelta(hours=hours)))
            if isinstance(latest.get('reason'), str) and latest['reason'] in REASONS:
                row['reason'] = latest['reason']
            if type(latest.get('elapsed_ms')) is int:
                row['elapsed_ms'] = latest['elapsed_ms']
        rows[name] = row
    wd.atomic_json(state_dir/'pass.json', {'started': wd.stamp(started), 'finished': wd.stamp(now()),
                                           'report_at': report['checked_at'], 'rows': rows})
    wd.log_progress('source_pass', eligible=len(names), attempted=len(attempted),
                    cooldown=len(names)-len(attempted), collected=len(queued),
                    failed=len(attempted)-len(queued))


def dispatch(name, item, http, at):
    if name not in POLICY or not dt.timedelta(0) <= at - wd.timestamp(item['checked_at']) <= dt.timedelta(minutes=55):
        raise ValueError('Unknown or old receipt')
    receipt = item['receipt']
    if not isinstance(receipt, str) or len(receipt) > 60_000:
        raise ValueError('Oversized receipt')
    base64.b64decode(receipt, validate=True)
    base = '/repos/jsdyer/' + name + '/actions/workflows/'
    for workflow in (POLICY[name][0], RECEIVER):
        path = base + workflow
        if http.request('GET', path).get('state') != 'active':
            return 'disabled'
        runs = http.request('GET', path + '/runs?branch=main&per_page=10')['workflow_runs']
        if any(r['status'] in wd.ACTIVE for r in runs):
            return 'busy'
    http.request('POST', base + RECEIVER + '/dispatches', {'ref': 'main', 'inputs': {'receipt': receipt}})
    return 'requested'


# Versioned order is part of the GitHub history format. Never publish arbitrary
# strings, source contents, timings, local filenames, or receipt fields here.
PASS_ORDER = ('abusepulse', 'beachsheet', 'bidwindow', 'bikecounts', 'carecompass',
              'documenttrail', 'gamblingregulatorwatch', 'langleychanges',
              'recallradar', 'schoolcompass', 'waitatlas')
PASS_ROUTE = '/repos/jsdyer/jsdyer.github.io/actions/workflows/source-pass.yml/dispatches'


def outcome_code(row, dispatch):
    gate = row.get('gate')
    if gate == 'not_selected':
        return 'skip'
    if gate == 'cooldown':
        return 'wait'
    if gate != 'attempted':
        return 'unknown'
    if row.get('result') == 'collected':
        if not row.get('attempted') or dispatch.get('checked_at') != row['attempted']:
            return 'unsent'
        return {'requested':'sent', 'busy':'busy', 'disabled':'disabled'}.get(dispatch.get('status'), 'unsent')
    cause = row.get('reason')
    if cause in ('http_401', 'http_403', 'http_451'):
        return 'denied'
    if cause == 'http_429':
        return 'limited'
    if cause in ('source_timeout', 'adapter_timeout', 'http_408', 'http_504', 'http_522'):
        return 'timeout'
    if cause in ('validation_failed', 'response_incomplete', 'receipt_too_large'):
        return 'review'
    return 'unavailable'


def pass_summary(snapshot, state):
    rows = snapshot.get('rows')
    if not isinstance(rows, dict) or set(rows) != set(PASS_ORDER):
        raise ValueError('Incomplete source pass')
    return ' '.join(outcome_code(rows[name], state.get(name, {})) for name in PASS_ORDER)


def send(creds, state_dir):
    queue = json.loads((creds/'queue').read_text())
    # The sender receives a read-only copy of the previous service's result.
    # Older installations and diagnostic tests may only supply a queue.
    report_file = creds/'pass'
    snapshot = json.loads(report_file.read_text()) if report_file.is_file() else None
    if not queue:
        wd.log_progress('no_receipts')
        if not snapshot:
            return
    auth = json.loads(wd.secure_read(creds/'auth.json'))
    if auth['method'] != 'app':
        raise ValueError('Requires the existing GitHub App')
    token = wd.installation_token(auth['app_id'], auth['installation_id'], creds/'github-credential', now())
    http = wd.HTTP(token, budget_seconds=280)
    path = state_dir / 'dispatches.json'
    state = json.loads(path.read_text()) if path.exists() else {}
    for name in POLICY:
        if name not in queue:
            continue
        item = queue[name]
        if state.get(name, {}).get('checked_at', '') >= item['checked_at']:
            continue
        state[name] = {'checked_at': item['checked_at'], 'status': 'pending_or_unknown'}
        wd.atomic_json(path, state)
        try:
            status = dispatch(name, item, http, now())
        except wd.SafeError as error:
            status = error.kind
        except (KeyError, TypeError, ValueError):
            status = 'invalid_receipt'
        state[name].update(status=status, recorded_at=wd.stamp(now()))
        wd.atomic_json(path, state)
        wd.log_progress('source_dispatch', repo=name, status=status)
        if status in ('rate_limited', 'authentication_failed', 'pass_time_budget'):
            raise RuntimeError('Dispatch unavailable')
    if snapshot:
        finished = wd.timestamp(snapshot['finished'])
        if not dt.timedelta(0) <= now() - finished <= dt.timedelta(minutes=55):
            raise ValueError('Old pass summary')
        marker = state_dir/'last-summary.json'
        if marker.exists() and wd.timestamp(json.loads(marker.read_text())['finished']) >= finished:
            return
        codes = pass_summary(snapshot, state)
        # Never retry an ambiguous POST or repeat evidence just to log a pass.
        wd.atomic_json(marker, {'finished':wd.stamp(finished), 'status':'pending_or_unknown'})
        http.request('POST', PASS_ROUTE, {'ref':'main', 'inputs':{'results':codes}})
        wd.atomic_json(marker, {'finished':wd.stamp(finished), 'status':'requested'})
        wd.log_progress('source_summary', status='requested')


if __name__ == '__main__':
    try:
        if sys.argv[1:2] == ['probe']:
            probe(sys.argv[2:])
        elif sys.argv[1:] == ['collect']:
            collect(Path(os.environ['STATE_DIRECTORY']))
        elif sys.argv[1:] == ['send']:
            send(Path(os.environ['CREDENTIALS_DIRECTORY']), Path(os.environ['STATE_DIRECTORY']))
        else:
            raise ValueError('Use probe, collect or send')
    except Exception as exc:
        wd.log_progress('source_service_error', kind=type(exc).__name__)
        sys.exit(1)
