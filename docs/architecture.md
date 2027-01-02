# CoolCode service map

Reference lookups, Thai statistics, Visitor API, referral reports and bot network checks updated 2 January 2027 · Reporting on the VPS · [Current diagram](coolcode-architecture-current.svg) · [31 December 2026 snapshot](coolcode-architecture.svg)

[Visitor API rollout and checks](../services/cloudflare-visitor/README.md#visitor-api-hostnames) · [Reporting on the VPS](../services/reporting-vps/README.md) · [Rebuild a VPS](vps-rebuild.md) · [Copy the site](copying-coolcode.md) · [Live dependencies by tool](live-dependency-inventory.md)

**Live since 2 January 2027 at 11:29:33 UTC.** The Visitor API, Edge History and RobotWatch collector use `STORAGE_MODE=vps`. The original `coolcode-reports` database was disconnected at 11:30 and deleted at 11:46 UTC after both audits passed. Keep the verified private copies on the VPS and back them up off-host. [Migration and recovery checks](retire-reporting-d1.md) cover the historical copy, audits and backup requirements.

## Reporting and the public site

**Where does each request go?** A page can make several different requests. Only the ones routed to a Worker count toward Worker requests. The two Visitor API hostnames reach the same script and share the account allowance. Calls made directly to either hostname bypass the VPS on their way in.

```mermaid
flowchart TD
    G["GitHub Actions"] --> P["GitHub Pages"]
    B["Browser"] -->|"coolcode.ca via Cloudflare"| P
    B -->|"Events, counter and public poll"| I["intake.coolcode.ca · Cloudflare proxy"]
    I --> A["VPS · Apache and reporting service"]
    A -->|"Apply each delivery ID once"| R["SQLite inbox and reports"]
    B -->|"Admin, votes, office arrivals and tool APIs"| C["api.coolcode.ca"]
    L["Older clients and direct calls"] --> O["coolcode-visitor-api.jeffdyer.workers.dev"]
    C --> V["Visitor Worker · coolcode-visitor-api"]
    O --> V
    A -->|"Shared poll refresh"| C
    V -->|"Signed reporting and operations"| I
    A -->|"Settings, polls, issues and sharing"| D["operations.sqlite"]
```

| Destination | When it is used |
| --- | --- |
| `intake.coolcode.ca` | The [browser bridge](../metrics/bridge.mjs) sends events to `/event`. The counter reads `/total` and the homepage reads `/poll`. These reach the VPS directly through the proxy. A [shared poll refresh](../services/reporting-vps/OPERATIONS.md#homepage-poll) can trigger one upstream Worker call every five minutes per process. |
| `api.coolcode.ca` | The [Visitor API](../assets/service.mjs) uses a Cloudflare Workers Custom Domain. It handles owner access, issue reports, votes, ballot changes, live lookups such as newspaper search, [private referral reports](#private-referral-reports) and the emergency delivery route. Other Workers, including the public counter backup, keep their own destinations. |
| `coolcode-visitor-api.jeffdyer.workers.dev` | The original address continues to serve the same Worker, including `/event`, without a redirect or a new blocking rule. Keep it enabled for existing clients and passive RobotWatch observation. |

### Where the records live

The VPS keeps traffic history in `reports.sqlite`, delivery records in `inbox.sqlite` and application data and HTTP history in `operations.sqlite`. Arrows below point from clients to the data they use. The VPS authenticates each signed request. SQLite has no public database port.

```mermaid
flowchart TD
    V["Visitor Worker"] -->|"Signed operations"| O["VPS · operations.sqlite"]
    E["Edge Worker · ArchiveClock"] -->|"Signed operations"| O
    R["RobotWatch collector"] -->|"Read edge-summary"| O
    R -->|"Read traffic"| T["VPS · reports.sqlite"]
    R -->|"Save evidence"| D["D1 · coolcode-robotwatch"]
    V -->|"OUTAGE"| Q["D1 · coolcode-outage"]
    P["Preview counter"] -->|"Read via COUNTS"| Q
```

**What changed on 2 January 2027**

| UTC | Verified change |
| --- | --- |
| 11:29:33 | All three Workers switched to the VPS. Visitor and Edge use the signed operations bridge. RobotWatch reads completed HTTP days with its separate key. |
| 11:30 | The preview counter advanced using the snapshots in `coolcode-outage`. |
| 11:30:17 | A check of all 12 Worker configurations found no remaining bindings to `coolcode-reports`. Visitor’s old `DB`, Edge’s `ARCHIVE` and the collector’s `REPORTS` were detached. The collector keeps its own `ARCHIVE` on `coolcode-robotwatch`. |
| 11:39 | All three SQLite databases passed integrity checks. Both queues were empty. The private snapshot and separate operations backup verified on the VPS. |
| 11:45 | The scheduled job advanced both emergency snapshots after the original bindings were removed. |
| 11:46 | Cloudflare deleted only `coolcode-reports`. The inventory then contained the four active D1 databases listed below. |

Both Visitor API hosts and all six public Edge feeds passed checks again after deletion. The public fallback returned the 11:45 snapshot. For recovery use a [complete VPS snapshot](../services/reporting-vps/UPGRADE.md#restore-a-complete-snapshot-on-an-empty-vps). The frozen imports are historical evidence and lack subsequent live activity.

### Emergency event delivery

```mermaid
flowchart TD
    B["Browser · one event ID"] -->|"Up to two attempts"| I["intake.coolcode.ca/event"]
    I --> R["VPS receiver"]
    B -->|"After two transient failures"| F["api.coolcode.ca/event-backup"]
    F -->|"Signed delivery with the same ID"| R
    F -->|"If delivery fails"| D["coolcode-outage · encrypted queue"]
    D -->|"Scheduled Worker retry every 15 minutes"| R
    R --> Q["Encrypted SQLite inbox"]
    Q -->|"Check receipt before applying"| S["Reporting SQLite"]
```

The backup route remains available independently of the VPS. The outbox can accept up to 1,000 records per UTC day across both addresses. Delivery can still fail if a browser closes early, a service is unavailable or a quota is exhausted. When a live counter read fails, the separate Preview Worker can serve a saved review. See [queue limits and the recovery drill](../services/reporting-vps/OPERATIONS.md).

### Private referral reports

Expand a domain in [Admin → Referrers → Where are we being shared?](https://coolcode.ca/admin/#sharing) to see which public pages received traffic and when it rose. Keep overlapping sources separate.

```mermaid
flowchart TD
    R["Cloudflare browser samples"] -->|"Analytics SQL"| C["coolcode-edge-history · ArchiveClock"]
    C -->|"Filter paths and group loads"| E["VPS · edge_sharing_days"]
    B["Postmark Places · external arrival"] -->|"POST /share-office"| V["Visitor API · validate domain and office ID"]
    V -->|"Group by UTC date"| O["VPS · sharing_records"]
    C -->|"Assistant, country and public path"| H["VPS · edge_ai_sample_days"]
    L["AI arrival or first action"] -->|"POST /share-ai"| F["Visitor API · exclude owner and detected automation"]
    F --> J["VPS · sharing_ai_counts"]
    J --> A
    H --> A
    E --> A["Visitor API · owner GET /admin/sharing"]
    O --> A
    A --> D["Admin · expand a domain for destinations and spikes"]
```

- **Page loads.** Every 30 minutes, [ArchiveClock](../services/cloudflare-edge/sharing.mjs) reads Cloudflare real user monitoring (RUM) through the existing account Analytics SQL binding. It leaves ten minutes for new samples to arrive. The [path checks](../services/cloudflare-edge/sharing-paths.mjs) keep a referring page and landing path from the same sampled group when safe. A domain alone cannot identify a post. The collector backfills these estimates while samples remain available. Dates without coverage stay blank.
- **Office records.** A browser keeps the `#office` fragment locally. On a new external arrival at the archive, the [bridge](../metrics/bridge.mjs) checks the original navigation and respects opt-outs. After a successful pageview response it can send one `text/plain` POST to `api.coolcode.ca/share-office` containing only the referring domain and public office ID. The [Visitor Worker](../services/cloudflare-visitor/share-record.js) reveals that pair after three eligible arrivals in one UTC day. Opening another office within the page adds no arrival. Earlier fragments cannot be recovered.

- **AI assistants.** The [private report](https://coolcode.ca/admin/#sharing-ai) shows a separate RUM estimate for known assistant domains. The [AI endpoint](../services/cloudflare-visitor/share-ai.js) records eligible new arrivals by assistant, referrer or source tag, country, tool and approved public path. The browser checks an original landing locally and can return a short-lived group receipt after one qualifying action. Admin sign-in marks that browser for exclusion. ArchiveClock can restore sampled dates while the source retains them. Owner filtering and actions only apply to new observations.

All four tables now live in `operations.sqlite`. The Visitor Worker checks owner access before reading them. The office count has no event receipt ID or retry queue. These tables have no public RobotWatch projection. Keep the estimates, office counts and original sitewide VPS pageviews separate even when the domain and day match.

### What RobotWatch can see

[Private RobotWatch comparisons](../services/reporting-vps/OPERATIONS.md#robotwatch-on-the-vps) distinguish calls to the original address from calls to the custom domain. Check the host **and** the route. A legacy `/event` call and a modern `/event-backup` retry have different purposes. A cached page, an older VPS poll reader and a client calling the original address directly can all keep it active. The latest sample tells us when a call was last observed. Gaps or silence cannot prove that the calls stopped.

The RobotWatch collector reads signed reports from the VPS and saves evidence in its own D1 archive. Its restricted `edge-summary` request retrieves completed HTTP summaries without a `REPORTS` binding. Public cases use delayed evidence. The private diagnostics count sampled HTTP requests separately from accepted pageviews. See [how to check both hosts](../services/cloudflare-visitor/README.md#visitor-api-hostnames).

#### Private network comparison

Both Visitor API addresses receive requests that claim bot names. The Worker checks 30 supported product labels against [17 published network lists](../services/cloudflare-visitor/README.md#crawler-network-checks). It compares the connecting address in memory. Only the fixed categories and counts enter the private report.

```mermaid
flowchart TD
    E["Scheduled crawler list refresh"] -->|"Existing mirror"| L["VPS · cached public networks"]
    L -->|"Signed read"| W["Visitor Worker · in-memory check"]
    H["Both API hosts"] -->|"Supported bot labels"| W
    W -->|"Grouped counts only"| V["VPS · worker_bot_minutes"]
    V --> S["Private route summary"]
    C["Earlier Claude-User samples"] --> S
    S --> O["Admin · Bot network checks"]
```

The [owner report](../services/reporting-vps/OPERATIONS.md#private-bot-network-comparison) shows calls inside and outside each list alongside unavailable checks. A network match alone cannot establish who sent a request or why. Neither a mismatch nor an unavailable check blocks a request. The emergency path remains unchanged.

#### Public RobotWatch cases

RobotWatch treats Worker requests and browser pageviews as separate sources. A single page load can produce many HTTP requests. Adding the two totals would be misleading.

```mermaid
flowchart TD
    S["VPS · sealed daily Worker summaries"] --> W["Visitor API · GET /public/bot-claims"]
    W --> G["RobotWatch · GitHub Pages workflow"]
    B["Public browser archive · network counts"] --> G
    G -->|"Apply the threshold per source"| A["Archive qualifying cases"]
    A --> P["Publish on RobotWatch"]
    T["www and api HTTPS certificates"] -->|"First daily observation"| G
    G -->|"Separate certificate calendar"| P
```

An eligible case requires at least ten observations outside the published list **for the same source, bot and UTC date**. A day can appear no earlier than midnight UTC two dates later. For example, January 2 becomes eligible on January 4 at 00:00 UTC. The [public feed](https://api.coolcode.ca/public/bot-claims) serves sealed Worker cases only. The build reads browser evidence separately from [RobotWatch’s existing public archive](https://github.com/jsdyer/robotwatch/blob/main/web/data/archive.json). These cases omit small counts and private request details. A missing case cannot establish that there was no activity.

The [experiment calendar](https://github.com/jsdyer/robotwatch#experiment-calendar) tracks the first daily TLS observation for the existing www and api hosts for 90 UTC dates. The GitHub job checks only which certificate names cover each connection. It sends no HTTP request for this test. It records the category, never addresses or full certificates. This measures what the runner saw, with no change to DNS, certificates, routes or firewall rules. The Pages display trails by two UTC dates.

### Reporting history

The historical reporting copy was a one-time transfer. The comparison timer stays disabled. A local review runs on the VPS and a signed scheduled request can also start it. A completed quarter hour is processed once. Public filtered opens come from the latest completed screening, which can lag raw pageviews.

## What stays available during a failure

| Path | Ownership and dependencies | Failure behaviour |
| --- | --- | --- |
| Public website | Cloudflare DNS, HTTPS proxy and caching in front of the GitHub Pages hub and individual project sites. GitHub Actions builds and publishes reviewed files. | Existing static pages and bundled data can keep working during a VPS or D1 outage. Check DNS, the proxy and the Pages origin separately. |
| Updates | Each repository owns its refresh workflows. The [VPS watchdog](../services/refresh-watchdog/README.md) can request an overdue GitHub run every five minutes subject to cooldowns. | Existing publications remain available when a run is late. Both scheduled and dispatched runs need GitHub. Check the data timestamp as well as job success. |
| Optional VPS collection | [Source recovery](../services/source-recovery/README.md) fetches selected sources directly. A separate sender with GitHub App credentials hands approved evidence to the receiving workflows. | A local queue and cooldown state must survive a rebuild. Check the sender and receiving workflow before repeating a dispatch. |
| Live tools | Some lookups use Workers or third-party APIs. [Harbour Now](https://github.com/jsdyer/harbournow/blob/main/docs/VPS.md) has its own HTTPS proxy, container, vessel feed and SQLite volume. | Test the live observation time. A loaded map or a successful Pages build says nothing about the vessel feed. |
| Traffic and Admin | The VPS records traffic, reviews bursts and serves reports. The Visitor Worker authenticates Admin and forwards reporting queries. The VPS also holds edge HTTP history. Admin sign-in and live queries can fail during a VPS outage. | A tool can load while reporting fails. A request seen at the proxy, a successful event write, a filtered open and a meaningful action are different things. Keep original counts and applied deductions separately. |
| Private referral reports | The edge Worker archives sampled paths. The Visitor Worker counts office arrivals and reads all four tables in `operations.sqlite` for Admin. | Check the archive cutoff and VPS availability before interpreting a quiet day. A lost office POST leaves the original pageview intact. |
| RobotWatch | Cloudflare collects evidence and publishes a delayed feed. GitHub archives and builds the public site. | A fresh page can show old evidence. Check the collector heartbeat, archive dates, release delay and the latest successful publication. Preserve historical cases. |

See [VPS overview](https://coolcode.ca/admin/#vps) for the two delivery queues, service health and SQLite activity. [Cloudflare usage](https://coolcode.ca/admin/#cloudflare) still covers account quotas. The [operations guide](../services/reporting-vps/OPERATIONS.md) explains the local host timer, measurements, backup and outage checks.

The scheduler, source recovery, vessel collector, RobotWatch collector and analytics mirror do different work. The VPS is a shared failure point for the jobs installed there. The source inventory describes deployable software. Run the [host inventory](../services/analytics-vps/inventory.sh) to find what is actually installed.

## Optional reference lookups and scheduled statistics

```mermaid
flowchart TD
    B["Court Clock · Commons Lens · Names That Time Forgot"] -->|"Visitor requests a lookup"| R["Reference Worker"]
    R -->|"Budget, status, selected cached fields"| D["D1 · coolcode-provider-health"]
    R -->|"Directory, sound search or town"| P["CanLII · Freesound · Geoapify"]
    B -->|"Play a selected recording"| F["Freesound preview CDN"]
    S["Data Drawer · GitHub Actions"] -->|"Daily statistics check"| T["Bank of Thailand"]
    S -->|"Published quarters and access status"| G["Data Drawer · Pages"]
    R -->|"Public status only"| A["Hourly monitor → Admin API keys"]
    G -->|"Public status only"| A
```

Court Clock requests the national collection directory. Area and name filters stay local. Commons Lens sends a search term and requests audio only on playback. Names That Time Forgot sends a town name and uses the selected point in the local official names index. All three use the [Reference Worker](../services/provider-apis/README.md). The existing survey, Wikimedia search and atlas still work if their optional provider fails.

[Data Drawer](https://coolcode.ca/datadrawer/?drawer=thaidebt#explore) keeps the most recent validated household ratios and dates the reviewed table separately from authenticated API success. If the daily request fails, inspect [the receipt](https://coolcode.ca/datadrawer/api-health.json) and the [collector](https://github.com/jsdyer/datadrawer/actions/workflows/pages.yml). No new timer or VPS credentials are required.

## Worker source and state

All ten CoolCode-prefixed Workers had corresponding source in GitHub at review time. Match deployed code before rebuilding. A Pages deployment does not reinstall Workers. Keep binding definitions, routes, domains, compatibility settings, schedules, migrations, resource identifiers and an inventory of secrets in a separate private recovery record. Compare it after every infrastructure change.

| Worker | Source | Connections to preserve |
| --- | --- | --- |
| coolcode-visitor-api | [Visitor](../services/cloudflare-visitor/worker.js) | Both [Visitor API hostnames](../services/cloudflare-visitor/README.md#visitor-api-hostnames), `OUTAGE` on coolcode-outage, signed reporting and operations endpoint, quarter-hour retry schedule and Admin Metrics service binding |
| coolcode-admin-metrics | [Admin](../services/cloudflare-admin/worker.mjs) | Calls the Visitor API through a service binding |
| coolcode-preview-counter | [Public counter](../services/preview-counter/worker.mjs) | `COUNTS` on coolcode-outage for the two public snapshots |
| coolcode-edge-history | [Edge history and modules](../services/cloudflare-edge/) | ArchiveClock Durable Object, Cloudflare analytics, account Analytics SQL binding and signed `operations` requests to the VPS |
| coolcode-robotwatch-collector | [Collector](https://github.com/jsdyer/robotwatch/blob/main/worker/collector.mjs) | Reads traffic and `edge-summary` through the VPS, writes evidence to coolcode-robotwatch |
| coolcode-robotwatch | [Feed](https://github.com/jsdyer/robotwatch/blob/main/worker/feed.mjs) | coolcode-robotwatch and release delay |
| coolcode-mobility-api | [Mobility](../services/provider-apis/mobility.mjs) | coolcode-provider-health and upstream providers |
| coolcode-reference-api | [Reference module](../services/provider-apis/reference.mjs) | Preserve API_BUDGET, RATE_LIMITER, six provider secrets, six-hour probes and disabled request logs. [Deployment and recovery](../services/provider-apis/README.md) |
| coolcode-beacons | [Beacons](../services/beacons/worker.mjs) | coolcode-beacons saved lighthouse designs |
| coolcode-thatone | [Relay](https://github.com/jsdyer/thatone/blob/main/relay/worker.mjs) | Room Durable Objects |

GitHub preserves source, workflows and published snapshots. Separately protect the registrar and DNS settings, proxy rules, Cloudflare bindings and data, GitHub App access and recovery keys, Actions secrets, private Admin workflows, Google identity and Search Console access, provider keys, service overrides, TLS configuration, persistent volumes and local queues. Do not commit those backups. Document which credentials can be reissued. A database export cannot recreate a Worker or its Durable Objects.

## Where D1 can grow

On 31 December 2026 a partial-day dashboard showed 4.84 million account reads and 97,540 writes. Of those writes, about 96,820 were in `coolcode-reports`. A later check on 2 January showed about 8,700 writes there even after event intake moved. Database totals alone cannot identify which requests caused the writes.

The four active D1 databases share the same daily account allowance. The final audits of `coolcode-reports` also contributed reads on January 2. Track **rows read and rows written** in UTC, including index changes and cleanup. A single query can scan many rows. See [D1 billing units](https://developers.cloudflare.com/d1/platform/pricing/). The following are **daily planning targets** for a combined 5% ceiling. They are not deployed limits. Check a full UTC day after migration and exclude one-time transfer and verification reads from steady-state estimates.

| Database | Daily reads | Daily writes | Growth risk and first response |
| --- | ---: | ---: | --- |
| coolcode-outage | 100,000 | 2,000 | Two public counter snapshots plus the encrypted outbox and its daily admission count. A single admission can require multiple writes. A long outage can exceed the planning target. |
| coolcode-robotwatch | 60,000 | 1,000 | Timed probes and retention create a baseline. Uncached archive requests and more cases can raise it. Serve delayed public snapshots, retain the heartbeat, and monitor edge queries separately from local traffic reads. |
| coolcode-provider-health | 40,000 | 700 | A cold lookup can update several records. Per-provider caps allow combined usage to grow. Cache only safe public results before D1, combine duplicate lookups and set a global budget across both API Workers. Preserve private and no-store behaviour. |
| coolcode-beacons | 15,000 | 300 | Local editing and ordinary homepage views do not touch this database. Shared views look up an ID. Saves, edits, deletes and even some rejected attempts write limiter state. Throttle before D1 and preserve existing owners' access. The storage cap alone cannot bound daily work. |
| Shared reserve | 35,000 | 1,000 | Leave room for operational changes, discrepancies, retries and unexpected growth. |
| **Account target** | **250,000** | **5,000** | Count every database, including future additions. |

Use per-database Cloudflare Analytics outside D1. Alert at 80% of either allocation or when usage trends toward exhausting it before UTC midnight. Investigate the most expensive route, cache misses, scheduled work and rejected writes. Defer optional recomputations first. Avoid storing a D1 row for each quota check. Revisit placement when a service regularly exhausts its share. A shared limit cannot guarantee isolation.

## Direct reporting handoff

This section records the original migration. Routine hostname changes and VPS upgrades leave the writer and comparison timer alone.

The [January capacity audit](capacity-audit.md) explains the change. Use the [pinned release handoff instructions](../services/reporting-vps/README.md) for setup, verification and restore. A published receiver does not mean DNS, secrets or browser routes have changed.

1. Verify the dedicated HTTPS receiver and both signing roles. No traffic changes during installation.
2. Configure RobotWatch first. Switch the whole Visitor Worker deployment to durable capture. Leave the browser bridge on its existing route.
3. Drain old writes, stop the comparison timer, verify a frozen seed and replay accepted messages exactly once. Audit old D1 against the frozen seed. Never restore an older live writer blindly.
4. Match the reach key, confirm trusted proxy headers and check direct access. Publish the browser switch separately. Keep the Worker compatibility route for older pages. Test backups and track the remaining shared quotas.

## Small additions with a high recovery value

- Send the watchdog's existing optional heartbeat to an external monitor such as [Healthchecks](https://healthchecks.io/). Add separate success and freshness checks for the backups and collector. Monitoring on the same VPS cannot report that the host has disappeared.
- Back up consistent SQLite copies and private configuration to an independent machine, for example [restic over SFTP](https://restic.readthedocs.io/en/stable/030_preparing_a_new_repo.html) to a NAS on a private network. Keep a versioned copy the VPS cannot erase and store the recovery key separately. Respect retention for short-lived detail.
- Restore on a spare VM before any reformat. Run with outbound jobs disabled, validate the restored data and timestamps, then transfer one timer at a time. Repeat the exercise after schema changes. Keep the recovery record outside both GitHub and the VPS.

## Add a second Linux box

The public site continues to work if the home network is offline. A small Linux server, a spare PC or a NAS with Linux can do two independent jobs. Both are optional. No home IP, tunnel, database port or credential belongs on the public site.

```mermaid
flowchart TD
    H[Home Linux host] -->|Private SSH pull| F[Encrypted export on VPS]
    V[VPS verified snapshot] -->|Encrypt with public certificate| F
    H -->|Keep separate generations| A[Private backup vault]
    A -->|Manual restore test| R[Isolated restore host]
    H --> M[Prometheus]
    M --> E[Blackbox exporter]
    E -->|Public GET| S[CoolCode homepage]
    E -->|Public GET| T[VPS total]
    E -->|Public GET| W[Worker backup total]
```

1. Start with [public monitoring](../services/homelab/README.md). It needs no account or API key. It stores 30 days of local history and tests real responses. A normal HTTP success does not prove that new reports are arriving. Check the latest review in Admin too.
2. Set up [encrypted off-site recovery](../services/remote-backup/README.md) with keys you generate. Publish the snapshot on the VPS and pull it from the second computer. Verify that the downloaded archive includes all three SQLite databases and the operations receipt before restoring a copy in isolation. An older two-database export cannot recover polls, settings or HTTP history. Publishing and pulling are separate manual operations. The recovery point is the last successfully pulled snapshot. No automatic failover is configured.
3. If both the VPS and home go quiet, an outside observer helps. [Healthchecks.io](https://healthchecks.io/docs/) can watch for a missing signal after a successful scheduled job. Use a distinct private ping URL per job. Start with the watchdog and backup verification once scheduled. Do not include logs, database details or visitor information. External notifications require separate setup.

### What to watch

| Symptom | First check |
| --- | --- |
| Only the homepage is down | Pages publication, cached asset, DNS or proxy issue |
| VPS total fails, Worker total succeeds | Apache, container and queued deliveries. The saved review can remain available while intake is down |
| All three probes fail from home | Confirm from a second network before blaming production |
| Counter stops advancing while raw views rise | Check review time, direct automation signals, reloads, short bursts and distributed crawls |
| JavaScript errors appear after a release | Open Admin → VPS → Browser errors. Compare the affected tool and coordinates with the published source |
| Empty browser error list | Check opt-in, script coverage and the browser smoke tests. No reports alone cannot establish health |

Opt-in browser diagnostics travel over the same direct path as analytics. Only approved labels and line/column numbers are reported. They stay separate from visitor counts. The old Sentry integration was limited to seven tools and the catalogue. Keep old history available. Reconsider hosted error tracking for release regressions if a project needs it, after reviewing the fields and permissions. There is no automatic forwarding to another provider.

## Hardware experiments

These are future experiments. The [catalogue MCP server](../services/catalogue-mcp/README.md) already finds tools and source links. It has no access to the LAN. Keep any hardware reader on the home host, with explicit inputs and a read-only role. Keep device control separate. A local browser file import is an easy first connection that works without opening a port.

| Experiment | Local input | What to build |
| --- | --- | --- |
| Desk display | Latest successful Prometheus checks and their timestamps | An ESP32 status light for the homepage, live counter and backup. Show a separate stale state if the home collector stops |
| Observing conditions | [Home Assistant MQTT sensor](https://www.home-assistant.io/integrations/sensor.mqtt/) readings | Compare actual temperature, humidity and light with [Nightfinder](https://coolcode.ca/nightfinder/) plans. Record which predictions matched your backyard |
| Telescope pointing check | A saved plate solution and read-only mount coordinates | Compare the centre of an image in [Plate Solve Lab](https://coolcode.ca/platesolvelab/) with the reported pointing. Match UTC times and coordinate frames first. Start with simulator data and omit the observer location |
| Satellite pass reminder | Selected pass times from [Satellite Pass](https://coolcode.ca/satpasses/) | Count down on an e-paper display. Expire old predictions automatically and retain the last successful update time |

For a later local MCP extension, start with a single tool that reads an approved, bounded summary file. Return the observation time, units and stale flag. Do not let the model supply a network address, command or file path. No public inbound route or remote telescope motion is needed.
