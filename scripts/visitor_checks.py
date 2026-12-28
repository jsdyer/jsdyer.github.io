"""Run public, read-only browser cases independently of the hourly data checks."""
from datetime import datetime, timedelta
from pathlib import Path
import hashlib
import json
import os
import shutil
import signal
import subprocess
import sys
import tempfile

from replay_litmus import CASES, PASSED, RESULTS, WIDTHS, case_routes

ROOT = Path(__file__).resolve().parents[1]
# The hosted job allows 15 minutes, including dependency setup and report upload.
# Let the runner close Chromium normally before resorting to a process group kill.
SCREEN_BUDGET = 480
HARD_LIMIT = 540


def complete(screens):
    return (isinstance(screens, dict) and set(screens) == {str(w) for w in WIDTHS}
            and all(isinstance(value, str) and value in RESULTS for value in screens.values()))


def suite_version():
    """Refresh both screens if a check, its inputs, or a target route changes."""
    routes = case_routes(ROOT)
    inputs = {slug: routes.get(slug) for slug in CASES}
    version = hashlib.sha256(json.dumps(inputs, sort_keys=True).encode())
    for path in ('scripts/replay_litmus.py', 'scripts/visitor_checks.py',
                 'scripts/measurement.py', 'tests/browser-requirements.txt',
                 'assets/tool-layout.css', 'assets/tool-finder.css'):
        version.update(b'\0' + (ROOT / path).read_bytes())
    return version.hexdigest()


def reusable(previous, now):
    """Keep the original check time between runs. A changed case list is due now."""
    try:
        if (previous['version'] != 1 or previous['expected'] != len(CASES)
                or previous.get('suite_version') != suite_version()):
            return False
        rows = previous['cases']
        if set(rows) != set(CASES):
            return False
        failed = False
        for slug, test in CASES.items():
            row = rows[slug]
            if row['task'] != test.__doc__ or not complete(row['screens']):
                return False
            failed |= any(value not in PASSED for value in row['screens'].values())
        age = now - datetime.fromisoformat(previous['checked_at'].replace('Z', '+00:00'))
        return timedelta(0) <= age < timedelta(hours=4 if failed else 24)
    except (AttributeError, KeyError, TypeError, ValueError, OverflowError):
        return False


def command(args, directory, env, timeout):
    # Terminate the driver and its browsers too if an entire check stalls.
    with subprocess.Popen(args, cwd=directory, env=env, start_new_session=True) as child:
        try:
            return child.wait(timeout=timeout)
        except subprocess.TimeoutExpired:
            try:
                os.killpg(child.pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
            raise


def case_order(previous):
    """Give unfinished tools the next opportunity without trusting saved command arguments."""
    rows = previous.get('cases') if isinstance(previous, dict) else None
    if not isinstance(rows, dict):
        return list(CASES)
    def tested(slug):
        item = rows.get(slug)
        pair = item.get('screens') if isinstance(item, dict) else None
        return complete(pair) and 'unavailable' not in pair.values()
    return sorted(CASES, key=tested)


def browser_results(previous=None):
    """Hosted runner only. Keep the VPS environment and its dependencies unchanged."""
    chrome = shutil.which('google-chrome') or shutil.which('chromium')
    if not chrome:
        raise OSError('No browser installed')
    with tempfile.TemporaryDirectory(prefix='public-journeys-', ignore_cleanup_errors=True) as temp:
        # Neither the browser nor its installer inherits Actions credentials, the
        # checkout environment, saved browser data or access to an admin login.
        # A killed browser may still be removing its profile during cleanup.
        # Keep the verified checkpoint outside its scratch area. Cleanup errors
        # should never replace this run's completed results with unavailable.
        scratch = Path(temp) / 'browser'
        scratch.mkdir()
        env = {'PATH': os.environ['PATH'], 'HOME': temp, 'TMPDIR': str(scratch), 'LANG': 'C.UTF-8'}
        packages = Path(temp) / 'packages'
        install = [sys.executable, '-I', '-m', 'pip', '--isolated', '--disable-pip-version-check',
                   'install', '--quiet', '--only-binary=:all:', '--target', str(packages),
                   '-r', str(ROOT / 'tests/browser-requirements.txt')]
        if command(install, temp, env.copy(), 90):
            raise OSError('Browser dependency unavailable')
        env.update(PYTHONPATH=str(packages), CHROMIUM_PATH=chrome, PYTHONNOUSERSITE='1')
        output = Path(temp) / 'results.json'
        selection = [value for slug in case_order(previous) for value in ('--tool', slug)]
        try:
            code = command([sys.executable, str(ROOT / 'scripts/replay_litmus.py'),
                            *selection, '--budget', str(SCREEN_BUDGET), '--report', str(output)],
                           temp, env, HARD_LIMIT)
        except subprocess.TimeoutExpired:
            # The file belongs to this run's private temporary directory. Trust
            # only a complete, bounded checkpoint with an interrupted screen.
            print('::warning::Browser time limit reached. Unfinished checks are unavailable.')
            code = None
        if code not in (0, 1, None) or output.stat().st_size > 65536:
            raise ValueError('Invalid browser results')
        results = json.loads(output.read_text(encoding='utf-8'))
        if not isinstance(results, dict) or set(results) != set(CASES) or not all(map(complete, results.values())):
            raise ValueError('Incomplete browser results')
        states = {v for pair in results.values() for v in pair.values()}
        if code is None:
            if 'unavailable' not in states:
                raise ValueError('Missing interruption status')
        elif bool(code) != bool(states - PASSED):
            raise ValueError('Conflicting browser status')
        return results


def observe(previous, now, fresh=False):
    if not fresh and reusable(previous, now):
        return previous
    try:
        screens = browser_results(previous)
    except (OSError, subprocess.SubprocessError, ValueError, RecursionError) as exc:
        # A runner failure must not erase the data report or turn into a pass.
        print('::warning::Visitor checks unavailable (' + type(exc).__name__ + ')')
        screens = {k: {str(w): 'unavailable' for w in WIDTHS} for k in CASES}
    cases = {slug: {'task': test.__doc__, 'screens': screens[slug]} for slug, test in CASES.items()}
    return {'version': 1, 'checked_at': now.isoformat(), 'expected': len(cases), 'cases': cases,
            'suite_version': suite_version()}


def summary(report):
    bad = [k for k, v in report['cases'].items() if any(r not in PASSED for r in v['screens'].values())]
    if bad:
        print('::warning::Review visitor checks for ' + ', '.join(bad))
    if path := os.getenv('GITHUB_STEP_SUMMARY'):
        with open(path, 'a', encoding='utf-8') as out:
            print('\n## Visitor checks\n', file=out)
            print(f"{len(report['cases'])} tools · {len(bad)} to review · {report['checked_at']}", file=out)
            print('\n[Check phone and desktop results in Admin](https://coolcode.ca/admin/#integrity)', file=out)
