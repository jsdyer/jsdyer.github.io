# CoolCode traffic on the VPS

**Historical setup.** Production switched to VPS reporting on January 1 and to VPS applications and HTTP history on January 2, 2027. Keep the old mirror timer disabled. For a replacement host use the [complete SQLite backup](../reporting-vps/UPGRADE.md) and [current service map](../../docs/architecture.md). The emergency database has no reporting history and cannot serve as a source for this mirror.

This service is a read-only D1 replica and an independent SQLite calculation of the public counters. The original procedure below assumes that D1 receives browser events and serves Admin and public totals. The replica cannot switch production traffic, write to Cloudflare, open a port or install a public database browser. No changes to the source checker, watchdog, web server or firewall are needed.

**Start here** · [Fresh AlmaLinux setup](#check-the-first-runs) · [Already installed](#check-a-running-installation) · [Switch checklist](#before-a-production-switch) · [Full backup](#optional-encrypted-full-export) · [Move hosts](#move-an-existing-mirror)

## Install on the Hetzner host

Use local disk, Python 3.9+ with SQLite 3.24+, and systemd 249+. Create a dedicated Cloudflare API token with **Account → D1 → Read**, restricted to the reporting account. This can read other D1 databases in that account. Restrict the token to the server's stable outgoing addresses when feasible. Keep it on the host. Do not use a global key or grant edit privileges.

From a verified checkout of this repository, substitute the account ID and reporting database UUID in the command below.

```bash
cd services/analytics-vps
bash install.sh --check-only
sudo bash install.sh ACCOUNT_ID REPORTING_DATABASE_UUID
sudo systemctl status coolcode-analytics.timer --no-pager
```

Use the [local checks](#check-a-running-installation) after installation.

Pass the account and database identifiers, not the token, on the command line. The installer asks for the token through a hidden terminal prompt and tests one row from coolcode-reports. Only root and the isolated service have access to the credential. The timer runs at 05, 20, 35 and 50 minutes past each UTC hour. The first run starts in the background. If the source is in savings mode it waits for a fresh normal account budget and tries again automatically. Allow a few minutes for the first import.

* Reinstall code from a reviewed revision with `sudo bash install.sh` to keep the existing credential and database. Use both identifiers again to rotate credentials.
* Inspect the job with `sudo journalctl -u coolcode-analytics.service -n 30 --no-pager`. The safe summary contains no visitor detail. Full aggregate diagnostics are in `/var/lib/coolcode-analytics/status.json`.
* Stop polling with `sudo systemctl disable --now coolcode-analytics.timer` and let any running job finish. No D1 rows, credentials or local archives are erased. Revoke the read token if retiring the service. Keep the 48-hour retention rule for local minute history if taking the service offline.
* Offline checks use `bash install.sh --check-only` and `systemd-analyze verify coolcode-analytics.service coolcode-analytics.timer`. Publish reviewed changes to this directory on main, reinstall and check the last run time. The service does not self-update.

## What the comparison proves

The allowlist in history.py covers the reporting series, including daily totals, archived incidents, growth, action totals, searches, referrals, rankings, the four public deductions and the two public snapshots. Previously saved daily aggregates remain intact. Closed minutes are pulled in indexed pages with three minutes of overlap and a two-minute settling delay. The four primary minute series run every pass, secondary minute groups hourly. Recent archive and daily tables refresh hourly, six-hourly or daily according to their use, including a catch-up after UTC close. A checkpoint commits with each page. Old dates resume across restarts. Missing coverage and expired minute ranges are visible.

SQLite uses WAL, full synchronous commits, secure deletion and a private state directory. The file is `/var/lib/coolcode-analytics/analytics.sqlite3`. Local minute tables expire after 48 hours. Preserve permanent aggregates when backing up. Do not retain raw WAL copies or short-lived diagnostics in long-term backups. Never serve this directory over HTTP. There is no copying of salts, IP membership maps, user sessions, private issue reports, API credentials or owner exclusion rules. Other databases and all original D1 history remain untouched.

The **Historical totals** check independently sums stored raw, screened and eligible daily rows up to the saved prefix boundary. The closed UTC day check compares daily and minute numbers by tool and site page, first presses, action coverage and actions. It replays suspicious bursts and distributed crawls locally and checks each deduction against the sealed result. It also checks the lifetime reviewed total. Today is provisional. An incomplete window waits. A mismatch needs investigation. The comparison records each closed date in vps_parity and reports consecutive matches.

The comparison tests the transfer and the two filtering implementations. Both start from D1 records, so it cannot detect an event that never reached D1. Before retiring ingestion, verify an independently delivered event stream, privacy handling, outage recovery, delayed Robot Watch publication, Admin results and restored backups. Wait for full history, no unresolved gaps, a matching prefix and several consecutive complete UTC matches including crawl traffic. There is no automatic cutover.

## D1 budget

The mirror targets at most 90,000 additional D1 rows read per UTC day, with zero writes. It reserves room for ongoing minute collection as backfill progresses. The meter accounts for reported rows scanned and reserves 1,000 rows for an outstanding page. An unexpectedly expensive query can overshoot before Cloudflare reports its usage. It checks a recent account measurement each run and skips imports in low or reserve mode or at 88% of either free allowance. The 5% overall goal of 250,000 reads and 5,000 writes per day requires moving detailed event ingestion, rate limiting, archival processing and heavy Admin reports to the VPS after validation. Other Cloudflare services also use the account allowance.

## Check the first runs

No export is required to start. Use **one host**. If the current VPS is about to be rebuilt, start on the replacement after the private services are safe. If this is an existing mirror, use the transfer instructions below instead of initializing a second copy. See [which services use each database](../../docs/architecture.md) and [the whole-host rebuild checklist](../../docs/vps-rebuild.md).

For a new AlmaLinux 10 host with systemd, the following downloads a specific reviewed revision without checking out the other projects. Copy the full commit identifier from the GitHub commit page. Run the blocks in the same Bash session. A working curl, GNU tar, certificates and Python are needed. GnuPG is used for the encrypted backup test.

```bash
sudo dnf install -y python3 tar ca-certificates gnupg2
read -rp 'Reviewed hub commit (40 hex digits)  ' rev
ops=$(mktemp -d "$HOME/coolcode-ops.XXXXXXXX") && (
  set -euo pipefail
  [[ "$rev" =~ ^[0-9a-f]{40}$ ]]
  curl -fsSL "https://codeload.github.com/jsdyer/jsdyer.github.io/tar.gz/$rev" |
    tar -xz -C "$ops" --strip-components=3 --wildcards '*/services/analytics-vps/*'
  bash "$ops/install.sh" --check-only
  sudo bash "$ops/inventory.sh"
)
```

Each download uses a fresh private directory. An older download can stay in place. The installed service uses `/opt/coolcode-analytics` and keeps its data separately. Keep the inventory private. Stop if a check fails. If the service is already installed, [check it](#check-a-running-installation) without running the installer again.

For a new installation, create a [Cloudflare API token](https://dash.cloudflare.com/profile/api-tokens) with **Account → D1 → Read** restricted to the correct account. Copy the identifiers from the reporting database overview. The hidden prompt inside the installer is the only place to enter the token.

```bash
read -rp 'Cloudflare account ID  ' acct
read -rp 'coolcode-reports UUID  ' db
sudo bash "$ops/install.sh" "$acct" "$db" &&
  sudo systemctl status coolcode-analytics.timer --no-pager
```

## Check a running installation

The installer starts the first sync immediately in the background. A timer showing `active (waiting)` gives the time of the **next** run. The service can already be working. It publishes its status file only after closing SQLite. On early versions, seeing “Waiting for first run” and “Mirror result unavailable” together during startup is expected.

Run this block as often as needed. It waits for the current pass, reads local results and never starts a sync or queries D1. A single pass has a 12-minute systemd timeout. The initial history transfer may span multiple passes.

```bash
while [ "$(systemctl show -p ActiveState --value coolcode-analytics.service)" = activating ]; do
  sleep 3
done
systemctl show coolcode-analytics.service -p ActiveState -p Result -p ExecMainStatus
sudo python3 -I /opt/coolcode-analytics/status.py
sudo python3 -I /opt/coolcode-analytics/readiness.py
```

- Between scheduled runs, `inactive` with `Result=success` and `ExecMainStatus=0` is normal for this one-shot service. Check the report timestamp and whether it says `ok` or `paused`. A successful service exit alone does not prove the data matches.
- If the service failed, the timestamp stays old or there is still no report after the service exits, inspect `sudo journalctl -u coolcode-analytics.service -n 30 --no-pager`. Keep credentials and raw logs private. Leave existing checkpoints intact.
- **Waiting or paused** can be normal during startup, UTC rollover, a busy account or backfill. Check the timestamp and reason. Do not repeatedly start the service to force a catch-up.
- **hold** (exit 1) means checks remain open. Expect this during the first days. **unavailable** (exit 2) means no clean local check could run, for example during a sync. Do not delete SQLite journals to clear it.
- **matched** (exit 0) requires fresh checkpoints, historical agreement, no recorded gaps or mismatches and three consecutive matching complete UTC days by default. Use `--days 7` to require a full week. Even a match leaves independent delivery unverified. Neither command changes routing.

## Before a production switch

**The mirror is the safe first step.** The [browser bridge](../../metrics/bridge.mjs) submits an event once. Local buffering while the metrics frame loads cannot recover a failed HTTP request. The [Visitor Worker](../cloudflare-visitor/worker.js) can return 503 if storage fails. A successful request to the static website does not prove that the event was written.

[Cloudflare's SQL export](https://developers.cloudflare.com/d1/best-practices/import-export-data/) blocks requests to this database while preparing the dump. Some requests may wait and finish. D1 documents [queue overload and timeout errors](https://developers.cloudflare.com/d1/observability/debug-d1/). Do not assume a durable queue or a particular pause length. Downloading the completed export and checking it locally do not extend that export lock.

There are two distinct gaps to plan for. D1 writes accepted **after** a snapshot remain in D1. The mirror keeps pulling selected records, replaces the same primary keys on overlap and checks closed dates. It cannot recover a write **never saved**, and its overlap cannot prove that every late correction was applied. Do not add dump totals to running totals.

For a loss-sensitive production move, complete these engineering steps first. They are not installed by these scripts.

1. Keep D1 authoritative during comparison. Inventory every writer, including scheduled jobs, Admin changes, issue reports and other non-traffic features. Provide a durable alternative or pause each affected writer deliberately.
2. Start a separate durable intake before taking a snapshot. Assign a stable event ID before any retry, record original UTC time and acknowledge only committed receipt. Respect consent, privacy and expiry rules. Use a unique key with the aggregate update in the same transaction. Prove that retries, a lost acknowledgement and an outage cause neither missed nor doubled counts.
3. Route new events into the durable backlog, drain outstanding D1 writes and record a precise boundary in the intake journal. Keep live events buffered while taking the export. A D1 export bookmark is not an event replay cursor. Test the historical restore separately and replay only the events beyond that boundary. A wall-clock time alone cannot resolve in-flight writes.
4. Compare stored originals, deductions, per-tool and homepage totals, meaningful actions, Admin and delayed public cases for the same closed range. Require no unexplained gaps. Verify the backup on another machine and exercise rollback before transferring reads. Retain D1 and replayable changes through the rollback window. Reconcile new writes into the old path before any rollback.
5. After acceptance, move heavy aggregation and intake off D1. Publish compact snapshots and monitor each database against the [shared budget](../../docs/architecture.md#where-d1-can-grow). Keep the non-traffic records in place until their owners are migrated.

## Optional encrypted full export

**Do not run this as part of the initial install.** Use only once affected writers are protected or after accepting an interruption. This exports the entire reporting database, including sensitive operational state, to a separate encrypted SQL file. It neither populates nor overwrites the mirror. It does not cover the other databases. Use the standard D1 export for this schema. The script stops before export if it finds a virtual table. Review [the SQLite-only format](https://developers.cloudflare.com/changelog/post/2026-11-12-d1-export-virtual-tables/) before any change. That format cannot be imported back into D1.

Run as your normal private login, outside the web root. Use a **separate temporary Account → D1 → Edit** token scoped to the reporting account. Do not replace the service's read token. The export checks the database name and inventory, asks for a unique GPG passphrase and token interactively, and restores in memory for integrity, foreign-key, table and counter checks. The download limit is 256 MiB. Reassess memory, disk and export format before growing beyond this. Use a private machine with appropriate swap protection.

```bash
python3 -I /opt/coolcode-analytics/backup.py --export --account "$acct" --database "$db"
```

Revoke the temporary token after the attempt, including on failure. The current user's `~/private-coolcode-backups/` holds the timestamped `.sql.gpg`, its private `.json` receipt and `.sha256` file. Treat an interrupted run or missing receipt as unverified. Do not blindly rerun a blocking export. Store the passphrase separately. Copy all three files over a private channel to independent encrypted storage and test the copy there with the same reviewed script.

```bash
read -rp 'Absolute path to the copied .sql.gpg  ' archive
(
  set -euo pipefail
  cd "$(dirname "$archive")"
  test -f "$archive.json"
  sha256sum -c "$archive.sha256"
  python3 -I /opt/coolcode-analytics/backup.py --verify "$archive"
)
```

The offline verifier does not contact Cloudflare. Only verify your own trusted files. Short-lived raw data requires a short-lived migration copy. Remove that copy after verification within the applicable retention window. Use separate long-term backups for approved permanent totals, cases and operational records. Never commit SQL, receipts, tokens or database files.

## Move an existing mirror

Skip this section if analytics has never run. This moves the SQLite mirror only. See the [VPS rebuild checklist](../../docs/vps-rebuild.md) for the other services. Use the same reviewed release on both hosts and finish within the 48-hour minute window. The private transfer keeps the replica's checkpoints, outstanding pages, recent comparisons and read meter. No credentials are carried over.

1. On the **new** host, download the reviewed code as above, set the identifiers and use a separate read token. Stage with the timer off. Do not run the normal install first.

```bash
sudo bash "$ops/install.sh" --stage-only "$acct" "$db"
```

2. On the **old** host, use the encrypted handoff volume from the rebuild checklist. Stop future polls and allow the active pass to complete. A failing command leaves the old database intact. Check the last run before continuing.

```bash
(
  set -euo pipefail
  mountpoint -q /mnt/coolcode-handoff
  sudo systemctl disable --now coolcode-analytics.timer
  while systemctl show -p ActiveState --value coolcode-analytics.service | grep -Eq '^(active|activating|deactivating)$'; do sleep 3; done
  sudo python3 -I /opt/coolcode-analytics/status.py
  sudo python3 -I /opt/coolcode-analytics/relocate.py export /mnt/coolcode-handoff/analytics
)
```

The SQLite backup API includes committed WAL pages. The command checks the schema and integrity, prunes expired minutes and writes a standalone SQLite file with a checksum. Keep that checksum independently. The temporary transfer itself is unencrypted and belongs only on encrypted storage. Unmount the volume cleanly and move it to the destination. Preserve private owner and mode bits.

3. On the **new** host, verify the transfer and compare the printed checksum with the original before restoring.

```bash
mountpoint -q /mnt/coolcode-handoff &&
  sudo python3 -I /opt/coolcode-analytics/relocate.py verify /mnt/coolcode-handoff/analytics
```

```bash
(
  set -euo pipefail
  mountpoint -q /mnt/coolcode-handoff
  sudo python3 -I /opt/coolcode-analytics/relocate.py restore /mnt/coolcode-handoff/analytics
  sudo systemctl enable --now coolcode-analytics.timer
  sudo systemctl start --no-block coolcode-analytics.service
)
```

Restore refuses an occupied destination. Wait for a fresh sync and repeat both local checks. Check the prior totals, remaining backfill and gaps. If the destination fails, disable its timer and let its service finish before considering a return to the old host. Allow for any reads already spent on the new host before resuming. Do not run both copies. Keep the old machine intact until all services and independent backups have been verified, then retire unused credentials and temporary detail within retention. A long gap can outlive minute data even when permanent daily history remains.
