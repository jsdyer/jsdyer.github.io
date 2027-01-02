# Retire the original reporting D1 database

The [architecture diagram](architecture.md) shows the target layout. The reporting VPS already owns pageviews, timing, bot reviews, delivery receipts and the inbox. The second transfer moves application records and HTTP history. It leaves the original reporting seed and live counters alone. Never re-enable the old mirror or repeat the original cutover.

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
