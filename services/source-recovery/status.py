"""Local status only. Never open credentials, receipts, journals or the network."""
import datetime as dt
import json
import os
from pathlib import Path
import stat
import subprocess
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from adapter import REASONS

ROOT = Path('/var/lib')
UTC = dt.timezone.utc
NAMES = ('bikecounts', 'langleychanges', 'recallradar', 'carecompass', 'schoolcompass',
         'gamblingregulatorwatch', 'abusepulse', 'beachsheet', 'bidwindow', 'documenttrail', 'waitatlas')
GATES = ('attempted', 'not_selected', 'cooldown')
RESULTS = ('collected', 'unavailable_or_changed', 'incomplete')
STATES = ('requested', 'busy', 'disabled', 'pending_or_unknown', 'rate_limited', 'authentication_failed',
          'permission_denied', 'invalid_receipt', 'network_error', 'http_error', 'pass_time_budget',
          'response_too_large', 'invalid_json')


def read(path):
    try:
        fd = os.open(path, os.O_RDONLY | os.O_NONBLOCK | os.O_NOFOLLOW)
        with os.fdopen(fd, 'rb') as file:
            if not stat.S_ISREG(os.fstat(fd).st_mode):
                return {}
            data = file.read(65537)
            if len(data) <= 65536:
                obj = json.loads(data)
                if isinstance(obj, dict):
                    return obj
    except (OSError, ValueError, RecursionError):
        pass
    return {}


def instant(value):
    try:
        at = dt.datetime.fromisoformat(value.replace('Z', '+00:00'))
        if at.tzinfo:
            return at.astimezone(UTC)
    except (AttributeError, TypeError, ValueError, OverflowError):
        pass
    return None


def stamp(value):
    at = instant(value)
    return at.strftime('%Y-%m-%d %H:%M:%SZ') if at else 'unknown'


def show(unit):
    props = 'LoadState,ActiveState,UnitFileState,NextElapseUSecRealtime,Result,ExecMainStartTimestamp,ExecMainExitTimestamp'
    try:
        result = subprocess.run(['/usr/bin/systemctl', 'show', '--no-pager', '--property='+props, unit],
                                capture_output=True, text=True, timeout=8,
                                env={'LC_ALL':'C', 'TZ':'UTC', 'PATH':'/usr/bin:/bin'})
        if result.returncode == 0:
            return dict(line.split('=', 1) for line in result.stdout.splitlines() if '=' in line)
    except (OSError, subprocess.TimeoutExpired, ValueError):
        pass
    return {}


def report(root, now, inspect=show):
    print("Collector ·", len(NAMES), "projects · public summary v1")
    trouble = False
    for name in ('coolcode-watchdog', 'coolcode-source-checks', 'coolcode-source-send'):
        if name != 'coolcode-source-send':
            row = inspect(name+'.timer')
            active, enabled = row.get('ActiveState'), row.get('UnitFileState')
            trouble |= active != 'active' or enabled not in ('enabled','enabled-runtime')
            print(name+'.timer', active or 'unknown', enabled or 'unknown',
                  '· next', row.get('NextElapseUSecRealtime') or 'unknown')
        row = inspect(name+'.service')
        active = row.get('ActiveState')
        trouble |= row.get('LoadState') != 'loaded' or active == 'failed'
        running = active in ('activating', 'active', 'deactivating')
        when = row.get('ExecMainStartTimestamp' if running else 'ExecMainExitTimestamp')
        result = row.get('Result') if when and not running else None
        print(name+'.service', active or 'unknown', '· started' if running else '· last exit',
              when or 'no record', result or '')
    last = read(root/'coolcode-source-checks'/'pass.json')
    rows = last.get('rows')
    finished = instant(last.get('finished'))
    if not finished or not isinstance(rows, dict):
        print('No completed source pass recorded yet. Check again after the first run.')
        return 1 if trouble else 0
    print('Last completed source pass', stamp(last['finished']), '· monitor report', stamp(last.get('report_at')))
    known = [rows[n] for n in NAMES if isinstance(rows.get(n), dict)]
    attempted = [row for row in known if row.get('gate') == 'attempted']
    cooldown = sum(row.get('gate') == 'cooldown' for row in known)
    collected = sum(row.get('result') == 'collected' for row in attempted)
    failed = sum(row.get('result') == 'unavailable_or_changed' for row in attempted)
    print('This pass ·', len(attempted), 'attempted ·', collected, 'collected ·',
          failed, 'failed ·', cooldown, 'in cooldown')
    if now - finished > dt.timedelta(hours=14):
        trouble = True
        print('Last pass is over 14 hours old. Inspect the source-checks journal.')
    summary = read(root/'coolcode-source-send'/'last-summary.json')
    if instant(summary.get('finished')) == finished and summary.get('status') in ('requested', 'pending_or_unknown'):
        print('Public summary ·', summary['status'])
    else:
        print('No public summary recorded yet for this pass.')
    sent = read(root/'coolcode-source-send'/'dispatches.json')
    for name in NAMES:
        row = rows.get(name)
        if not isinstance(row, dict):
            continue
        gate = row.get('gate')
        parts = [name, gate if gate in GATES else 'unknown']
        if row.get('result') in RESULTS:
            parts.append('last '+row['result']+' '+stamp(row.get('attempted')))
            if row['result'] == 'unavailable_or_changed':
                reason = row.get('reason')
                parts.append(reason if isinstance(reason, str) and reason in REASONS else 'cause not recorded')
            ms = row.get('elapsed_ms')
            if type(ms) is int and 0 <= ms <= 1_860_000:
                parts.append(f'{ms / 1000:.2f} s')
        if (instant(row.get('retry_after')) or now) > now:
            parts.append('retry after '+stamp(row['retry_after']))
        item = sent.get(name)
        current = False
        if isinstance(item, dict) and item.get('status') in STATES:
            current = item.get('checked_at') == row.get('attempted')
            parts.append(('dispatch ' if current else 'previous dispatch ')+item['status']+' '+
                         stamp(item.get('recorded_at', item.get('checked_at'))))
            if current and item['status'] not in ('requested', 'busy', 'disabled', 'pending_or_unknown'):
                trouble = True
        if not current and row.get('result') == 'collected':
            parts.append('no dispatch recorded yet')
        print(' · '.join(parts))
    print('requested means GitHub accepted the dispatch. Check the receiver run and Tool outcomes for publication.')
    return int(trouble)


if __name__ == '__main__':
    if os.geteuid() != 0:
        print('Run with sudo for access to the local summaries.')
        sys.exit(1)
    sys.exit(report(ROOT, dt.datetime.now(UTC)))
