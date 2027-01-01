#!/usr/bin/env python3
"""Print safe aggregate diagnostics. No Cloudflare connection."""
import json
from datetime import datetime, timezone
from pathlib import Path

def summary(data):
    out = [f"Last check {data['at']} UTC  {data['state']}"]
    if data.get('reason'):
        out.append(data['reason'] + ' ' + data.get('table', ''))
    out.append(f"Mirror D1 reads this UTC day {data['mirrorReads']:,} / {data['dailyMirrorBudget']:,}   Writes 0")
    s = data['sync']
    out.append(f"Tables synced {s['tables']}   Pending {len(s['pending'])}   Missing {len(s['missing'])}   Gaps {s['gaps']}")
    if s['through']:
        out.append('Core minutes before ' + datetime.fromtimestamp(s['through']*60,timezone.utc).isoformat())
    b=data['baseline']
    out.append('Historical totals  ' + b['status'])
    if 'before' in b:
        out.append(f"Before {b['before']} UTC   Raw, screened, eligible   SQLite {b['local']}  D1 {b['d1']}")
    c = data['comparison']
    out.append(f"{c['day']} UTC  {c['status']}  {c['reason']}   Matched days in a row {c['matchedDays']}")
    if 'today' in c:
        x=c['today']
        out.append(f"Provisional UTC day  Raw {x['raw']}  Eligible {x['eligible']}  Kept {x['kept']}")
    return '\n'.join(out)

if __name__=='__main__':
    p=Path('/var/lib/coolcode-analytics/status.json')
    if not p.is_file():
        print('No completed report yet. The first sync runs in the background and can take several minutes.')
        print('Check systemctl status coolcode-analytics.service. If activating, let it finish and check again.')
    else:
        print(summary(json.loads(p.read_text())))
