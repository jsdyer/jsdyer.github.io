# Proxied HTTP requests

Cloudflare started serving coolcode.ca on December 25, 2026 at 07:09:07 UTC. This collector reads aggregate analytics after the request, outside the delivery path. It has no zone routes. It never changes how a tool loads or writes to the browser counter. A 404 qualifies by response status, even for a path nobody anticipated. The classifier helps describe that response. A category or an agent name cannot establish intent.

## Read a spike

Open **Admin → HTTP requests**, choose UTC dates and select a day. Rank hours, programs and tools by 404s. Expand a program to inspect tool totals. Under **Large files**, expand a watched file to see reported program names. File groups with an asterisk combine paths. A HEAD checks headers, a GET may return only part of a file, and bytes include response headers. HIT counts responses from cache. Other outcomes are not all origin downloads. **Data Drawer → HTTP requests** compares days separately from browser reports and GitHub repository traffic.

Robot Watch imports the last 60 eligible UTC days through its existing six-hour job. Only closed days with a further 24-hour hold can appear. The public projection excludes groups below ten and small complements. Tool labels appear only for selected automated names. These are agent claims. The existing browser reports have separate network checks. Automated checks by the operator can appear in HTTP totals too.

From the December 25 update, **CoolCode checks** identifies requests that declare one of our catalogue, delivery, maintenance or browser test names. The render and visitor checks set a dedicated user agent and keep their existing privacy opt-out. Earlier headless traffic cannot reliably be assigned to our tests. These totals are included in automation names. No name grants a reporting exemption, access or a verified identity. A deployment during a day gives partial label coverage. Do not recalculate earlier snapshots from the new names.

### Comparing HTTP requests and browser activity

**Admin → Stats & reports → Pageviews** compares both sources over the same UTC minutes. HTTP reports lag while Cloudflare finishes processing requests. Each collection interval ending on a whole minute saves the cumulative request count with the existing day update. The comparison uses the first available boundary at or after the selected start and the last one at or before the selected end. For example, if the selected hour begins at 16:03 and the available boundaries run from 16:04 through 16:54, all measures in the comparison cover 16:04 up to but excluding 16:54. No partial interval is prorated. Check the dates shown beside the comparison.

Older launch-day traffic has hourly boundaries. The first complete hour starts at 08:00 UTC on December 25. Once the earliest browser minutes expire after 48 hours, longer comparisons start on the first complete shared UTC date, December 26. Missing, incompatible or interrupted series can make the comparison unavailable. A valid interval with zero requests still shows zero.

The private `edge_days.summary` field contains only the cursor, cumulative totals and sampling indicator. `requestCuts` in the compressed record preserves those same boundaries through repairs. The collector updates both with the existing single row write. No extra per-request logging, database table, scheduled job or public feed fields are needed.

### Verified categories, error responses and Security Events

Under **Compare bot names**, search for ShapBot. The name comes from a user agent. A category such as AI Search comes from Cloudflare on the same request. An empty category is unclassified and can include automation. The category describes a purpose and cannot authenticate a specific company on its own. The category report has its own denominator because adaptive sampling can differ by query.

**Explore error responses** counts HTTP 400–599 results, including non-JavaScript requests. **Explore firewall events** counts the Security Events that Cloudflare actually exposes. They may be sampled, missing or multiple per request. The Free zone rejected custom Log actions. Do not add challenges or blocking rules for data collection. This Worker only reads existing analytics and never changes a firewall rule.

The private security view includes service, network number, referring domain, software family, status and recognised tool in separate totals. Only event records can provide those HTTP network and referral details on this plan. Drop subdomains and pool external domains seen fewer than three times per collection window under Other. Missing referrers remain Unknown. The public projection can publish the service breakdown, broad error types, verified categories and selected declared names paired with categories. It never includes event networks, referring sites or security targets. Counts of one through nine and small residuals are withheld. Robot Watch retains released days in its own history.

Each feed has independent, contiguous coverage and an exclusive cursor inside the same compressed day. Separate feed progress prevents a permission failure from erasing earlier results or stopping other feeds. A missing report is unknown. Check the status index below after rollout, credential changes or outages. Retry failures before the source retention window ends, particularly for short-lived Security Events. Never invent counts for an unavailable interval.

## Data boundaries

* Scope covers external requests for coolcode.ca and www.coolcode.ca. Cloudflare calls these eyeball requests, including robots. Requests to other hosts, browser-local cache reads and direct origin traffic are out of scope.
* The main source is httpRequestsAdaptiveGroups. Sampled estimates use the provider's counts and byte sums. Never multiply them by sample interval a second time. The built-in Analytics SQL fallback uses events.httpRequests, which lacks cache, country and method here. A limited day omits those fields until rebuilt. Neither source supplies the zone's ASN or referrer on this plan. Never infer a missing field from a separate browser observation.
* We request no IP or query field. Raw paths and user agents are classified only in memory. Store approved tool slugs, known static file names or file groups, 404 categories, broad software labels, status, cache, country, method counts and byte totals. Never log provider responses. Hourly totals and UTC day summaries have no expiry. Older days remain readable in 93-day windows.
* The first day starts at activation. Use an eight-minute ingestion delay, a two-minute alarm and smaller half-open windows for high cardinality. A full page is retried with a shorter interval. An unresolvable second stops progress rather than silently dropping traffic. A cursor and its replacement report commit together. Concurrent retries compare the previous cursor. A staged rich checkpoint protects an earlier breakdown while limited collection continues. A corrected full day replaces the limited version. Missing days remain gaps. Automatic recovery looks back 30 UTC days within the observed 31-day analytics retention.

## Browser performance and automated downloads

Open **Admin → Tool performance** for daily Cloudflare browser load sources and timing samples. Select a source to narrow the tool list. Filtered opens and first interactions cover all sources and come from an independent counter with its own cutoff. They cannot be linked to individual sources. **Data Drawer → Browser performance** shows daily trends. Current dates can be partial. Only exact public tool roots and their index pages are eligible. When a tool moves under another tool, add its original ID and the parent ID in `data/unlisted-tools.json` and regenerate the inventory. Both `/oldnews-oddities/` and `/headlinevault/oldnews-oddities/` then use the same historical label. Each HTTP request still counts once, so a redirect and the eventual successful request remain separate HTTP responses. Archived days stay intact. Entries without a parent remain outside this list. Browser reports can include automation, reloads, sampling and missing referrers.

The existing Analytics SQL binding reads events.rumPageloadEvents and events.rumWebvitalsEvents independently, on the first capture, about hourly and at UTC date close. Provider-weighted counts are used once. Browser timings are independent positive microsecond values. Each metric needs at least ten readings and two groups for a daily 75th percentile in milliseconds. Recompute from the start of each UTC day. Never average percentiles. Only allowlisted source labels with three or more external loads per tool per day survive. Keep Direct or missing, Internal and Other external as broad groups. An unavailable or truncated query retains the previous cutoff and cannot stop HTTP collection. Look for browser.until inside the owner-only packed day. No extra writes, visitor IDs or public browser fields. Never publish the packed day or combine it with a person, IP, source URL or session.

**Admin → HTTP requests** splits CoolCode checks into fixed job groups from each day's checksFrom boundary. Earlier names remain unassigned. Some checks predate the dedicated labels. The daily public projection adds aggregate bytes per qualifying program, plus eligible job labels with residual suppression. It has no individual timing or source information. Robot Watch keeps its 24-hour delay after the date closes. The directory from /radarscope/data/directory.json updates through Radar Scope's daily job. Admin → Crawler directory shows additions, edits and removals. Review changes against declared names and published ranges before modifying either classifier. New Radar listings cannot grant trust or modify counts automatically.

### Private sharing archive

The existing ArchiveClock calls `archiveSharing` separately every 30 minutes with ten minutes for ingestion. The first run reads back to the start of observed browser coverage on December 25, 2026, subject to a rolling 30-date recovery window. An independent site coverage query distinguishes a missing day from zero recorded external loads. Only paired fields on the same RUM group contribute. Use the weighted counts once. No raw event table or query parameter is requested. A capped query splits into disjoint intervals before any threshold is applied. On errors, retry without replacing a good snapshot. The latest cutoff wins and a completed day cannot be overwritten by an older result. No public endpoint reads these tables.

On an existing install apply the two additive `CREATE TABLE IF NOT EXISTS` statements for `edge_sharing_days` and `sharing_records` in schema.sql first. Keep the hourly HTTP and browser performance tables unchanged. Publish the Edge Worker with both sharing modules, then the updated Visitor Worker and Pages. Use existing bindings and the alarm. Verify the clock, daily cutoffs and owner report before relying on the backfill. The report reads consecutive windows of up to 93 days with seven extra dates for comparison. Detailed paths are limited to approved public shapes by sharing-paths.mjs. Under three daily views the only exception is an HTTPS link from an approved public jsdyer GitHub project root. This exception applies only to this separate aggregate.

For a read-only check run `SELECT day, until_ms, json_extract(summary,'$.total') AS loads FROM edge_sharing_days ORDER BY day DESC LIMIT 30`. If a date is missing, check RUM availability, the Analytics SQL binding and the existing clock. The next eligible alarm retries missing windows. Never clear a good day or fill a missing path from the unrelated counter. See [how to read the report](../../docs/site-administration.md#where-are-we-being-shared).

#### AI referral history

Before publishing the two Workers, also apply the additive table definitions for `edge_ai_sample_days` and `sharing_ai_counts` in schema.sql. The Edge Worker writes the first table. The Visitor Worker writes the second. Run `node --test tests/ai-sample.test.mjs tests/sharing-history.test.mjs` from the repository root to verify collection and recovery.

The same clock runs `archiveAiSample` with its own recovery cursor and retry time. No new bindings or timers are needed. Each snapshot covers sitewide browser observations from the start of that UTC day through the cutoff, with the first partial day starting on December 25, 2026. Check stored coverage with `SELECT day, until_ms, json_array_length(summary,'$.rows') AS sample_groups FROM edge_ai_sample_days ORDER BY day DESC LIMIT 30`. If a query fails or hits its limit after splitting, the prior cutoff remains in place. The next eligible alarm will retry.

This owner-only series counts browser navigations where Cloudflare reported a known assistant host and did not flag a bot. It groups that host into the same eight service categories as the browser bridge. Each row pairs a country code with an approved public landing path from the same Cloudflare group. Unknown countries use `XX`. Withheld paths are empty. The query omits referring paths, link parameters and identifiers. A single estimated load is visible for a fixed assistant category, without changing the thresholds for the ordinary domain report.

These estimates can include owner traffic. They cannot identify a prompt, a visitor, a tag-only arrival or a later action. An empty list means Cloudflare recorded site activity but no qualifying assistant loads. Missing dates have no usable sample. Keep this series separate from both the domain totals and the owner-excluded action counts, which can cover the same arrivals.

#### Recovering a missed browser close

If a browser query fails during the final HTTP window, the HTTP cursor can still reach midnight. The existing clock revisits up to seven closed UTC dates, starting at 00:15 UTC. It checks one date at a time, spaces catch-up checks ten minutes apart and retries an unavailable date after an hour. A completed date needs no additional analytics queries or archive writes. For a capped query the recovery pass can split each affected dataset into at most four disjoint intervals. It combines matching provider groups before calculating daily totals, privacy thresholds and timing percentiles. If any interval remains incomplete, the last usable browser reading stays in place.

After a deployment, compare the private browser's `until` with the HTTP cutoff on the last closed dates. The repair changes only `edge_days.packed` when the entire previous record still matches. The HTTP totals, signal cursors, public projection and comparison summary stay intact. Alarm storage keeps only seven dates and their next check times. No schema or binding changes are required.

### Cache trial

On December 25, 2026 at 21:18 UTC, enabled Smart Tiered Cache and one zone cache rule, CoolCode public data trial. Make only GET and HEAD at coolcode.ca with an empty query eligible for /carecompass/data/latest.json and /govtrackercensus/data/current.json. Keep origin Cache-Control (currently max-age=600) and cache keys intact. Compare recorded HITs with requests for each file, and check ETag and edition against each new publication. Bytes delivered do not measure origin transfer. To undo, disable this rule in Cache Rules, purge only these two URLs and turn off Tiered Cache in Caching if no other experiment needs it.

## Private resource history

Through **January 2, 2027 UTC**, D1 readings cover `coolcode-reports`. Starting **January 3, 2027 UTC**, they cover `coolcode-outage` for emergency deliveries and counter snapshots. Each closed day uses one source, including on retries. Keep the two series separate when comparing peaks. A missing reading stays unknown even if the other database reported activity. Worker invocations can still be available independently. See [VPS operations](../reporting-vps/OPERATIONS.md) for local SQLite measurements.

After 01:00 UTC the same clock archives one closed UTC date at a time. `edge_resource_days` retains D1 batches, read and write queries, rows read and rows written for the selected database, plus invocations and outbound subrequests for the visitor Worker. These counts include maintenance and administration. Keep them separate from account quotas and page opens. This private table supplies three rounded ratios to the delayed Robot Watch feed. The optional `allowance` object uses tenths of a percent of the daily Free references for D1 rows read (5 million), rows written (100,000) and visitor Worker invocations (100,000). A null reading stays unknown. Analytics can exceed the reference. Never interpret them as a bill, account-wide usage or work attributed to a particular caller. The allowance panel omits database IDs, raw counts and subrequest totals.

### Hourly activity and bandwidth

`time-grid.mjs` checks the 24 UTC hours against the complete daily HTTP report and saves one versioned summary inside the existing `edge_trails.runs` JSON. The normal release delay still applies. No extra per-visit writes or new tables are needed. Keep the residual checks on HTTP counts, named requests and checks. A hidden cell stays blank. Daily response bytes include cached responses, and do not measure transfer from GitHub. The separate hourly check count starts with the first complete date under this collector, January 2, 2027 UTC.

For recovery from an existing closed archive, call `await backfillTimeGrid(archiveDb(env), 'YYYY-MM-DD')` from a private maintenance session for one date at a time. Never expose a route for this function. It requires a sealed report and existing trails, validates the projection and updates just the missing grid if the inputs are unchanged. Recheck the date on “retry”. December 26–31, 2026 were recovered this way. Run `node --test tests/cloudflare-time-grid.test.mjs tests/cloudflare-allowance.test.mjs` from the repository root.

The collector considers the last seven closed dates. Backfill steps are ten minutes apart. Missing groups remain NULL and are retried after six hours within that window. A completely unavailable day has no row. A complete measurement takes one archive row. An incomplete date can receive one more write to fill its missing group. Completed observations never expire or get overwritten.

The SQL binding lists up to 64 distinct database IDs for the day in memory. Only a match to the SHA-256 digest of the selected database’s lowercase UUID permits a query for database totals. No IDs are saved. For another change, add the verified digest with a new UTC boundary in `resource.mjs`. Preserve earlier mappings for catch-up. Update the synthetic fixture in `tests/cloudflare-resource.test.mjs` and the RobotWatch allowance labels and CSV source together.

## Googlebot rechecks

Only the private inspection planner uses `GET /private/inspection-hints` on the edge history Worker. It reads up to 72 hours in four-hour windows ending eight minutes behind UTC. It looks for a canonical host GET, Cloudflare’s verified search crawler category, the web Googlebot classifier and an HTTP 2xx or 304 response. The reply carries a SHA-256 path digest, latest visit minute and HTTP status per matching path. No browser receives this feed. No IP addresses or query strings are requested. Paths are matched privately against the active inspection inventory. A path match changes scheduling only. Adaptive sampling and the lookback limit can miss visits.

For initial setup or rotation, generate a new dedicated key of 32 random bytes encoded as 64 lowercase hex characters. Set the private coolcode-admin Actions secret `INSPECTION_HINT_KEY` to that string. Set the Worker secret `INSPECTION_HINT_DIGEST` to the lowercase hex SHA-256 digest of the ASCII string without a trailing newline. Use secret input channels and keep both values out of logs. Preserve existing bindings, the Durable Object class and schedules during content updates. Check that unauthenticated GET returns 404 and that the private inspection workflow in preview mode reports a ready feed without reserving calls. A missing, truncated or unavailable feed falls back to the regular inspection sample.

## Probe Watch

[Read the charts and data notes](https://github.com/jsdyer/robotwatch#probe-watch). Collection uses passive Cloudflare analytics only. The HTTP archive works without browser events or JavaScript. It does not put a Worker on incoming CoolCode page requests.

* Apply the idempotent `edge_port_days` statement in [schema.sql](schema.sql) to the active archive database before the content update. Use the existing zone analytics token, bindings and alarm. No visitor service or VPS upgrade is needed.
* From 2027-01-01 UTC, [probes.mjs](probes.mjs) reduces the existing HTTP groups to one of 20 path patterns per matching request. Keep its ordered rules and version in sync with the Robot Watch validator and chart. The input includes all response codes. An interrupted interval leaves a gap. Only completed five-minute intervals enter the totals. The open interval and private counts travel in the existing compressed `edge_days` checkpoint. The delayed feed draws only from the sealed and checked public projection in `edge_trails`. This adds no per-visit queries or writes.
* [ports.mjs](ports.mjs) separately reads one closed UTC date per normal daily cycle, including a bounded catch-up and retries. It groups HTTP Host suffixes by minute on the apex and www, omitting 80 and 443. It rejects capped responses. Only numeric counts and suffix totals survive in one private archive row per day. After five consecutive dates in a fixed block starting December 26, a single update saves a releasable summary. Only the last day has this field. Its public release follows the normal delay. Never infer a destination socket or sender from Host text.
* The delayed trails feed reads block summaries by date. If either optional series is absent or invalid, preserve the other studies and leave a gap. Never reclassify historical data under changed rules without marking the method change. The GitHub Robot Watch archive also includes separately recovered December dates. Leave those in place during refreshes.

Check the alarm and the last few rows after upgrading. Empty windows are expected while a block is still in progress.

```sql
SELECT day, sampled, requests, peak_distinct, published IS NOT NULL AS sealed
FROM edge_port_days ORDER BY day DESC LIMIT 6;
SELECT day, until_ms, limited FROM edge_days ORDER BY day DESC LIMIT 2;
```

```sh
node --test tests/cloudflare-probes.test.mjs tests/cloudflare-ports.test.mjs
```

## Deployment and recovery

The Worker is coolcode-edge-history. Use services/cloudflare-edge/worker.mjs as the entry module and include archive-db.mjs, collector.mjs, history.mjs, inspection-hints.mjs, browser.mjs, sharing.mjs, sharing-paths.mjs, labels.mjs, signals.mjs, resource.mjs, worker-study.mjs, inventory.mjs, airport-order.mjs, airport-listed.mjs, sweeps.mjs, probes.mjs, ports.mjs, trails.mjs, time-grid.mjs, studies.mjs, behaviour.mjs, patterns.mjs, sequences.mjs, http-cases.mjs, salmon-reference.mjs and directory-reference.mjs in that folder, plus admin/http-case-model.mjs, metrics/referral-site.mjs and metrics/referral-suffixes.mjs at their original paths. Upload all the listed files as ES modules with paths relative to the site repository root. Use compatibility date 2026-11-19. Keep existing secrets on any settings update. Use a content-only upload on subsequent code updates. Check the downloaded modules against the checkout.

For a database created before the comparison was added, check `PRAGMA table_info(edge_days)` before deploying. Only if the `summary` column is missing, run `ALTER TABLE edge_days ADD COLUMN summary TEXT` once. The next main collection updates the open date and recovers available hourly boundaries. Existing rows stay intact. A row without a current summary is unavailable for comparisons and remains readable in the HTTP archive.

1. The active archive holds the tables in [schema.sql](schema.sql). The edge collector and the Visitor Worker’s owner-only `GET /admin/edge` must use the same archive. For the handoff, preserve the original D1 binding `ARCHIVE` and follow the steps below. Use a verified copy of the existing data. Creating empty tables would lose the saved checkpoints.
2. Set the analytics binding ANALYTICS_SQL and the plain-text variable ZONE to the Cloudflare zone ID for coolcode.ca. Set ZONE_ANALYTICS_TOKEN as a Worker secret with Analytics Read for that zone only. It is never sent to the browser. To rotate, replace this secret in Worker settings and verify a zone heartbeat before retiring the previous credential.
3. On creation only, register ArchiveClock as a new SQLite Durable Object class with migration tag edge-clock-1. Bind CLOCK to that class on the same Worker. No cron slot is required. Enable the workers.dev URL, with previews off. GET https://coolcode-edge-history.jeffdyer.workers.dev/public/crawlers to arm the singleton timer. The scheduled Robot Watch importer also checks the timer. The public GET only returns the redacted projection.
4. Retain the private inspection settings and all analytics bindings. The Cloudflare Analytics SQL and GraphQL queries stay on Cloudflare. The database switch changes where the collector stores results and where the six public feeds read them.

### Move the HTTP archive to the reporting VPS

This switch affects `coolcode-reports` only. Keep `coolcode-robotwatch`, `coolcode-provider-health` and `coolcode-beacons` in place. Use the same handoff window as the [reporting service](../reporting-vps/OPERATIONS.md). Never rerun the browser migration.

| Plain-text `STORAGE_MODE` | Scheduled archive work | Public feeds |
| --- | --- | --- |
| Unset or `d1` | Existing D1 binding `ARCHIVE` | D1 |
| `paused` | Re-arm the same alarm. All collection and stored cursors wait. | Read sealed D1 snapshots |
| `vps` | Signed operations against `operations.sqlite` | Read sealed VPS snapshots |

1. Stage the updated Worker modules with the current D1 binding. The owner sets **REPORTING_VPS** privately on **coolcode-edge-history** using the existing Visitor Reporting value, including the URL and key. The format is `https://intake.coolcode.ca/coolcode-intake/v1#<64 lowercase hex characters>`. Keep the value out of Git, shell history and support transcripts. The RobotWatch reader key cannot write this archive. Setting the secret alone leaves the old clock active.
2. Set `STORAGE_MODE=paused` for the final copy. Let in-flight activity finish. Check that the D1 heartbeat and HTTP cursor stop moving over a full two-minute alarm interval. Retain the Durable Object namespace and its state. Coordinate the freeze of the other writers before verifying the final copy. Include all `edge_*` rows, both private sharing tables, the case evidence and partial checkpoints. Keep the pause short because upstream history has limited retention.
3. Once the VPS has the verified `operations.sqlite` and its receipt, activate `STORAGE_MODE=vps` with the corresponding Visitor and RobotWatch readers. This sends signed operations to the existing reporting endpoint. A missing secret, an invalid mode or a failed VPS request cannot switch a VPS writer back to D1. The HTTP checkpoint and its dependent changes commit together. Large sharing backfills can span multiple requests, each preserving complete days and enforcing later cutoffs.
4. Check the [public crawler feed](https://coolcode-edge-history.jeffdyer.workers.dev/public/crawlers), the delayed RobotWatch import and the private HTTP history. Compare two VPS readings about 130 seconds apart. Expect a moving heartbeat, an HTTP cutoff about eight to ten minutes behind UTC when caught up and no advance in the old D1 clock. Catch-up alarms can run 20 seconds apart. Preserve the frozen source for verification.
5. During an outage the next alarm checks the last committed cursor again. Failed public reads return an uncached 503. Keep the prior published history and repair connectivity or restore the latest verified VPS backup. After the first VPS write, reverting to D1 or switching back to the staging mode would expose stale data. Reconcile any newer rows before a deliberate reversal.

Run this read-only check as root on the VPS. It prints only aggregate times and clock state.

```sh
python3 -I - <<'PYTHON'
import sqlite3
db = sqlite3.connect('file:/var/lib/coolcode-reporting/operations.sqlite?mode=ro', uri=True)
db.execute('PRAGMA query_only=ON')
db.execute('PRAGMA trusted_schema=OFF')
for sql in ("SELECT datetime(tick_ms/1000,'unixepoch'),result FROM edge_clock",
            "SELECT day,datetime(until_ms/1000,'unixepoch'),limited FROM edge_days ORDER BY day DESC LIMIT 2"):
    for row in db.execute(sql):
        print(*row)
db.close()
PYTHON
```

A healthy zone collection reports `zone`. A `limited` or `no_secret` result means Cloudflare Analytics SQL supplied the fallback data. Check token permissions for `permission` or `http_403`. Check the source query and bindings for `fields` or `sql_failed`. Never clear an existing day to repair it. These additional queries work against the active archive.

```sql
SELECT day,datetime(through_ms/1000,'unixepoch'),status FROM edge_signal_state ORDER BY day DESC LIMIT 5;
SELECT day,rows_read,rows_written,invocations,subrequests FROM edge_resource_days ORDER BY day DESC LIMIT 7;
SELECT datetime(tick_ms/1000,'unixepoch'),result FROM edge_clock;
SELECT day,datetime(until_ms/1000,'unixepoch'),limited,length(packed),
       json_extract(summary,'$.until')=until_ms AS comparison_current
FROM edge_days ORDER BY day DESC LIMIT 5;
```

Monitor VPS disk headroom, WAL growth and off-host backups of the operations database. No scheduled purge exists. Retain the release projection for the Robot Watch import horizon. Keep private data out of public repositories.

## Changes and checks

Run these commands at the site root. Regenerate after changing the catalogue, missing-page logic, recognized browser agents, shared assets or reviewed file inventory. Ship the collector before the UI. Keep prior file labels when adding compact alternatives. New public program names need a corresponding Robot Watch importer review.

```sh
python3 services/cloudflare-edge/generate_inventory.py
python3 services/cloudflare-edge/generate_inventory.py --check
node --test tests/cloudflare-edge.test.mjs tests/cloudflare-edge-vps.test.mjs tests/cloudflare-studies.test.mjs tests/cloudflare-resource.test.mjs tests/admin-edge.test.mjs
node --test tests/cloudflare-search-crawl.test.mjs tests/search-crawl-model.test.mjs
python3 scripts/check_integration.py
python3 scripts/build.py
python3 scripts/check_integration.py --built --deployment
python3 scripts/check_live_registry.py
```

### How crawlers discover content

From the first interval recorded after installation, the private packed day carries a separate `discoveryFrom` and a list of `discovery` groups. Each request contributes once per interval to a fixed address shape and a reported program group. Compare site maps, crawler rules, tool front pages, deeper pages, assets, data files and the short addresses seen in Lake Profiles and Planet Papers 404s. Short address groups describe syntax only. They do not establish which link was followed, the order of requests or a crawler’s identity. Unknown traffic can include browsers and robots. The public projection excludes these groups. This uses the same analytics results and database update as the daily HTTP totals. The new fields add no requests or row writes per visit.

### Search crawler activity

The private [Googlebot & search crawlers panel](../../docs/site-administration.md#googlebot-and-search-crawlers) reads `searchCrawl` from `edge_days.packed` through the existing owner-only `GET /admin/edge`. The main HTTP query adds `verifiedBotCategory` alongside `datetimeMinute`. Only rows marked **Search Engine Crawler** qualify. Match the software name on that same row and keep Googlebot Image, Video and News separate from web Googlebot. The category cannot establish ownership of the source IP.

Each UTC day keeps family totals with separate breakdowns by hour and approved tool ID. The `site` group covers requests outside recognised tools. Each request contributes to one address group and one response group. Per tool, `last` records the latest observed request minute and `lastFront` the latest successful front page GET minute. No raw paths, user agents or client addresses enter this breakdown. Keep it out of the public Robot Watch projection.

Coverage starts at the first qualifying measurement. The elapsed time from `from` up to but excluding `until`, less `gapMs`, gives measured time. A successful grouped query with no matches records zero. Missing dimensions or a fallback to simpler GraphQL or SQL leave coverage unknown. Older totals cannot reconstruct which tool and response belonged to a verified search request. Treat sampled counts as estimates.

For launch, a one-time read of Cloudflare’s grouped analytics supplied the earlier intervals from 2026-12-25 07:09:07 UTC up to 2026-12-27 19:04 UTC. It selected the search crawler category directly and applied the same family, tool and response classification. The scheduled collector starts at that boundary. Sampling and interval lengths can produce small differences from the independent verification report.

If restoring an interval, use half-open UTC ranges and split queries before the provider's row limit. Check all three dimensions of the result by reconciling each family's totals with its hourly and tool rows. Only append missing coverage. Match the original packed value and cursor in the update, then verify that the previous counts, public report and summary are unchanged. Never add overlapping estimates together.

Use the [content-only Worker update](#deployment-and-recovery) before publishing Admin through Pages. Keep the existing bindings, table and alarm. Verify that the next private day update advances `searchCrawl.until` and that request totals reconcile with both breakdowns. If the HTTP cursor advances alone, check access to both grouping fields even when the heartbeat reports `zone`. Keep the previous measurements and allow collection to resume. Run the collector and model tests above together when changing labels or fields.

### Can we see a crawler moving through a directory?

Open HTTP requests → Crawler runs in Admin or private Data Drawer. The optional detector reuses the HTTP query and adds a UTC minute dimension. There is no page script, per-request Worker or extra row per request. A full query can split into shorter intervals at the provider limit. A rejected minute field triggers a retry of the original rich query. Missing intervals break runs and can leave partial days.

* A run needs at least five different record pages or data files in each of 3–20 consecutive minutes, at least 100 across the window, and at least half as many distinct records as requests. This is a research threshold. It says nothing about service disruption, common ownership or intent.
* Only known indexing programs, approved tools and successful HTTP GETs count. Up to six groups per minute advance. Each active group uses 4,096 temporary slots. Different paths can occupy the same slot, so the counts are conservative lower bounds. The fixed Flight Weather directory has one slot per known record. Its order comparison requires non-overlapping, increasing ranges for each consecutive minute. New or reordered records may be missed. Compare against the December 25 reference in airport-order.mjs, never the current sort order.
* Each UTC day keeps up to 30 highlights, one per name and tool, preferring ordered runs, then wider coverage. Working windows clear at day close. A single additional daily write stores the eligible projection with the same cursor guard. Private tools can see in-progress results. No change to the public browser counter.
* The original /public/crawlers feed is unchanged. /public/trails adds redacted daily highlights subject to the same UTC date hold, matching published name and tool totals and residual checks. If a reviewed replay is available for the December 25 MirendilBot case, the endpoint verifies an exact content digest and the published Flight Weather count before release. The private upload contains only public ordinal numbers, grouped request counts and directory facts. Do not put the unreleased replay or any private investigation file into a public repository. Normal daily writes leave this reviewed field intact.

Expand a run in private Admin to inspect its UTC start and minute counts. When the fixed airport order matches, the private day keeps the directory positions for each minute so a subsequent review can reconstruct the chart. For other runs it keeps only counts. Sitewide 429 and 5xx responses cover the same minute buckets. They may be sampled and cannot attribute disruption to a particular program. Absent impact observations are unknown. The public run list never includes this evidence. The airport case is a separate, approved release.

### Six experiments, one delayed archive

Compare [Robot Watch](https://coolcode.ca/robotwatch/#experiments) against [Observatory](https://coolcode.ca/observatory/#experiments). [The field cards](../../docs/crawl-study.md) describe the assignments. Keep the two airport lists pinned to 2026-12-25. Every airport in the sitemap also had a directory link. Only non-closed records with an ICAO or IATA code qualified, so the original comparison mixes discovery with airport characteristics.

* The existing timer checks the public edition and robots rule on launch and at roughly four-hour intervals. It marks late starts, gaps of more than five hours between checks, missing end checks and edition transitions as partial days. The changed flag records either a transition or a gap. Missing confirmation leaves the cards unavailable. An edition is an observed example date, not evidence that a crawler saw the revision or the latest robots rules. Allow time for robots caches.
* Shortly after 00:10 UTC, two independent path filters collect successful external GET requests on the two site hosts for the preceding UTC day. A saturated result splits into smaller half-open intervals. At most five queries per collection run on a tick, with an unfinished queue saved privately. The timer retries recent gaps for up to seven days, subject to provider availability. Failed queries never turn into measured zeroes.
* A separate private collection saves minute counts of GET and HEAD responses for the crawler rules, root and pages sitemaps, airport sitemap, airport directory and study index. Only the six fixed labels, declared name, minute, method and status remain. This includes cache validations. Compare earlier observations with later page requests while allowing for an old copy of a map, parallel work and missing samples. These counts never join the public report.
* In addition to the normal indexing names, this study distinguishes KeenableBot and SemrushBot. All names are unverified claims. Keep the KeenableBot and SemrushBot labels separate from the existing traffic series. Cloudflare can sample the results. Distinct means different reference records seen in this query, and requests are the provider counts. Order considers pairs of distinct cards whose first observations fell in different minutes, with at least ten pairs and ten cards.
* The private database retains compressed minute counts per ordinal, group and name, including small counts. There is no scheduled deletion. No raw URLs, IP addresses or identifying headers enter the study tables. The public summary is sealed at close. It needs at least ten different records in a group to display a positive count. A zero needs qualifying evidence in the same domain of observation (airports or cards). An omitted cell is unknown. Use the daily query only with the measurement rules in that version.
* GET /public/studies returns the last 60 eligible days after one further UTC day. Robot Watch preserves the validated results permanently in its six-hour import, then exports the separate data/studies.json file used by both tools. If a gap outlasts the feed, recover only the delayed published columns using the Robot Watch validator. Never publish the packed rows. No Worker route, counter change or additional scheduler is needed.

Check the private archive after deployment with these queries.

```sql
SELECT day, edition, changed, datetime(first_ms/1000,'unixepoch'), datetime(checked_ms/1000,'unixepoch')
FROM edge_study_editions ORDER BY day DESC LIMIT 7;
SELECT day, length(packed), published IS NOT NULL AS closed, datetime(captured_ms/1000,'unixepoch')
FROM edge_study_days ORDER BY day DESC LIMIT 7;
SELECT day, length(packed), finished FROM edge_study_sources ORDER BY day DESC LIMIT 7;
```

### Following crawler behaviour over time

[Robot Watch](https://coolcode.ca/robotwatch/#behaviour) compares names and [Observatory](https://coolcode.ca/observatory/#behaviour) follows one through time. Their earlier field experiments remain separate. The new panels share [one archive](https://coolcode.ca/robotwatch/data/behaviour.json). Keep the ordinary counter, tool rankings, routing, robots rules and measurement registry unchanged.

* The existing clock conditionally checks the public browser catalogue every 30 minutes. The first successful check establishes the baseline. The additions table stores only new approved IDs and the UTC minute of observation. Reappearing IDs keep their original start. Discovery times measure the delay to the first published successful homepage GET since that check. The same name needs ten successful GETs to that tool on the same day. Private evidence includes earlier small groups. One qualifying result per tool, name and day lets the reader compare first observations through any end date.
* The timer checks completed four-minute intervals after eight minutes of reporting time. During catch-up, each query covers up to ten minutes of the current date. From 00:15 UTC it completes the previous date using the same cursor and revisits missing closed days independently of the main HTTP series. It retries missing days for seven days. Each pass uses up to four analytics queries per date. At 5,000 groups the job replaces the full interval with two smaller intervals and never ingests the truncated result. It saves its compressed observations and pending work together. A failed pass retries. A single saturated second fails closed. Finished projections are immutable. Missing days stay missing. No extra code or write runs when a visitor opens a page.
* The study uses the two site hosts and the same named crawlers as the field experiments. These are reported names. HTTP status totals include every method. Redirects cover 301, 302, 303, 307 and 308. Successful downloads are GET requests with status 200. Group them by path ending for HTML (including a trailing slash), JSON (including GeoJSON and JSONL), CSV (including TSV), XML (including RSS and Atom) and other. Transfer includes headers. Independent queries can differ due to sampling.
* For Flight Weather, Gambling Regulator Watch and Lake Profiles the fixed directory references contain the December 25, 2026 airport, operator and fish stocking records. The directory paths use their public slugs. The reference marks the matching sitemap subset and assigns a position to each page. Validate every match by exact path. Store only position, reported family, UTC minute and count for successful requests. Estimated repeats subtract observed distinct records from weighted hits. Sampling can inflate this difference. Overlap is the distinct intersection with yesterday under the same name. A gap flag requires at least 100 distinct unlisted records and zero listed. There is no assumption about intent or the page that supplied a link.
* Feed checks count GETs and HEADs at /latest/feed.xml, /news/feed.xml and /field-notes/feed.xml regardless of status. Multiple requests in the same minute count toward volume but give a single timing observation. Median gaps in minutes require ten active minutes. The hour bins include zeroes and withheld cells.
* Suppress names and positive groups below ten and check remainders within partitions. A missing day, a withheld count and a measured zero have different meanings. Public handlers only read the public projection. The /public/behaviour endpoint waits a full day after UTC close. The 60-day feed is a transport window. Robot Watch keeps every validated release in Git via the existing six-hour job. There is no automatic deletion from the archive. Monitor capacity and export private records before approaching storage limits.
* The December 25 case is separate. The private evidence contains counts and ordinals across nine directories for two names, including the small groups. The reviewed public comparison uses the end minute of each group of at least ten first-seen records. It contains no visitor identifiers. Keep its exact digest in both behaviour.mjs and the Robot Watch comparison validator. The case also requires the delayed MirendilBot HTTP release. Never commit an early copy or use the private supporting evidence as the public payload.

#### Refresh and release

1. Apply the additive definitions from edge_behaviour_days through edge_pattern_cases at the end of schema.sql to the active archive database. Upload the existing Worker module graph plus behaviour.mjs, patterns.mjs, sequences.mjs and directory-reference.mjs, keeping the module paths and the current bindings, including the secrets and ArchiveClock namespace. Do not add a zone route or a new timer.
2. In the hub run `node --test tests/cloudflare-behaviour.test.mjs tests/cloudflare-studies.test.mjs tests/cloudflare-edge.test.mjs` and the integration checks above. In Robot Watch run `python3 scripts/behaviour.py --check-only` and use its normal Pages workflow. Deploy both readers after the feed is reachable. To change the groups or add a tool, introduce a reference version with its own denominators in the collector, validator and readers. Preserve the current positions and earlier editions. Never regenerate a historical reference from today's sitemap.
3. Check the baseline and the most recent checkpoint. A growing private row with a null public column means collection is still running. An empty public response is expected during the hold. A completed day with missing public data after the hold needs a check of the six-hour import. Recover old days beyond the feed window only from validated, delayed published columns.

```sql
SELECT datetime(observed_ms/1000,'unixepoch'),json_array_length(additions)
FROM edge_catalogue_arrivals ORDER BY observed_ms DESC LIMIT 5;
SELECT day,datetime(captured_ms/1000,'unixepoch'),length(packed),published IS NOT NULL AS ready
FROM edge_behaviour_days ORDER BY day DESC LIMIT 7;
SELECT day,length(reviewed) FROM edge_comparisons;
SELECT day,study,length(packed) FROM edge_case_evidence;
```

#### Reading a return interval

The private record carries forward the last observed UTC minute for each known directory position and reported name. A missing archive date resets this calculation. For every record seen today, use the time since its preceding observation on an earlier day, or the gap between the first two active minutes today when no prior observation is available. Publish the median rounded to minutes only with at least ten different records contributing, one interval per record. Multiple requests in a single minute cannot supply that interval. Compare with yesterday’s overlap for a second perspective. The readers can flag a wider discrepancy even with some listed hits when at least 100 unlisted records appeared and unlisted coverage exceeded listed coverage by at least 30 percentage points.

When all positive hourly feed counts are withheld, a second partition may show six four-hour groups. Those groups pass the same threshold and remainder checks. A redirect share can appear as a ten-percentage-point interval if the exact count is withheld, there are at least 1,000 requests and all possible small residuals yield that same interval. The first in-progress collection retains its original five file groups. Starting with the next collection, documents, spreadsheets, compressed archives and database downloads are split out of other. Prior days remain usable without the optional measurements.


#### Private crawler studies

[Admin → Crawler behaviour](https://coolcode.ca/admin/#crawler-behaviour) uses the authenticated visitor service. Apply the additive `edge_behaviour_private` definition before uploading either Worker. The existing ArchiveClock timer writes a small daily summary when the checkpoint advances. A separate version stamp tracks the previous sealed day for overlap. The summary can be recovered from the latest checkpoint after an interrupted write. Public endpoints never consult this table. Earlier closed days keep their published counts.

The owner view includes single requests, exact hourly feed bins from the sample, median spacing from two active minutes, return intervals from one eligible record, and tool arrivals from the first observed successful homepage GET. Never infer a deliberate omission from missing pages. Check the coverage boundary before comparing partial days. If ingestion falls behind, inspect the last alarm and compare the collection time with the exclusive end of the saved window.

```sql
SELECT day,datetime(captured_ms/1000,'unixepoch') saved,
       json_extract(summary,'$.through') through,json_array_length(summary,'$.bots') names
FROM edge_behaviour_private ORDER BY day DESC LIMIT 7;
```


### Recognizing recurring crawler patterns

[Robot Watch](https://coolcode.ca/robotwatch/#patterns) keeps the public case files and dated matches. [Observatory](https://coolcode.ca/observatory/#patterns) compares the last 14 selected UTC dates. Both use the delayed Robot Watch archive. The [source feed](https://coolcode-edge-history.jeffdyer.workers.dev/public/patterns) contains up to 60 days of automatic results and the approved cases. A date first becomes eligible at 00:00 UTC two calendar dates later. A study spanning dates uses its final date. Allow time for the six-hour Robot Watch import and Pages deployment.

The behaviour collector reuses its existing analytics rows and private checkpoints. Rules checks retain active UTC minutes per reported name. For homepage comparisons it retains successful root and record counts in fixed UTC quarters of an hour. A maximum of ten numeric record position or path buckets establishes a lower bound on distinct records. Bucket collisions can hide a match. The counter receives no new requests or writes. The archive timer evaluates closed dates hourly, skipping completed dates. Every closed date gets a permanent row, including dates without matches.

1. The boundary check uses the first 594 Manitoba records in the Lake Profiles stocking directory and the remaining 2,125 Ontario records. At least 80% of the first group and at most 5% of the second must appear under one name.
2. The sitemap check requires at least 90% listed and at most 5% outside on one of the three frozen directories. Both coverage checks use distinct successful GETs. Report the total distinct pages and round the difference down to a ten percentage point band.
3. The timing check uses GET and HEAD requests for robots.txt at any status. Require ten distinct minutes that UTC day, median spacing of at least five minutes and at least two thirds of gaps within 10% of the median or two minutes, whichever is larger. Report active minutes and the rounded median.
4. The route comparison uses successful HTML GETs of the three tool roots and frozen records, plus Planet Papers, Lightkeeper and Import Trail roots and matching record paths. Both names must have at least 50 such requests during the same 15-minute block. One sends at least 90% to the root. The other sends at most 60% there and reaches at least ten observed record paths. Keep the busiest qualifying block per ordered pair and tool. Report combined requests and the difference in root shares rounded down to a ten percentage point band. Queries are omitted.
5. Near-continuous activity requires at least 720 active minutes and requests in at least 99% of all covered minutes. One request in a minute has the same weight here as several thousand.
6. Paired pauses require two complete silent intervals lasting 45–120 minutes, within five minutes of each other. Require 30 active minutes before, between and after them, with the second resumption on the match date.
7. Page and file roles require at least 20 requests per name that UTC day. At least 80% of Baiduspider requests must target a trailing slash or .html, and at least 80% of Baiduspider-render requests must target .js, .mjs or .json. The signal reports the combined count and the difference in page shares rounded down to a ten point band. Fetching a script cannot establish execution.

Rules 5 through 7 use all methods and statuses. Starting during December 26 UTC, the private daily checkpoint also retains minute totals per recognized name and file categories for the pair. The first two timing comparisons use up to 24 hours ending at the checkpoint. Omit incomplete minutes, stop at a coverage break and use the previous date only when sealed. At the final checkpoint they use the UTC date itself. The first date is partial. Earlier reviewed studies have their own exact observation windows. Only the new rules may additionally publish signals for meta-webindexer, SERankingBacklinksBot, Baiduspider and Baiduspider-render. The private arrays stay out of both feeds.

#### Comparing request sequences

Starting partway through December 27 UTC, the behaviour query groups by second. We still roll up the original minute and daily observations. Denser queries can split into more pages. No new timer, request route, database table or per-visitor write is required. The new private state lives in the compressed daily checkpoint. It includes observed gaps and their preceding status, burst sizes and boundaries, passes through known child sitemaps, per-minute redirect pair counts and short windows for continuity. A 15-minute tail of counts lets us measure activity before an error. We use numeric buckets to compare nearby paths. A collision, shared name, tied timestamp or sampling can affect pairing. We never store raw path strings, queries, addresses or agent strings in this state.

8. A return after an error needs a 4xx or 5xx response with 20 requests in the 900 seconds ending at that second. The next request under the same name must arrive 900 to 21,600 seconds later. A successful request or conflicting status in the same second disqualifies that error. Keep the longest wait ending on the match day. An error cannot establish why a crawler paused.
9. A batch ends after over two minutes without requests. Require three completed bursts of 40 or more requests each, with the largest at most 110% of the smallest. Report the largest qualifying group and its total, breaking ties by volume.
10. A pass begins with a successful GET of the root sitemap. Require 20 distinct registered child sitemaps and over two minutes of sitemap silence to close it. A repeated finish requires a child seen in the final second of at least two passes. Multiple children can tie. Count each pass once in the strongest group and sum its distinct child counts. The editorial chart separately identifies the furthest position reached in the catalogue at the time.
11. At least 50 observed GET redirect groups on tool paths without a trailing slash must have an 80% match rate. Match one successful GET with a slash per redirect under the same name in the same or next two seconds. Use 301, 302, 303, 307 and 308. Group counts here precede sample weighting. Report the lower ten-point band. The historical case also included non-tool pages.

Use contiguous coverage only. The previous sealed date can supply overnight context, including pending pair windows. Matches are computed when observations resume or windows close. Keep the first date partial and exclude earlier dates from these four rules’ monitored totals. Public matches may additionally name MJ12bot and AhrefsBot for these four checks only. Older rules retain their existing lists. Confirm all modules including `sequences.mjs` are present when deploying the collector.

Treat gaps as missing evidence. Counts can be weighted. A match documents a pattern under a reported name. Neither an operator nor a cause can be inferred. The launch dates are partial. Where available, a one-time reduced supplement covers earlier disjoint checks and record totals from the initial investigations. It stays in the private archive. The detectors use no additional GraphQL queries and never send supplementary records to the public endpoint.

#### Comparing directories, tool demand, timing and internal checks

The next four checks start December 28, 2026 UTC. Directory records and completed sitemap passes cover the available day from midnight. The first date for tool concentration and browser tasks begins partway through that day. The daily behaviour checkpoint stores the start and marks this date partial. There are no new per-view writes, scheduled jobs or raw identifiers.

12. An outside-sitemap observation needs 100 distinct successful GETs for different records outside the frozen directory sitemap and zero listed records. The metric is unlisted coverage rounded down to a ten-point percentage band. A later listed record ends a provisional match. The pages could have been found through older indexes or links.
13. Tool concentration needs at least 1,000 estimated requests to a single registered tool and at least 80% of requests for that name during the observation period. Count all methods and statuses, including assets. The public calculation withholds positive remainders below ten. Only approved tool IDs are stored. Query parameters, raw paths and agents are discarded.
14. The clock uses the same completed passes as rule 10. Look for three or more consecutive starts on one UTC date where all intervals fall within 60 seconds of a common whole-minute interval between 5 and 720 minutes. Prefer the longest sequence and then the smallest total deviation. This describes the observations, without assuming that every scheduled pass was recorded. The clock and outside-sitemap rules can show SeltzSitemapFetcher in addition to rule 10’s names.
15. A high share of internal browser traffic requires at least 10,000 task requests and 40% of all CoolCode checks during the observation period. The task and other groups use the HTTP archive's own declaration classifier. The metric for rules 13 and 15 is the share rounded down to a ten-point percentage band. A browser task can fetch many files. A time cluster can include several runs. The browser experiment uses a separate Cloudflare minute sample and groups adjacent activity until at least two entire silent minutes separate it.

Match cards use the existing review and release process. Save each reviewed projection as compact JSON in edge_pattern_cases, pin its checksum in both Workers and the Robot Watch importer, and verify the delayed build with a future test clock before publication. Preserve any already released rows. Keep the shared watch-charts files identical across Admin and Robot Watch.

#### Following matches before release

[Admin → Crawler matches & replays](https://coolcode.ca/admin/#crawler-patterns) can show the fifteen reviewed replays and detector results as soon as the authenticated visitor service reads them. The existing clock collects traffic at four-minute boundaries with eight minutes for reporting. A refresh can show the same checkpoint twice. Each new checkpoint updates one private row for its date. There are no additional analytics queries or writes per visitor.

The six private behaviour studies and fifteen private checks recognize additional declarations from the first capture after the December 26, 2026 update. Treat that UTC date as partial for the new names. Earlier captures keep their original classifications. The additional names are SERankingBacklinksBot, ExaSearchBot, Baiduspider-render, Baiduspider, SeltzSitemapFetcher, SofyaBot, Reflectionbot, PetalBot, YandexBot, MJ12bot, AhrefsBot, YouBot, GoogleOther, ChatGPT-User, meta-webindexer and meta-externalagent. DuckAssistBot stays in the existing DuckDuckGo group. The collector ignores contact URLs and gives existing classifications priority. Names can be copied and user-triggered fetches can appear here.

To add another private declaration, check the existing classification first. Add an exact token to `ownerOnlyFamilies` in `patterns.mjs` and update the visitor service's pattern allowlist and tests in the same release. Deploy the reader before the collector. Keep `studyFamilies` and the earlier experiments unchanged. Test that the private behaviour and pattern reports accept the label and that published reports omit it even when counts exceed their thresholds.

The collector evaluates the fifteen rules at each checkpoint. For example, a name that initially reaches only Manitoba records may visit enough Ontario pages later to fall below the required difference in coverage. The original match stays in the owner archive with its last qualifying figures and `active` set to false. If it qualifies again that day, the rule, tool and reported name or ordered pair identify the same match. The collector updates its figures and keeps the first qualifying checkpoint. Public results still come exclusively from the separate closed-day calculation.

`firstSeen` and `lastSeen` give the exclusive coverage boundaries of the first and latest saved checks that qualified. These times describe the checks. They cannot establish when requests arrived or how long the crawler was active. On backfill the first available checkpoint may be the end of the day. An interrupted write retries from the latest available checkpoint, so a brief match between saved checks can be missed. The collector checks today and the preceding eight dates for changes and keeps every saved date indefinitely.

Apply the additive `edge_pattern_private` statement from `schema.sql` to the active archive before updating either Worker. Follow the [visitor service release checks](../cloudflare-visitor/README.md) to update the reader first. Use the existing content-only deployment procedure for coolcode-edge-history next. Confirm that an unauthenticated request to `/admin/patterns` is refused. After a clock tick compare the saved boundaries in the active archive. A first checkpoint with no processed interval can take an additional tick.

```sql
SELECT b.day, b.captured_ms = p.captured_ms AS current_capture,
       datetime(json_extract(p.summary,'$.through') / 1000,'unixepoch') AS through_utc,
       json_extract(p.summary,'$.closed') AS closed,
       json_array_length(p.summary,'$.signals') AS matches_including_lapsed
FROM edge_behaviour_days b LEFT JOIN edge_pattern_private p ON p.day=b.day
ORDER BY b.day DESC LIMIT 7;
```

#### Release checks

1. Apply the additive edge_pattern_days and edge_pattern_cases statements in schema.sql to the active archive. Preserve all existing tables. Deploy via the content-only procedure above and confirm the downloaded modules, bindings and active version. No new trigger, credential, VPS permission or zone route is needed.
2. For a reviewed case, create a separate projection from private evidence. Use groups of at least ten, combine small timing batches and suppress small counts or use broad ranges. Store the compact reviewed JSON in edge_pattern_cases with its ID and final date. Pin the exact SHA-256 of that serialization in patterns.mjs, the visitor template and Robot Watch scripts/patterns.py. Add a case renderer, date gate, search entry, public link and Observatory link with tests. Never commit pre-release observations. A detector match alone cannot create an editorial case.
3. Run `node --test tests/cloudflare-patterns.test.mjs tests/cloudflare-behaviour.test.mjs`, the hub integration tests and `python3 scripts/patterns.py --check-only` in Robot Watch. Verify empty, released and altered packets. Test the scheduled import before and after the hold using a temporary copy outside Git. Confirm newly released case links in the sitemap and the Observatory date filter. The existing Robot Watch job preserves eligible results in Git and rejects conflicting history.

```sql
SELECT day, json_array_length(published,'$.signals') AS matches
FROM edge_pattern_days ORDER BY day DESC LIMIT 10;
SELECT id,day,length(reviewed) FROM edge_pattern_cases ORDER BY day,id;
```

## Automatic HTTP cases

[Admin](https://coolcode.ca/admin/#crawler-patterns) shows one evolving file for each eligible crawler name and UTC date. Collection follows four-minute cutoffs with an eight-minute ingestion allowance. Large groups can take extra passes. The active Admin panel refreshes every four minutes. A crawler name is a claim. Neither distinct people nor intent can be inferred.

A file can start at 2,000 requests in five rolling minutes within the UTC date, 50,000 daily requests, 1,000 missing responses (404), 5,000 redirects, 5,000 requests to a single measured tool, or 100 distinct known Salmon Lines IDs requested without the series folder and returning 404. The URL comparison counts how many of those IDs were also observed on successful canonical GETs (200 or 304) under the same name that day, in either order. The reference is a frozen public sitemap. Preserve its array order. Each additional ID must get a new ordinal. Ordinals never appear in public data.

The existing behaviour checkpoint holds the flags. On the reference date the first updated checkpoint also merges the private morning evidence from edge_case_evidence under salmon-redirect-v1 once. A replay uses bitwise union, so repeat observations of a record do not inflate counts. Daily summaries live in edge_pattern_private with no expiry. Earlier sealed dates can be projected from edge_behaviour_days with makeHttpCases and publicWatches. Update only a missing httpCases field on a matching closed checkpoint. Do not recalculate already released cases. Unavailable timelines or partial tool coverage give no estimate. Small counts and small remainders are withheld.

Deploy the regenerated visitor Worker first, then the edge modules and Pages. Run node --test tests/cloudflare-patterns.test.mjs tests/cloudflare-visitor-patterns.test.mjs and check /public/http-cases against the private calendar. Only validated case fields from sealed days up to UTC today minus two are returned. Robot Watch independently appends those releases every six hours and retains dated pages beyond the feed's 60-day window. Observatory reads that same public copy. Review the archive import if it falls behind. The browser counter, request routes, D1 budget controls and reviewed studies are independent.

## Visitor Worker timing in Robot Watch

Deploy worker-study.mjs with the other modules above. Apply the additive edge_worker_windows statement in schema.sql. The existing clock uses Analytics SQL once per closed day after 01:00 UTC, filling missing days in the previous week. It saves hourly visitor Worker and Singapore (SIN) invocation counts and the busiest UTC minute in edge_trails.runs. Equal peaks use the earlier minute. The public trails feed retains the extra 24-hour hold. Totals include scheduled work. No caller identity, account ID or live quota state goes into this projection. Small counts, small complements and missing observations stay blank.

The January 1 comparison uses fixed UTC windows beginning at 13:08 (60 minutes), 13:44 (one minute nested in that hour) and 19:40 (60 minutes). Compare the two invocation counts with independently grouped Cloudflare HTTP analytics for coolcode.ca. Select eyeball GETs geolocated to SG with edge status 200 on /, /priceatlas/quick.json, /eventradar/regions.json and /carecompass/ respectively. A reviewed version 1 packet with rows in that order lives in edge_worker_windows. Do not sum overlapping intervals. A shared peak cannot identify individual clients. HTTP counts can be sampled. The production collector does not block clients or send test visits. Validate with node --test tests/worker-study.test.mjs and refresh the public history from Robot Watch after release.

The optional legacy portion of the January 1 study compares successful POST and OPTIONS samples for the older /event route, starting at 20:46 UTC and ending before 21:02 UTC. Both boundary minutes are partial. Preserve the original reviewed sample independently of the rolling owner dashboard. It captures much later activity than the spike. Centre and network fields overlap, and POST counts can include multiple kinds of reports.

The optional pulse comparison uses the same two hours. On the VPS run `python3 -I /opt/coolcode-reporting/robots.py --minutes 60 --through 2027-01-01T14:08Z` and repeat with `--through 2027-01-01T20:40Z` while minute detail is retained. Confirm the raw and per-second totals agree for each window and check the full ten-second peak fits inside the busiest minute. Store only the reviewed arrays `first` and `later` with the raw sitewide hour total, peak minute index since UTC midnight, peak minute views and peak ten-second views. Withhold small counts and differences. No address, action, country or company can be assigned to a Worker invocation from these totals.

The optional mix field uses the same zone, SG filter and successful Care Compass GETs as the final comparison hour. Group by browser label in memory. Use ten pairs in Chrome major order 150 through 159, with Windows then Macintosh counts. Retain only the aggregate pairs. Require at least ten requests in every cell and an exact match with the independently measured path total. User agents are self-declared. Do not link these counts to Worker callers or to an operator.

### Older reporting address test

An old page can load a new reporting script. The old launcher loads `/metrics/bridge.html`, which in turn loads a JavaScript module. The [last release before the switch](https://github.com/jsdyer/jsdyer.github.io/blob/f47517d814f4a26a3745bff7d2ad9974b95ecefa/metrics/bridge.mjs) took its reporting address from `assets/service.mjs`. The [direct release](https://github.com/jsdyer/jsdyer.github.io/actions/runs/53120696220) moved normal reports to the VPS. The current browser fallback uses `/event-backup`. A saved older module or an already open tab can continue to use the older address. The old POST had no stable delivery ID. The receiver deduplicates transport retries of a single delivery, but a separate submission to that older address receives a fresh ID.

To reproduce the browser comparison, use the repository root and the same Python environment as the browser checks. The download fetches source only. The test checks its hash, extracts the historical `post` function and uses two loopback origins. It exercises synthetic pageview and suggestion reports. It makes no calls to production reporting services.

```bash
python3 -m pip install -r tests/browser-requirements.txt
python3 -m playwright install chromium
rev=f47517d814f4a26a3745bff7d2ad9974b95ecefa
lab=$(mktemp -d)
curl -fsSL "https://raw.githubusercontent.com/jsdyer/jsdyer.github.io/$rev/metrics/bridge.mjs" -o "$lab/bridge.mjs"
python3 tests/legacy_sender_lab.py "$lab/bridge.mjs"
```

With Chromium 143.0.7499.0, a fresh load and a second page reusing the cached script each sent two plain-text POSTs without OPTIONS. We verified one script download across both runs. A control with JSON content type triggered an OPTIONS check followed by a POST. The test isolates the sender. It cannot identify how any live request was made, reproduce the behaviour of every browser or prove that any two reports came from the same source. See [CORS request rules](https://developer.mozilla.org/en-US/docs/Web/HTTP/Guides/CORS).

### Reviewing the January 1 follow-up

The two optional fields below go into the existing reviewed January 1 packet. Validate in `checkedWorkerWindow` and Robot Watch before importing. Update the private row conditionally on the previous packet. Preserve all previous fields and apply the usual two-date public release gate. Release only the fixed numeric aggregates. Store no bodies, addresses, raw headers, URLs or client identifiers in the case. All intervals are UTC with an exclusive end.

* `followup` covers 22:09–23:09. Run `python3 -I /opt/coolcode-reporting/robotwatch.py --minutes 60 --through 2027-01-01T23:09Z` for the HTTP sample denominator and typed reports. Verify both methods with `worker_route_minutes` for the older `/event` address and HTTP 204, including the `sgSource` subtotal per method. Pageviews and suggestions must account for the entire POST count. In zone analytics use Singapore network, eyeball GETs, exact host coolcode.ca, status 200. Count HTML and JavaScript responses separately. Count HTML with a Chrome/150 through Chrome/159 major label in memory. These estimates are independent of Worker samples. Browser caches can save file downloads.
* `checks` covers the rolling 22:47–23:47 snapshot, including two partial boundary minutes. Retain the original aggregate before the next scheduled refresh. Cross-check with `worker_legacy_minutes` grouped by kind and format. Use this projection only when the sample consists entirely of plain-text pageview and suggestion POSTs and permission checks in the other-header category. The category means the requested header list was present and differed from Content-Type alone. It does not identify the headers. SG denotes the network country. SIN denotes the processing location. Avoid adding overlapping windows, equating checks with reports or drawing conclusions about particular callers.

Run `node --test tests/worker-study.test.mjs` and the Singapore tests in Robot Watch. Verify the case stays absent before its release date. A sample can omit traffic due to privacy preferences and interrupted collection. There is no routine per-request D1 work for this comparison.
