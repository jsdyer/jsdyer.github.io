"""Run public, read-only browser cases independently of the hourly data checks."""
from datetime import datetime, timedelta
from pathlib import Path
import json
import os
import shutil
import signal
import subprocess
import sys
import tempfile

from replay_litmus import CASES, PASSED, RESULTS, WIDTHS

ROOT = Path(__file__).resolve().parents[1]


def complete(screens):
    return (isinstance(screens, dict) and set(screens) == {str(w) for w in WIDTHS}
            and all(isinstance(value, str) and value in RESULTS for value in screens.values()))


def reusable(previous, now):
    """Keep the original check time between runs. A changed case list is due now."""
    try:
        if previous['version'] != 1 or previous['expected'] != len(CASES):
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


def browser_results():
    """Hosted runner only. Keep the VPS environment and its dependencies unchanged."""
    chrome = shutil.which('google-chrome') or shutil.which('chromium')
    if not chrome:
        raise OSError('No browser installed')
    with tempfile.TemporaryDirectory(prefix='public-journeys-') as temp:
        # Neither the browser nor its installer inherits Actions credentials, the
        # checkout environment, saved browser data or access to an admin login.
        env = {'PATH': os.environ['PATH'], 'HOME': temp, 'TMPDIR': temp, 'LANG': 'C.UTF-8'}
        packages = Path(temp) / 'packages'
        install = [sys.executable, '-I', '-m', 'pip', '--isolated', '--disable-pip-version-check',
                   'install', '--quiet', '--only-binary=:all:', '--target', str(packages),
                   '-r', str(ROOT / 'tests/browser-requirements.txt')]
        if command(install, temp, env.copy(), 90):
            raise OSError('Browser dependency unavailable')
        env.update(PYTHONPATH=str(packages), CHROMIUM_PATH=chrome, PYTHONNOUSERSITE='1')
        output = Path(temp) / 'results.json'
        code = command([sys.executable, str(ROOT / 'scripts/replay_litmus.py'),
                        '--report', str(output)], temp, env, 420)
        if code not in (0, 1) or output.stat().st_size > 65536:
            raise ValueError('Invalid browser results')
        results = json.loads(output.read_text(encoding='utf-8'))
        if not isinstance(results, dict) or set(results) != set(CASES) or not all(map(complete, results.values())):
            raise ValueError('Incomplete browser results')
        if bool(code) != any(v not in PASSED for states in results.values() for v in states.values()):
            raise ValueError('Conflicting browser status')
        return results


def observe(previous, now, fresh=False):
    if not fresh and reusable(previous, now):
        return previous
    try:
        screens = browser_results()
    except (OSError, subprocess.SubprocessError, ValueError, RecursionError) as exc:
        # A runner failure must not erase the data report or turn into a pass.
        print('::warning::Visitor checks unavailable (' + type(exc).__name__ + ')')
        screens = {k: {str(w): 'unavailable' for w in WIDTHS} for k in CASES}
    cases = {slug: {'task': test.__doc__, 'screens': screens[slug]} for slug, test in CASES.items()}
    return {'version': 1, 'checked_at': now.isoformat(), 'expected': len(cases), 'cases': cases}


def summary(report):
    bad = [k for k, v in report['cases'].items() if any(r not in PASSED for r in v['screens'].values())]
    if bad:
        print('::warning::Review visitor checks for ' + ', '.join(bad))
    if path := os.getenv('GITHUB_STEP_SUMMARY'):
        with open(path, 'a', encoding='utf-8') as out:
            print('\n## Visitor checks\n', file=out)
            print(f"{len(report['cases'])} tools · {len(bad)} to review · {report['checked_at']}", file=out)
            print('\n[Check phone and desktop results in Admin](https://coolcode.ca/admin/#integrity)', file=out)
