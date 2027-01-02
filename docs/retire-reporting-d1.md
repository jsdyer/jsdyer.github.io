# Retire the original reporting D1 database

The [architecture diagram](architecture.md) shows the live layout. The reporting VPS already owns pageviews, timing, bot reviews, delivery receipts and the inbox. The second transfer moves application records and HTTP history. It leaves the original reporting seed and live counters alone. Never re-enable the old mirror or repeat the original cutover.

## Production handoff on January 2, 2027

**Complete.** The original `coolcode-reports` database was deleted on January 2 at 11:46 UTC. Its audit commands require the former source and cannot run against the emergency store. For an existing installation use [VPS operations](../services/reporting-vps/OPERATIONS.md). For a replacement use [restore a complete snapshot](../services/reporting-vps/UPGRADE.md#restore-a-complete-snapshot-on-an-empty-vps). The one-time procedure below documents how the handoff worked.

- The reporting seed and the VPS each contained 4,353 old limiter records when the January 2 D1 source had none. The 00:13 UTC spike of 4,441 writes is consistent with that cleanup. [D1 counts deletions and index changes](https://developers.cloudflare.com/d1/platform/pricing/). Other writes included HTTP summaries, unusual-request counts and application state. A row-write count cannot identify a number of visits.
- At 11:20 UTC the VPS held 4,142 pageviews for January 2. The original D1 source held zero for that date. The last old edge tick was 11:22:28. The frozen copy covered 1,133 rows in 52 tables. Preparation read 3,088 D1 rows and the independent audit read 1,677. Neither wrote to D1. The 54-table destination also provisions empty event limit and emergency admission tables. The active emergency admission ledger lives on the separate outage database.
- Visitor, Edge History and the RobotWatch collector switched to VPS mode at 11:29 UTC. At 11:30 the original bindings were removed. The two API hosts, six published edge feeds, direct counter and poll all responded successfully. The outage snapshot advanced to 11:30 UTC. A check of all 12 Workers found no remaining old database bindings.
- After activation, `operations.sqlite-wal` can hold committed data. A second attempt to prepare the import stopped safely when it encountered SQLite sidecars. Leave both the WAL and shared memory files in place. Use a verified online snapshot for recovery.

### Final verification

- The live check at 11:39 UTC reported 64,081 raw views, matching the pageview sum. The three SQLite checks passed with no pending deliveries locally or on Cloudflare. The HTTP collector advanced to 11:38:51 and its summary covered through 11:30. The latest Worker sample ended at 11:32.
- The verified local snapshot included the three databases. A separate online operations backup passed its checksum and integrity check. The final comparisons read 73,242 rows for history and 1,677 for operations, with zero writes. These were one-time reads. The optional [off-host backup](../services/remote-backup/README.md) was tested with synthetic records. The production checks establish local recovery copies only.
- The scheduled emergency counter advanced again at 11:45 UTC. After removal, the fallback still returned that snapshot with 64,139 raw views and 3,076 reviewed opens. Both API hostnames, the poll, the direct counter, emergency preflight and six public HTTP feeds passed. Anonymous VPS Admin requests returned HTTP 401.
- Cloudflare now holds `coolcode-outage`, `coolcode-robotwatch`, `coolcode-provider-health` and `coolcode-beacons`. A historical usage figure can still include the earlier part of January 2. Counter updates every 15 minutes and any emergency retries use `coolcode-outage`.

### Coverage of the final checks

The source inventory had 118 tables. The original reporting audit covers 64 history tables. The operations audit checks 52 other tables against their frozen contents, including mutable snapshots omitted from the first audit. The two remaining tables were Cloudflare’s internal `_cf_KV` and the empty, obsolete five-minute `event_limits` table. The old database had no emergency queue or admissions table. Check that conclusion against the source if applying this runbook to a different deployment.

An isolated one-minute outage test exercised the independent emergency store with the old database absent. It queued 1,000 deliveries, simulated lost acknowledgements and a receiver restart, and finished with 1,000 applied receipts, 1,000 test views and an empty queue. This tested recovery on synthetic traffic. The live VPS stayed online during the drill.

## Prepare without interrupting visitors

1. Check the live deployment and the identity of each binding. Preserve every existing secret, schedule, domain and Durable Object. The owner supplies the existing signed Visitor connection to Edge and the separate read-only connection to RobotWatch. Keep all keys and archives private.
2. Create the separate `coolcode-outage` D1 store. Copy the two latest public counter rows with their original timestamps. Check pending deliveries and today's admission ledger in the original store. Resolve any pending deliveries before rebinding, preserving IDs. If a ledger exists, carry forward the day's spent allowance. Bind Visitor `OUTAGE` and Preview `COUNTS` to the new store and point Admin metrics at its UUID. Verify the preview total and recheck the old queue for late arrivals.
3. Deploy compatible Visitor, Edge and RobotWatch collector code with the original operations bindings still active. Follow [the live upgrade instructions](../services/reporting-vps/OPERATIONS.md#existing-live-host) on the VPS. Use the same reviewed revision for the server and migration tools. In a root shell run the checks below. Keep the old read-only D1 configuration until both audits pass.

```bash
cd /opt/coolcode-reporting
python3 -I maintenance.py live
python3 -I outbox_status.py --legacy
python3 -I outbox_status.py
python3 -I retire.py check
```

Inspect unexpected or absent tables before continuing. Confirm room for the baseline, live copy and backup. Keep the reports seed and the first handoff audit.

## Move the writers together

Set `STORAGE_MODE=paused` on Edge History and Visitor. Verify both deployments and let in-flight requests finish. Static pages, direct reporting and emergency admission continue. Admin, voting and tools that need operational storage may temporarily return HTTP 503. Scheduled drains resume after activation.

```bash
cd /opt/coolcode-reporting
python3 -I retire.py prepare && python3 -I retire.py audit
```

The first pass copies reviewed tables into a private baseline. The second checks every key and value. The audit compares the baseline to the source again. Resolve any discrepancy before enabling the new store. Use `retire.py refresh` only for a late write while both writers remain paused and the installation is pristine and unopened. Then repeat the audit. Before first use, both writers can return to `d1` to end a failed maintenance window. A new freeze and fresh verification are then required.

After a successful audit set Visitor, Edge History and RobotWatch collector to `STORAGE_MODE=vps`. Check a poll, Admin, both API hosts and the public counter. Verify a new HTTP archive tick and a completed UTC day through the collector. From the first live VPS write onward, repair forward. Switching back to the stale copy would split the records.

## Verify and remove the old database

Remove the original Visitor `DB`, Edge History `ARCHIVE` and RobotWatch collector `REPORTS` bindings. Keep RobotWatch's own `ARCHIVE`. Check every deployed Worker and scheduled job for references to the retired ID. Observe the next scheduled retry and counter refresh. Run the following in a root shell.

```bash
(
  set -euo pipefail
  umask 077
  cd /opt/coolcode-reporting
  python3 -I maintenance.py live
  python3 -I cutover.py audit
  python3 -I retire.py audit
  python3 -I db_status.py --check
  python3 -I outbox_status.py
  snapshot=$(docker exec coolcode-reporting node server.mjs backup)
  python3 -I maintenance.py archive "$snapshot"
  python3 -I retire.py backup --daily
  python3 -I retire.py verify
)
```

Verify the snapshot contains all three databases and the operations receipt. Preserve the original seed, frozen baseline and a current encrypted backup off-host. Review [restore steps](../services/reporting-vps/UPGRADE.md) before deletion. The baseline includes sensitive data such as session records and private issue descriptions. The backup command never prunes previous copies.

Only remove `coolcode-reports` after confirming the exact account, name and UUID, historical coverage, no remaining consumers, empty old queue and verified recovery copies. No migration script deletes D1. Retire obsolete mirror credentials separately, checking whether the outage status command still uses them. The other D1 services continue independently. The old D1 audit commands require the original database and stop working after removal.
