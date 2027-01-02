# CoolCode reporting operations

Run these commands as root on the VPS. The healthy data path is browser → Cloudflare reverse proxy → Apache → local encrypted inbox → reporting SQLite. The counter reads a reviewed snapshot. Admin, the homepage poll, some tool lookups, scheduled work and older clients still depend on Workers.

## Retiring coolcode-reports

**Production moved on 2 January 2027.** These four steps describe the original transition. For routine checks use `python3 -I /opt/coolcode-reporting/db_status.py --check` and the [outage queue check](#an-outage). To move servers, [restore the complete snapshot](UPGRADE.md#restore-a-complete-snapshot-on-an-empty-vps). Do not repeat the original import, remove SQLite sidecars or enable the comparison timer.

Follow the [database retirement runbook](../../docs/retire-reporting-d1.md) for staging and activation. Installing the receiver alone leaves the Workers on their configured storage. Keep intake live, preserve the current keys and leave the old mirror disabled. Do not repeat `cutover.py finish`.

1. Stage the independent emergency store. Confirm which queue is active and reconcile old admissions. With the updated CLI, `python3 -I /opt/coolcode-reporting/outbox_status.py --legacy` checks `coolcode-reports` before retirement. The default command checks `coolcode-outage`. Neither command moves queued work.
2. Pause Visitor and [Edge](../cloudflare-edge/README.md#move-the-http-archive-to-the-reporting-vps) application writes before the final copy. Direct reporting and emergency acceptance continue. A paused Visitor skips scheduled queue drains and snapshot refreshes. Expect temporary 503s on Admin, voting and most application routes.
3. Verify the imported `operations.sqlite` and its `operations.sqlite.checked.json` receipt before activating `vps`. Keep both alongside `reports.sqlite` and `inbox.sqlite` under `/var/lib/coolcode-reporting`. A missing file or invalid receipt prevents the operations store from opening. Do not create an empty replacement.
4. After activation, check a signed application read, the advancing HTTP archive, RobotWatch collection, the owner dashboard and a full quarter-hour retry cycle. Keep the frozen original private. The upgraded backup includes the operations file and receipt when installed. Verify both in the private snapshot before copying it off-host.

Visitor and Edge use the signed `operations` request for application records and HTTP history. RobotWatch uses `edge-summary` for completed HTTP days. Its own archive, provider health and beacons retain their separate D1 databases. Visitor uses `OUTAGE` on `coolcode-outage` only for encrypted retries, daily admissions and two counter snapshots. Preview reads those snapshots with `COUNTS`.

### Check the imported database

Once the verified import is in place, this optional check reads the local file in read-only mode. Run it outside the busiest period. The ordinary reports and inbox check alone cannot verify the operations import.

```bash
python3 -I - <<'PYTHON'
from pathlib import Path
import json, sqlite3
path = Path('/var/lib/coolcode-reporting/operations.sqlite')
marker = json.loads(Path(str(path) + '.checked.json').read_text())
if marker.get('version') != 1 or marker.get('verified') is not True:
    raise SystemExit('Missing import verification')
db = sqlite3.connect(path.as_uri() + '?mode=ro', uri=True)
try:
    db.execute('PRAGMA trusted_schema=OFF')
    print('Operations quick check', db.execute('PRAGMA quick_check').fetchone()[0])
    print('Latest HTTP day', db.execute('SELECT max(day) FROM edge_days').fetchone()[0])
finally:
    db.close()
PYTHON
```

## Homepage poll

The public homepage and V1 request `GET https://intake.coolcode.ca/poll`. Once every five minutes at most, a visitor request triggers a single shared refresh of the public tallies and homepage settings from `https://api.coolcode.ca/poll`. The VPS keeps the response in memory. A restart clears the cache. With sustained traffic and a healthy service that means up to 288 refresh calls per day for one running process. Quiet periods make no calls. The relay forwards no cookies, ballot keys, query strings or visitor headers. Poll refreshes run outside the reporting queue.

A failed refresh can serve the previous snapshot for up to 30 minutes from capture, with its age displayed. Without a usable snapshot the browser falls back to the Worker. Explicit refresh, ballot lookup, edits, withdrawals and admin actions always use the Worker. These extra requests and visitors with older client code are outside the cache estimate. After the switch polls and settings live in `operations.sqlite`. This shared VPS dependency means a Worker poll retry can also fail during a host outage.

Run `python3 -I /opt/coolcode-reporting/check_direct.py` after the upgrade to check the public snapshot age and the existing intake and counter. No ballot is cast and no pageview is recorded.

## Existing live host

Use the pinned GitHub revision from the release message. From a full checkout at that revision run the following commands. For an archive with the four service directories directly under the extraction directory, start in `reporting-vps` instead.

```bash
cd services/reporting-vps
df -h /var/lib/coolcode-reporting /var/lib/docker /var/backups
python3 -I /opt/coolcode-reporting/maintenance.py live
bash upgrade.sh intake.coolcode.ca
python3 -I /opt/coolcode-reporting/cutover.py probe
python3 -I /opt/coolcode-reporting/check_direct.py
python3 -I /opt/coolcode-reporting/db_status.py --check
```

The upgrade reuses all current keys, the inbox, receipts, reports and original baseline. It verifies a paired local backup before replacing the container. If the new container fails its checks the installer attempts to start the previous image with the current data. See [upgrade and backup](UPGRADE.md). Check available disk first, including room for the Docker layers and two copies of all installed databases. Keep an encrypted backup on another host. The original mirror, seed, `finish` and `recover_temp.py` are not part of an upgrade.

## Owner dashboard

[Open VPS overview](https://coolcode.ca/admin/#vps) with the usual Admin sign-in. The direct bookmark requests just the private summary, so it can show the Cloudflare queue even during a VPS outage. [Cloudflare usage](https://coolcode.ca/admin/#cloudflare) remains in the full Admin dashboard. Its Worker and D1 figures are independent of the SQLite counters.

Select a database, UTC period and metric to change the graph. Use the arrow keys or open **View numbers** for exact values. The screen makes a fresh request when opened or refreshed. The overview uses a short cache covering 48 hours of quarter-hour samples and 90 days of daily counts. **SQL history** asks the VPS for the selected period on demand. Choose a UTC date and drill down to an hour and a minute to see individual seconds. The 24-hour chart includes the current partial quarter and 95 preceding quarters. A striped period is missing. Totals include only available observations.

**Server** shows disk space on the reporting volume, RAM, load, uptime, queue depth, the latest verified local snapshot and service states. Low disk space means under 5% or under 2 GiB free. Rate-limited attempts are counted separately by minute for 90 days. They never contribute to views. Repeated rejected attempts can include the same client.

The upgrade enables `coolcode-host-health.timer`. Every five minutes it saves aggregate host numbers and four service states in a private local file. Only the owner can request these through Admin. The container has no Docker socket. Timer status shows whether the timer is active. Check job results separately. The backup field checks local verified archive markers and says nothing about off-host copies.

```bash
systemctl status coolcode-host-health.timer coolcode-host-health.service --no-pager
systemctl show coolcode-watchdog.service coolcode-source-checks.service -p Id -p Result -p ExecMainStatus
```

## Local checks

These commands never query Cloudflare. Use the first line for a quick overview. Stop a running watch with Ctrl+C.

```bash
cd /opt/coolcode-reporting
python3 -I db_status.py
watch -n 30 python3 -I /opt/coolcode-reporting/db_status.py
python3 -I db_status.py --minutes 60
python3 -I db_status.py --day "$(date -u -d yesterday +%F)"
python3 -I db_status.py --json
python3 -I db_status.py --check
python3 -I robots.py --minutes 60
python3 -I robots.py --history "$(date -u -d yesterday +%F)"
docker stats --no-stream coolcode-reporting
docker logs --since 30m --tail 50 coolcode-reporting
df -h /var/lib/coolcode-reporting
du -sh /var/lib/coolcode-reporting /var/backups/coolcode-reporting
```

Expect `live`, a fresh heartbeat, no receiver or review error and a queue that returns to zero. A duplicate counts an attempted redelivery that SQLite already knows about. Applied receipts include actions and other events. Only pageviews increment the raw view total. Check again after a minute if pending rises. A restart can leave the review timestamp empty until the next quarter hour. Keep logs private.

After the operations import, `--check` also checks the integrity of `operations.sqlite`. The current storage and table figures in Admin include this database when the upgraded receiver reports it. If only the import receipt is available, the table count is labeled as the count at import. The SQL activity graphs and QPS history still measure the reports and inbox connections only.

The default is today's UTC total and the last 15 complete minutes. `--day` changes the daily totals. The rolling window always ends at the current minute. `--check` adds SQLite quick checks and reconciles raw pageviews against the baseline plus changes. Run it occasionally, especially after a restart. A large read can hold a WAL snapshot open and delay reclamation. Keep all SQLite WAL files intact.

### Daily SQLite activity

The receiver saves compressed per-second statement totals and longer summaries indefinitely in inbox.sqlite. It flushes every 30 seconds, before snapshots and on orderly shutdown. A crash can lose the last unflushed measurements. The workload.json file supplies the short overview and seeds older summaries once. Other processes such as this CLI are outside the meter. Historical daily and quarter-hour totals do not supply exact peaks. Missing measurements stay unknown.

See [private history and CSV exports](HISTORY.md). The paired backup includes the workload and traffic archives. To check the last hour and current UTC day, run these commands on the host.

```bash
cd /opt/coolcode-reporting
python3 -I history.py qps 1h
python3 -I history.py traffic
```

| Field | Interpretation |
| --- | --- |
| Statements | Successful prepared statement runs, including local health and housekeeping queries. Direct SQL executed through exec is outside this count. |
| Rows returned | Rows SQLite returned to the service. A count over a million rows returns one. This cannot estimate the number of rows scanned or Cloudflare charges. |
| Rows changed | SQLite total_changes deltas on each database connection, including trigger work and changes later rolled back. Index maintenance and physical disk writes use different units. |
| Errors | Failed prepared statement compilation or execution. Inspect the receiver status separately for replay failures. |
| File and WAL | Current main file and write-ahead log sizes. Reusable pages are already inside the main file. |

SQLite can cache up to a target of 64 MiB for reports and 8 MiB for the inbox. WAL and FULL synchronization stay enabled. The private archive retains anonymized pageview counts grouped by tool, navigation and bot family for 90 days per second and 730 days per minute. The richer cross-source diagnostic window remains 48 hours. Earlier missing detail cannot be reconstructed. The original abuse limiter and bot classification still apply.

## An outage

One event gets one random receipt ID. A fresh browser tries the VPS twice. On network failure, timeout, HTTP 408 or 5xx it can try the Visitor Worker once at `https://api.coolcode.ca/event-backup` with the same ID. Explicit rejections such as 429 stop the retry. The Worker verifies the input and tries signed delivery. If unavailable, it stores an encrypted plan under the existing Visitor key and returns 202 only after confirmation from D1. These records have no separate public count. The reviewed counter can use the last saved Worker snapshot with its original date when the direct read fails.

The Visitor Worker retries on its existing 15-minute schedule. With the original receiver it processes up to 16 records per run. With the upgraded receiver it can send four batches of 16. Confirmed IDs are removed from D1 after durable local acceptance or definitive rate limiting. A lost acknowledgement can leave the same event in both queues. The persistent receipt prevents double counting. Keep the Visitor and inbox keys intact. Never restart the old mirror to clear this queue.

Check the remote queue **on demand** with the installed D1 Read credential. Verify access to `coolcode-outage` after activation. If the VPS itself is offline, the local command must wait until it is reachable. This uses one or two aggregate queries. Avoid putting the remote command under watch.

```bash
python3 -I /opt/coolcode-reporting/outbox_status.py
python3 -I /opt/coolcode-reporting/db_status.py
```

After recovery the next scheduled run should reduce remote pending. New deliveries can resume directly before older events arrive. Check both queues and their ages. If the Cloudflare count stops falling inspect the scheduled Visitor Worker outcomes and run `python3 -I /opt/coolcode-reporting/cutover.py probe` to verify signatures. If local pending persists check disk space, Docker and the last review. Preserve the data directory, backups and keys.

The outage queue admits at most 1,000 records per UTC day across legacy and backup traffic to limit D1 exposure. A new admission updates one budget row, inserts one encrypted row and eventually needs a deletion. A full queue budget returns 503. This does not cap total D1 or Worker usage. An event can still be missed if the browser closes before fallback, both routes fail, quotas run out or a client blocks reporting. Late data may miss a previously sealed review, especially across midnight. Review raw totals and screening after any extended interruption. This queue handles browser analytics only. It cannot replace an off-host backup or keep all VPS services online.

## Rehearse without affecting production

From the repository root with Node 24.24 or newer run the following test. It uses isolated SQLite, the generated Worker, the signed receiver, a temporary directory and a simulated clock. It sends no real events. It checks a 60-second outage, a lost direct response, a lost and an incomplete batch acknowledgement, a full daily admission budget and recovery with 18 unique pageviews. For the optional extended run, five simulated clients fill all 1,000 slots. The next event must be refused. The test advances the clock over 16 successful replay ticks, checking the remaining queue at each step and reconciling the receipts after a restart. This is a correctness check using local SQLite. Actual Cloudflare service and CPU limits can extend recovery. The browser test in `tests/outage_browser.py` exercises the deployed frame's CSP and the same-ID retry with locally intercepted requests.

```bash
node --test --test-name-pattern='one-minute outage' services/reporting-vps/handoff.test.mjs
CC_TEST_FULL_OUTAGE=1 node --test --test-name-pattern='one-minute outage' services/reporting-vps/handoff.test.mjs
node --test tests/direct-reporting.test.mjs services/reporting-vps/*.test.mjs
python3 -I -B -m unittest discover -s services/reporting-vps -p 'test_*.py'
```

Deploy the generated Worker first and confirm bindings and the schedule. Publish the browser second. Older Worker releases reject the dedicated backup route, so rolling back the Worker removes this protection. The two receiver generations can coexist across the upgrade because batch delivery requires an explicit capability in the signed ping response. Never run two processes against the same live files.

## Browser errors and automation

```bash
cd /opt/coolcode-reporting
python3 -I db_status.py --check
python3 -I robots.py --minutes 60
python3 -I outbox_status.py
```

The first two checks are local. The last reads the Worker queue in Cloudflare D1. Compare the private Admin VPS overview with the same UTC day or completed minutes. The browser error counts start at zero. SQLite creates `browser_error_days` on the first valid opt-in report. Reports share a delivery ID across direct retries and encrypted outage replay. They never add a pageview, meaningful action or bot pulse. The service groups by UTC date, tool, error class, script label, line, column and channel. Local maintenance keeps today and 29 previous UTC dates. Older backups follow their own retention policy. A server-side consent flag is required, but cannot prove that a browser request is genuine.

The Server tab shows the previous 60 complete minutes of raw pageviews with direct automation signals. It excludes the minute in progress. A clean signal can still belong to a distributed crawl. The separate quarter-hour local review can screen those opens out of the public total and growth views while preserving the original count. Unavailable page registry data can prevent screening of site opens. Check the latest review time and look for missing data before interpreting a quiet interval.

After changing the receiver, rebuild and upgrade with the matching generated Visitor Worker source. Deploy the Worker for outage delivery and keep the existing authenticated Admin route. No change to the reach key or restart of the D1 mirror is required. See the [service map](../../docs/architecture.md) for optional off-host monitoring and backups.

### Which requests are reaching the Worker?

Run `python3 -I /opt/coolcode-reporting/db_status.py --minutes 60` or use `--minutes 1440 --json` for up to 24 hours of completed UTC minutes. The top groups are from local worker_route_minutes. These optional aggregate counts have no automatic expiry. Only successfully delivered diagnostic samples appear. Check the account total in Cloudflare for billing and the private admin panel for hourly trends. The panel includes the current minute.

OPTIONS means a browser or client asked about cross-origin access. Origin means the expected site header was supplied. The SG and SIN columns overlap and cannot identify who ran a request. A repeated ID identifies a previously received delivery. Legacy /event has no stable browser delivery ID, so identical payloads alone cannot establish a replay. Use /event-backup for current emergency requests. Never stop the fallback to measure the difference.

### RobotWatch on the VPS

Open [Admin](https://coolcode.ca/admin/#vps) → **VPS overview → RobotWatch** for the last 60 completed UTC minutes. The tab reuses the private overview response. To compare a longer period or revisit a spike, run the local read-only report as root. No Cloudflare call is needed.

```bash
cd /opt/coolcode-reporting
python3 -I robotwatch.py --minutes 60
python3 -I robotwatch.py --minutes 1440
python3 -I robotwatch.py --minutes 60 --through 2027-01-01T23:09Z
```

To see how long the [original Worker address](../cloudflare-visitor/README.md#visitor-api-hostnames) stays active, compare the first and last sampled UTC minutes per hostname within the selected window. `worker_host_minutes` stores aggregate counts by minute, hostname group, route, method and status, including a Singapore network subtotal. The groups are `api` for `api.coolcode.ca`, `original` for `coolcode-visitor-api.jeffdyer.workers.dev` and `other` for other observed hosts. There is no automatic expiry. Earlier samples lack a measured hostname. Never assign them to the original host by assumption.

Check POST and OPTIONS separately. Compare legacy `/event` with emergency `/event-backup`. Older containers can still refresh `/poll` on the original address. Samples can miss opt-outs, failed diagnostics and periods before the upgrade. A quiet window cannot prove that a caller stopped. These are additional views of the same Worker traffic. Adding host counts to route counts would double count requests.

The end time is exclusive. A past interval can have Worker samples but no VPS measurements if it predates installation. The hourly pace extrapolates the sampled Worker calls only. Check the Cloudflare account total against the 10,000 daily target.

| Where the request goes | What to look for | Where a future limit could help |
| --- | --- | --- |
| Browser → intake → Apache → reporting service | Public POSTs, permission checks, counter and poll reads, HTTP errors and early disconnects | The VPS can decide whether to make an optional upstream call. Events and totals already stay local under normal conditions. |
| VPS → Visitor Worker | Compare outbound poll refresh attempts with public poll reads | The current cache shares a refresh across readers and waits at least five minutes between attempts per process. |
| Browser → Worker → VPS | Older `/event` samples and separate `/event-backup` attempts, followed by internal work | A direct Worker request has already used an invocation before reaching Apache. A VPS rule cannot save that invocation. |

Keep these counts separate. One pageview can generate several HTTP requests, and a refresh can appear in both sets of samples. A suggestion report can mean a suggestion was displayed without any click. Check the emergency queue independently with `python3 -I outbox_status.py` (a small D1 read). No emergency POST in the sample does not guarantee an empty queue.

The meter only observes. It does not change firewall rules, delivery or retries. If adding a limit later, test how browsers respond before enforcing it. Dropping a direct request can cause a retry through the emergency Worker. A failed public poll can also send a reader there. Keep the emergency route independent of the VPS.

The service batches counters into `_cc_intake_minutes` and `_cc_intake_coverage` in reporting SQLite about every ten seconds. These private aggregates have no automatic expiry. They store fixed route and method groups, response codes, counts, a Singapore network subtotal for known public routes from trusted proxies, and the busiest public second in each minute. They omit IPs, raw paths, queries, header text, bodies and identifiers. Inbound requests with DNT or GPC enabled are skipped. The meter cannot see static Pages traffic, requests stopped before Node or network port scans.

The time of a VPS sample is when the reply finishes or the connection closes. All six ten-second intervals must be observed for a fully measured minute. An interruption can leave a partial minute or a gap. Unflushed observations may be lost on a crash. The meter buffers at most five minute buckets during database errors. These limits affect diagnostics separately from the durable event inbox. A complete heartbeat describes receiver coverage only. It cannot prove all clients delivered their reports.

<a id="private-claude-user-comparison"></a>

#### Private bot network comparison

[Admin → Cloudflare usage](https://coolcode.ca/admin/#cloudflare) shows **Bot network checks** by claimed name and receiving hostname. The [Visitor Worker](../cloudflare-visitor/README.md#private-bot-network-comparison) records grouped samples in `worker_bot_minutes`. It creates the table automatically. Preserve `worker_claim_minutes` for earlier Claude-User samples. Newly recorded Claude-User calls use only the new table.

Run this read-only command as root for the last 24 hours of completed UTC minutes. It reads whichever tables exist and combines their counts. It requires no install, restart or Cloudflare calls.

```bash
python3 -I - <<'PY'
import sqlite3, time
db = sqlite3.connect('file:/var/lib/coolcode-reporting/reports.sqlite?mode=ro', uri=True)
db.executescript('PRAGMA query_only=ON; PRAGMA trusted_schema=OFF; PRAGMA temp_store=MEMORY; BEGIN;')
tables = {r[0] for r in db.execute("SELECT name FROM sqlite_master WHERE type='table'")}
parts = []
for table, bot in [('worker_bot_minutes', 'bot'), ('worker_claim_minutes', "'Claude-User'")]:
    if table in tables:
        parts.append(f'''SELECT minute, {bot} AS bot, host, method, target, status, network, calls
                         FROM {table} WHERE minute >= :start AND minute < :end''')
if not parts:
    raise SystemExit('No comparison tables yet. Check the Worker release and next snapshot.')
end = int(time.time() // 60)
sql = f'''SELECT bot, host, method, target, status, network, sum(calls),
    datetime(max(minute)*60,'unixepoch') FROM ({" UNION ALL ".join(parts)})
    GROUP BY bot,host,method,target,status,network ORDER BY max(minute) DESC'''
rows = db.execute(sql, {'start':end-1440, 'end':end}).fetchall()
print('Bot Host Method Target HTTP Network Calls Last UTC minute' if rows else 'No samples in this window.')
for row in rows:
    print(*row)
db.close()
PY
```

Each row groups a bot name, receiving host (`api`, `original` or `other`), method (`HEAD`, `GET` or `OTHER`), target (`settings`, `robots` or `other`), HTTP status and network result. `settings` means a request for a configuration file. A HEAD request asks for metadata. It does not establish that anyone obtained a file. Count these samples as a subset of Worker traffic.

| Network result | Interpretation |
| --- | --- |
| `match` | The source falls within a published network range for the claimed bot. Several products can share a network. |
| `outside` | The available list did not cover this source. That discrepancy alone cannot prove impersonation. |
| `unavailable` | A usable address or current list was missing. Keep these separate when calculating a match rate. |

The sample excludes opt-outs and can miss calls during interruptions. Only Claude-User was measured before the wider rollout. Earlier route totals cannot reconstruct missing comparisons. The [public RobotWatch cases](../../docs/architecture.md#public-robotwatch-cases) use delayed daily summaries. The public threshold is applied separately to Worker calls and browser pageviews.
