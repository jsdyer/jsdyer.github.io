# CoolCode traffic on the VPS

This service is a read-only D1 replica and an independent SQLite calculation of the public counters. D1 still receives browser events and serves the live Admin and public totals. The replica cannot switch production traffic, write to Cloudflare, open a port or install a public database browser. No changes to the source checker, watchdog, web server or firewall are needed.

## Install on the Hetzner host

Use local disk, Python 3.9+ with SQLite 3.24+, and systemd 249+. Create a dedicated Cloudflare API token with **Account → D1 → Read**, restricted to the reporting account. This can read other D1 databases in that account. Restrict the token to the server's stable outgoing addresses when feasible. Keep it on the host. Do not use a global key or grant edit privileges.

From a verified checkout of this repository:

```bash
cd services/analytics-vps
bash install.sh --check-only
sudo bash install.sh ACCOUNT_ID REPORTING_DATABASE_UUID
sudo systemctl status coolcode-analytics.timer --no-pager
sudo python3 -I /opt/coolcode-analytics/status.py
```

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
