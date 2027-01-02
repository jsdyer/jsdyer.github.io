#!/usr/bin/env python3
"""Check the Cloudflare outage queue once, only when needed.

Run sudo python3 -I /opt/coolcode-reporting/outbox_status.py
Append --json for machine-readable aggregates. This uses the existing mirror
D1 Read credential and costs D1 reads. Do not run it under watch. It neither
starts the mirror nor retries deliveries. After the Worker has had a scheduled
retry, check for zero pending here and in the separate local db_status.py.
Today's admissions include deliveries already removed from this queue.
"""
import argparse
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import sys

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
import seed


def collect(request, now, isolated=False):
    query = seed.Reader(request)
    day = now.date().isoformat()
    # These tables are created on demand. Verify the reporting schema before
    # interpreting a missing queue as unused. Never request IDs or ciphertext.
    [tables] = query("""SELECT count(*) FILTER (WHERE name='counts') AS reporting,
        count(*) FILTER (WHERE name IN ('public_page_totals','counter_snapshot')) AS snapshots,
        count(*) FILTER (WHERE name='vps_event_outbox') AS outbox,
        count(*) FILTER (WHERE name='vps_outage_days') AS budget
        FROM sqlite_master WHERE type='table'""")
    identity = (tables['reporting'] == 0 and tables['snapshots'] == 2) if isolated else tables['reporting'] == 1
    seed.ensure(identity and tables['outbox'] in (0, 1)
                and tables['budget'] in (0, 1) and tables['budget'] <= tables['outbox'],
                'Check the D1 reporting database and outage tables.')
    pending, age, admissions = 0, None, 0
    if tables['outbox']:
        # One snapshot for the queue and today's budget. Older deployments
        # can have encrypted work awaiting delivery without a daily ledger.
        sql = """SELECT count(*) AS pending,
            (SELECT min(created) FROM vps_event_outbox) AS oldest"""
        if tables['budget']:
            sql += ', coalesce((SELECT admissions FROM vps_outage_days WHERE day=?),0) AS admissions'
        [row] = query(sql + ' FROM vps_event_outbox', [day] if tables['budget'] else [])
        pending, oldest = row['pending'], row['oldest']
        admissions = row['admissions'] if tables['budget'] else None
        seed.ensure(type(pending) is int and pending >= 0 and
                    (not tables['budget'] or (type(admissions) is int and admissions >= 0)) and
                    ((pending == 0 and oldest is None) or (pending > 0 and type(oldest) is int and oldest > 0)),
                    'Invalid queue metrics.')
        if pending:
            age = max(0, (int(now.timestamp()*1000) - oldest)//1000)
    return dict(utc=now.isoformat(timespec='seconds'), queueExists=bool(tables['outbox']),
                pending=pending, oldestSeconds=age, admissionsToday=admissions, rowsRead=query.reads)


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('--json', action='store_true')
    parser.add_argument('--legacy', action='store_true', help='Inspect the original reporting database before retirement')
    args = parser.parse_args()
    seed.ensure(os.geteuid() == 0, 'Run as root with the installed D1 Read credential.')
    seed.private(seed.CONFIG)
    config = json.loads(seed.CONFIG.read_text())
    if not args.legacy:
        config['database'] = 'd6413950-af48-46f6-b528-a6807a313eb0'
    request = seed.mirror.reader(config)
    data = collect(request, datetime.now(timezone.utc), not args.legacy)
    if args.json:
        print(json.dumps(data))
        return
    print('Cloudflare outage queue', data['utc'])
    if not data['queueExists']:
        print('No queue table. Normally this means nothing has ever been queued.')
    print('Pending', data['pending'], '  Oldest age', 'none' if data['oldestSeconds'] is None
          else f"{data['oldestSeconds']}s", '  Admissions today UTC',
          data['admissionsToday'] if data['admissionsToday'] is not None else 'unavailable on older queue')
    print('D1 rows read', data['rowsRead'], '  Writes 0')


if __name__ == '__main__':
    try:
        main()
    except seed.Refused as error:
        sys.exit(str(error))
    except Exception:
        sys.exit('Outage queue unknown. Check the mirror D1 Read credential and Cloudflare connectivity.')
