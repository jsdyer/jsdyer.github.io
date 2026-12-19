"""Replay the committed public observer history for a one-time baseline. No network."""
import json
import subprocess
import sys
from datetime import datetime
from verification import ROOT, assess


def replay(ref):
    def git(*args):
        return subprocess.check_output(['git', *args], cwd=ROOT)
    commits = git('log', '--format=%H', '--reverse', ref, '--', 'collector-outcomes.json').decode().splitlines()
    prior, total = {}, 0
    for oid in commits:
        report = json.loads(git('show', oid + ':collector-outcomes.json'))
        ids = {i for r in report['rows'] for i in r.get('tool_ids', [])}
        ids.update(t['id'] for t in report.get('integrity', {}).get('tools', []))
        tools = [{'id':slug} for slug in sorted(ids)]
        now = datetime.fromisoformat(report['checked_at'])
        prior = assess(tools, report, now, {}, {}, {}, prior)
        total += 1
    # Carry only issues still observed, never inferred recoveries. Do not re-use
    # historical links, HTTP bodies, issue text, or counts as new readings.
    return dict(revision=commits[-1], reports=total, checked_at=prior['checked_at'],
                open=[{k:v for k,v in r.items() if k not in ('tier','detail')}
                      for r in prior['open'] if not r.get('unconfirmed')])


if __name__ == '__main__':
    print(json.dumps(replay(sys.argv[1]), indent=2, ensure_ascii=False))
