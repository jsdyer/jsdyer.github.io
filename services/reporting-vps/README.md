# CoolCode reporting on the VPS

**Already live?** See [database commands, outage recovery and checks](OPERATIONS.md) and [compatible upgrades](UPGRADE.md). Production already completed both transfers. Keep the mirror disabled. Restore the reports, inbox and operations databases with their receipts when moving hosts. The initial migration instructions below are historical. See the [January 2 handoff](../../docs/retire-reporting-d1.md).

The [service map](../../docs/architecture.md) shows the separate destinations. Keep Apache on `intake.coolcode.ca`. The [Visitor API hostnames](../cloudflare-visitor/README.md#visitor-api-hostnames) terminate at Cloudflare so `api.coolcode.ca/event-backup` can receive emergency retries even when Apache is down.

The one-time handoff uses the existing D1 Read credential. No D1 edit token, blocking SQL export, three-day wait or permanent mirror is required. The first stage preserved the original D1 database and comparison mirror for verification. The mirror alone lacks some working tables. Start the receiver empty, then transfer the frozen reporting tables into a separate database.

**Browser routing** — this revision sends browser events, public counter reads and [public homepage poll reads](OPERATIONS.md#homepage-poll) to the VPS through the Cloudflare proxy. Votes and ballot edits stay on the Visitor Worker. Preserve the signed `REPORTING_VPS` bindings for the Visitor Worker, Edge History and RobotWatch collector. For a replacement host, restore the live databases and configuration instead of repeating the initial D1 transfer. See the [account audit](../../docs/capacity-audit.md) and [upgrades and recovery](UPGRADE.md).

## 0. Save the keys yourself

Use the owner-input installer in this revision. Earlier revisions could generate three credentials automatically. On a fresh installation this installer never generates application keys. If a previous attempt configured the receiver, do not generate substitutes or remove its files. Preserve the originals and verify their private backups before proceeding.

For each new value use your password manager's cryptographic generator for 32 bytes as lowercase hex. Alternatively run `openssl rand -hex 32` separately in a private, unrecorded terminal for each value and save the result immediately. Use four different values. Keep two entries as full, single-line configuration strings. Replace the placeholder after the literal hash sign. Never open these strings as links.

| Password manager label | Exact saved format | Where to use it |
| --- | --- | --- |
| CoolCode Visitor reporting | `https://intake.coolcode.ca/coolcode-intake/v1#VISITOR_HEX` | First hidden installer prompt, then `REPORTING_VPS` on `coolcode-visitor-api` |
| CoolCode RobotWatch reporting | `https://intake.coolcode.ca/coolcode-intake/v1#ROBOT_HEX` | Second prompt, then `REPORTING_VPS` on `coolcode-robotwatch-collector` |
| CoolCode inbox encryption | 64 lowercase hex characters only | Third prompt, VPS only |
| CoolCode TOOL_REACH_KEY | Current saved reach value, or 64 new lowercase hex characters if lost | Visitor Worker and the later `direct.py` prompt |

If you already replaced and saved the reach key, keep that value. If you have no copy, keep the existing Worker binding active until step 3. No changes are needed to `ZONE_ANALYTICS_TOKEN`, `LOC_DIAGNOSTIC_CONFIG`, `LOC_USER_AGENT`, the mirror's D1 Read token, the watchdog, GitHub tokens or any provider keys.

## 1. Prepare the VPS

Use a new DNS-only A record for `intake.coolcode.ca` pointing to the VPS. Only set AAAA if IPv6 reaches this same Apache instance. Use an AlmaLinux root shell. Requires running Docker, httpd with an existing default *:443 virtual host, ssl, proxy, proxy_http, headers and authz_core, public ports 80 and 443, an existing Certbot account, Python 3.12 and the read-only mirror configuration. Run from a trusted checkout with these four services extracted at the same pinned revision.

```bash
(
  set -euo pipefail
  cd services/reporting-vps
  httpd -t
  systemctl is-active httpd docker
  test -s /etc/coolcode-analytics/cloudflare
  test -x /usr/bin/certbot
  python3 -I -B -m unittest discover -s . -p 'test_*.py'
  python3 -I tls.py --install
  bash install.sh intake.coolcode.ca
  python3 -I /opt/coolcode-reporting/cutover.py probe
)
```

When prompted, paste the saved Visitor URL with its key, then the RobotWatch URL with its key, then the inbox key alone. Do not type keys into the shell as commands. The installer stores these three values on the VPS in `/etc/coolcode-reporting/{visitor,robot,inbox}` (root only, 0600) and in a restricted read-only runtime mount (0400). The later direct step adds `runtime/reach`. No Cloudflare credentials are created by the installer. Certbot handles its normal certificate private key separately. Keep the configuration and encrypted backups off GitHub.

For an archive extracted with `--strip-components=2` use `cd "$ops/reporting-vps"` instead. The helper checks existing defaults, creates a dedicated Certbot webroot and TLS host, checks configuration and rolls back its own changes if verification fails. Check certificate renewal with `systemctl status certbot-renew.timer`. The installer binds Docker only at `127.0.0.1:18761` with a dedicated account and bridge. Do not expose this port. If Apache fails, inspect `httpd -S`, `httpd -M`, `getenforce` and `ausearch -m AVC -ts recent` locally. Resolve only the required proxy permission. Never disable SELinux for this installation. Run the same installer again after correcting a failed check.

After certificate validation, switch the DNS record to **Proxied**. Use Full (strict) TLS for this origin. No Worker route or Worker custom domain on this hostname. Do not redirect the signed path or cache POSTs. Check the zone's [request transform](intake-transform.json). It sets, overriding incoming values, ASN and verified-bot status for the public event path. Provision the rule once without overwriting unrelated rules. Apache overwrites the peer address. The service checks the peer against Cloudflare's [published ranges](https://www.cloudflare.com/ips/) and refuses missing telemetry. Check those ranges on upgrades. These fields inform analytics only. They never authorize SQL.

```bash
python3 -I /opt/coolcode-reporting/cutover.py probe
python3 -I /opt/coolcode-reporting/cutover.py status
```

Both roles must pass a signed first delivery and identical retry over HTTPS. The probe never increments a real counter. Expect `capture` and zero pending before switch. Check worker versions, bindings, schedules, and current account headroom. The mirror's first successful closed-day comparison is evidence about history only.

### Updating the checks on an existing receiver

The private health and public validation requests identify themselves as `CoolCodeReporting/1.0`. The default Python client identity triggered Browser Integrity Check on the proxied hostname. Keep protection on. If the health GET returns 403, check its time and Ray ID under Cloudflare security events. The checks report the failed stage and HTTP status without sending request bodies, signatures or credentials to the terminal.

For an existing receiver from the owner-input release, run the following from the updated `services/reporting-vps` directory as root. No Docker restart, credential prompts or DNS changes are required.

```bash
(
  set -euo pipefail
  dest=/opt/coolcode-reporting
  test -s "$dest/seed.py"
  python3 -I -B -m unittest discover -s . -p 'test_*.py'
  for name in cutover.py check_direct.py apache.py; do
    install -o root -g root -m 0600 "$name" "$dest/$name"
  done
  python3 -I "$dest/cutover.py" status
  python3 -I "$dest/cutover.py" probe
)
```

When `finish` fails on the first receiver health check before the drain message, it has neither disabled the mirror nor queried D1. If the new probes pass, both Workers are fully switched, and status still shows healthy capture with queued deliveries, retry `finish` once. If the phase is replaying or live, keep the existing state and inspect status instead.

## 2. Switch event storage once

In the Cloudflare dashboard open **Workers & Pages**, choose the indicated Worker, then **Settings → Variables and Secrets**. Use type **Secret**, name `REPORTING_VPS`. Copy the same full value used at the corresponding installer prompt from the password manager, without quotes. Never paste these into chat, shell history, a browser address bar, commits, screenshots or logs. Configure RobotWatch first even though the installer prompted for Visitor first.

1. Deploy the saved **RobotWatch** value to **coolcode-robotwatch-collector**. The collector defers case sealing while the VPS catches up. Its independent archive stays on D1.
2. Deploy the saved **Visitor** value to **coolcode-visitor-api**. Use a 100% deployment. This is the writer switch. Do not gradually split traffic, edit other secrets or leave a previous version serving. Verify both deployments and the new setting names. Leave the public preview Worker alone.
3. Close old Admin tabs, pause manual reporting edits and wait for a natural accepted event. Expect `capture` with `firstDelivery` above zero and `pending` positive. If empty, check DNS, clock, the deployed version, HMAC configuration, proxy responses, and Worker logs for queue warnings. Do not invent test pageviews or force a seed. If the signing key is wrong, pending entries may already depend on it for decryption. Keep all copies and diagnose before changing either side. During capture the public counter still shows the last complete snapshot and private reports may be temporarily unavailable.

```bash
python3 -I /opt/coolcode-reporting/cutover.py status
python3 -I /opt/coolcode-reporting/cutover.py finish
```

`finish` waits until 150 seconds after the first accepted delivery for old requests to drain, stops only `coolcode-analytics.timer`, waits for its service to finish and copies the 75 reporting tables, two indexes and four views. The 58-table mirror remains separate. Two bounded read-only passes validate the schema, daily totals, integrity and every row of 68 stable tables. Seven changing edge snapshots are copied once. Each pass allows up to 240,000 D1 rows read and checks cost after each statement. This is a one-time allowance, above the steady-state target. Review usage first. No exports, table deletes or resets on D1. Separate reports, sessions, moderation, gateway and poll data stay in D1.

The frozen seed and verification receipt are preserved under `/var/backups/coolcode-reporting`. The receiver checks the digest, creates its working copy, replays the inbox in arrival order, then checks pageviews against the baseline plus accepted pageviews. Expect `live`, `pending 0`, `error=none`. More than one event type can be applied, so `applied` can exceed the raw pageview increase. If the copy fails before promotion, keep capture on, check the error and run `finish` again after fixing it. A verified partial release can resume. Once replaying, inspect status and fix forward. Do not reset the inbox, restart the original writer, remove secrets or reimport a live database.

### If the receiver reports an error after release

Keep Docker running, the Worker routes and credentials unchanged, and the old mirror disabled. Do not repeat `finish` once the seed marker has been released. From a trusted copy of this directory, run the following as root.

```bash
python3 -I /opt/coolcode-reporting/cutover.py status
docker exec -i coolcode-reporting node --input-type=module < diagnose.mjs
python3 -I /opt/coolcode-reporting/cutover.py status
```

The diagnostic uses read-only SQLite connections for the running databases and the SQLite online backup API to include committed WAL changes. It uses the installed receiver code to test the seed in capture or an existing working copy in replay, and tries up to 50 pending deliveries inside a private temporary directory. It removes that directory on normal exit or a handled failure. It never contacts D1 or acknowledges a live delivery. Its output omits keys, requests, SQL text and bound values. A diagnostic failure exits nonzero. Compare the status before and after, as new arrivals can continue and the two snapshots are taken in sequence.

* If still in capture, check the seed copy, marker and working database initialization first.
* In replay, check the first failing statement or counter comparison. The expected total is the original raw count plus applied pageviews. A sample passing on the copy does not prove that the live queue is drained.
* Check the actual live phase, pending count and error again before proceeding. Never skip an event, modify the receipt table or adjust the baseline to force a match.

### Recover a blocked first replay with SQLite error 6410

The initial read-only Docker image could load the seed and accept encrypted events, then fail on its first large savepoint. SQLite needed a temporary journal. The initial receiver hid the original I/O error behind a second rollback. The replacement image sets `SQLITE_TMPDIR=/data`, keeps the root filesystem read-only and avoids rolling back twice after SQLite ends a transaction. Keep free space on the data filesystem for journals, the queue, replay, backups and growth.

Use this one-time procedure **only** on the original managed release while the first replay is blocked with zero applied and receipts, and the original seed and inbox are intact. Run the first command on a trusted checkout of this directory to compare with the failing diagnostic above. Proceed only if setting the temporary directory makes the sample pass with matching totals.

```bash
docker exec -i -e SQLITE_TMPDIR=/data coolcode-reporting node --input-type=module < diagnose.mjs
python3 -I recover_temp.py
```

Keep `replay_snapshot.py` beside `recover_temp.py`. These two files use the already installed helpers under `/opt/coolcode-reporting`. The program checks the private seed and makes an online SQLite backup under `/var/backups/coolcode-reporting/replay-*` while the receiver can still accept events. It tests the entire checkpoint queue on separate copies in an isolated container with no network. It then briefly replaces the process, using the same local image with `SQLITE_TMPDIR=/data`, data, keys, loopback port and SELinux level. The old container stays stopped under `coolcode-reporting-before-temp`. Never start it in parallel. The Worker can retry a missed acknowledgement and use its emergency outbox during this brief gap. Check that outbox after the next scheduled review.

On startup failure the helper attempts to restart the previous process on current files. If a later check fails, inspect status and keep the current receiver running. Never copy the trial or checkpoint over the live files. Arrivals after the checkpoint remain in the original inbox. Check for `live`, zero pending, no error, matching raw pageviews, verified receipts and two passing probes. Then follow the verification and paired backup steps below. Future installations and upgrades use the fixed Dockerfile. The one-time repair needs no image pull, credential changes or new D1 copy.

### Verify the handoff

After the first full review (a positive `lastReviewUtcMs`, `reviewError False` and a recent status), compare the unchanged D1 history with the frozen seed once. This extra bounded read checks for late old-writer commits. It excludes the two public snapshots, expiring event limits and editable exclusions in addition to the seven edge snapshots. If it reports a difference, keep both copies. Compare individual keys against the archived seed offline before applying a reviewed correction. No discrepancy is automatically added to a live total.

```bash
python3 -I /opt/coolcode-reporting/cutover.py audit
python3 -I /opt/coolcode-reporting/robots.py
```

## 3. Bypass Workers on browser analytics

First preserve a [paired backup](UPGRADE.md#make-a-private-restore-point) and the frozen D1 seed. Leave the browser and Worker routes unchanged through these checks.

1. If you saved the active `TOOL_REACH_KEY`, keep it. If unsure, test the saved candidate after the next successful quarter-hour review. A mismatch leaves the VPS unchanged. If there is no recoverable copy, replace the existing `TOOL_REACH_KEY` **in place** on `coolcode-visitor-api` with your saved fourth value using Secret type and deploy at 100%. Keep `REPORTING_VPS` unchanged. Never deploy a version without the reach key. Prefer a UTC day boundary for a planned replacement.
2. If rotating, record the UTC time and recreate saved owner IP exclusions under Admin → My traffic settings. Preserve all historical tables. Treat reach estimates spanning the change as non-comparable until the 48-hour and seven-day windows have rolled over. A repeated IP can look like two. Rotating does not erase raw view counts.
3. Wait for a successful quarter-hour Worker invocation **after** the latest change. It sends a fingerprint without disclosing the key. Check status. Enter the currently active reach value once through the hidden prompt. A stale fingerprint requires another successful review. If the key is already installed, skip `direct.py`. Never replace it on just one side after direct processing starts.

```bash
python3 -I /opt/coolcode-reporting/cutover.py status
python3 -I /opt/coolcode-reporting/direct.py &&
  python3 -I /opt/coolcode-reporting/check_direct.py
```

Repeat the [paired backup](UPGRADE.md#make-a-private-restore-point) with the final configuration. If only the public test failed, check DNS cache, proxy, headers and counter freshness, then rerun only `check_direct.py`.

The check uses the retired `missing` event, which exercises the intake checks without adding a view, plus a public counter check. Allow a scheduled review to run before retrying if the projected count is behind. The CLI never edits GitHub. For an older checkout still using the Worker endpoints, publish the browser change only after these pass. The switch helper is idempotent and reports zero changes on an activated checkout. Review the generated diff, run the checks and publish through the repository's normal noreply release procedure.

```bash
python3 services/reporting-vps/enable_direct.py --verified
node --test tests/*.test.mjs services/reporting-vps/*.test.mjs
python3 scripts/check_integration.py
python3 scripts/build.py
python3 scripts/check_integration.py --built
```

Verify that healthy browser requests call only `https://intake.coolcode.ca/event` and `/total` for reporting and the counter. Older tabs and pinned scripts can still reach the Worker. Both paths use the same plan, reach key, receipt store and SQLite. All delivery attempts for a new browser event share one ID. Reports, polls and authenticated Admin still use Workers. The direct public counter uses a one-minute cache of saved projections. The old counter reads only the two small D1 projections. The VPS normally refreshes raw totals and checks for bursts and distributed crawls every 15 minutes, even during D1 savings. Coverage and eligibility checks can defer an update.

## What survives errors

* The server records encrypted pending operations locally before acknowledgement. It stores an independent random event receipt and the reporting changes in one SQLite transaction. A replay after a crash cannot increment twice. The payload clears only after success. Signed Worker retries keep the original minute and receipt ID. An ambiguous failure goes to an encrypted D1 outbox, never to the old D1 counter. The scheduled job can drain 16 per quarter hour with the original receiver or up to 64 with the batch receiver. Inspect an accumulating queue promptly. Keep the reporting key unchanged while any items remain.
* A browser directly retries an ambiguous delivery once with the same random ID. After two temporary failures it can send the same event once to the Worker at `/event-backup`. It respects opt-outs and definitive rejections. No database can recover an event that never reaches durable storage. A network outage, opt-out, blocking, exhausted resources or an unavailable browser can prevent delivery. IDs distinguish retries of one message, not repeated independent page loads. A deliberate limiter rejection is not counted.
* HTTP-only crawlers are outside the browser counter. Keep the existing Cloudflare HTTP aggregates and RobotWatch evidence alongside it. A declared bot name is not identity proof, and an open without a follow-up action does not establish automation.
* Protect the data directory and configuration together. The VPS stores no raw client IP, full agent, arbitrary URL or browser cookie in the pulse tables. Apache disables dedicated vhost access logging. Review system-wide logging separately. The SQL endpoint requires a signed envelope and accepts only trusted Worker operations. The private collector key cannot read owner data or write reports. Protect the visitor key like a database credential.
* Keep an encrypted off-host backup and test restore before any reformat. See [backup and restoration](UPGRADE.md). Do not copy an active WAL file pair by hand. A disk failure can still lose changes since the last backup.

## Private robot review

```bash
python3 -I /opt/coolcode-reporting/robots.py --minutes 60
python3 -I /opt/coolcode-reporting/robots.py --minutes 360
python3 -I /opt/coolcode-reporting/robots.py --history 2027-01-01
```

Read-only local queries. The default compares the latest complete hour with the same UTC interval yesterday. Review peaks, ASNs, reloads, bot declarations, interaction coverage and approximate action IPs together. The existing detail window is 48 hours. The upgraded receiver retains pageview counts for **90 days at one-second resolution** and **730 days at one-minute resolution** by tool, navigation and automation family. This archive starts with direct traffic and includes Worker deliveries once both services send and accept these aggregates. No backfill is possible for detail never collected. Older public case archives and daily totals keep their own retention.

Monitor `status.json` age, pending rows, `reviewError`, last review, disk use and backup age independently. A local review runs every quarter hour with the verified key even if Workers run out. Public Worker projections, reference lists and outbound case publication can lag during an edge outage. D1 and Worker usage still require measurement. See the [capacity audit](../../docs/capacity-audit.md).
