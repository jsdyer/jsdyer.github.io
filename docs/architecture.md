# CoolCode service map

Reporting updated 1 January 2027. [December baseline diagram](coolcode-architecture.svg) · [Reporting on the VPS](../services/reporting-vps/README.md) · [Rebuild a VPS](vps-rebuild.md) · [Copy the site](copying-coolcode.md) · [Live dependencies by tool](live-dependency-inventory.md)

## Reporting and the public site

```mermaid
flowchart TD
    B[Browser] --> C[Cloudflare proxy]
    C -->|Site assets| G[GitHub Pages]
    C -->|Events, totals and public poll| A[Apache HTTPS]
    B -->|Outage retries, older clients, votes and Admin| V[Visitor Worker]
    B -->|Saved counter on outage| Preview[Preview Worker]
    Preview -->|Last review| D
    V -->|Signed events and reports| A
    V -->|Settings, issues and cached totals| D[Reports D1]
    V -->|Encrypted retries during outages| Q[D1 outbox]
    Q -->|Same event ID| V
    A --> S[VPS reporting service]
    S -->|Public poll refresh on demand| V
    S -->|Private request counts by minute| R
    S -->|Events| I[Encrypted SQLite inbox]
    I -->|Apply once| R[Reporting SQLite]
    R -->|Saved totals and reports| S
    T[RobotWatch collector] -->|Signed read queries| A
    T --> H[RobotWatch D1 archive]
    H -->|Delayed evidence| P[Public cases]
```

Fresh browser code sends events and reads totals through the Cloudflare proxy at `intake.coolcode.ca` and Apache. Healthy requests bypass Workers. After two transient delivery failures a browser can send the same event ID to the Visitor Worker. If signed delivery also fails, the Worker can hold encrypted changes in D1 and retry every quarter hour. A separate Worker can serve the last reviewed public count during an outage. See [queue limits and the recovery drill](../services/reporting-vps/OPERATIONS.md).

The [private RobotWatch comparison](../services/reporting-vps/OPERATIONS.md#robotwatch-on-the-vps) separates browser requests at the VPS, internal work, outbound poll refreshes and calls already made to the Worker. Only the VPS-first path can use a local decision to avoid an upstream invocation. A direct call to the older Worker address bypasses that decision. Monitoring adds no blocking rules.

The historical reporting copy was a one-time transfer. The comparison timer stays disabled. A local review runs on the VPS and a signed scheduled request can also start it. A completed quarter hour is processed once. Public filtered opens come from the latest completed screening, which can lag raw pageviews.

## What stays available during a failure

| Path | Ownership and dependencies | Failure behaviour |
| --- | --- | --- |
| Public website | Cloudflare DNS, HTTPS proxy and caching in front of the GitHub Pages hub and individual project sites. GitHub Actions builds and publishes reviewed files. | Existing static pages and bundled data can keep working during a VPS or D1 outage. Check DNS, the proxy and the Pages origin separately. |
| Updates | Each repository owns its refresh workflows. The [VPS watchdog](../services/refresh-watchdog/README.md) can request an overdue GitHub run every five minutes subject to cooldowns. | Existing publications remain available when a run is late. Both scheduled and dispatched runs need GitHub. Check the data timestamp as well as job success. |
| Optional VPS collection | [Source recovery](../services/source-recovery/README.md) fetches selected sources directly. A separate sender with GitHub App credentials hands approved evidence to the receiving workflows. | A local queue and cooldown state must survive a rebuild. Check the sender and receiving workflow before repeating a dispatch. |
| Live tools | Some lookups use Workers or third-party APIs. [Harbour Now](https://github.com/jsdyer/harbournow/blob/main/docs/VPS.md) has its own HTTPS proxy, container, vessel feed and SQLite volume. | Test the live observation time. A loaded map or a successful Pages build says nothing about the vessel feed. |
| Traffic and Admin | The VPS records traffic, reviews bursts and serves reports. The Visitor Worker authenticates Admin and forwards reporting queries. Edge HTTP history remains in D1. | A tool can load while reporting fails. A request seen at the proxy, a successful event write, a filtered open and a meaningful action are different things. Keep original counts and applied deductions separately. |
| RobotWatch | Cloudflare collects evidence and publishes a delayed feed. GitHub archives and builds the public site. | A fresh page can show old evidence. Check the collector heartbeat, archive dates, release delay and the latest successful publication. Preserve historical cases. |

See [VPS overview](https://coolcode.ca/admin/#vps) for the two delivery queues, service health and SQLite activity. [Cloudflare usage](https://coolcode.ca/admin/#cloudflare) still covers account quotas. The [operations guide](../services/reporting-vps/OPERATIONS.md) explains the local host timer, measurements, backup and outage checks.

The scheduler, source recovery, vessel collector, RobotWatch collector and analytics mirror do different work. The VPS is a shared failure point for the jobs installed there. The source inventory describes deployable software. Run the [host inventory](../services/analytics-vps/inventory.sh) to find what is actually installed.

## Worker source and state

All ten CoolCode-prefixed Workers had corresponding source in GitHub at review time. Match deployed code before rebuilding. A Pages deployment does not reinstall Workers. Keep binding definitions, routes, domains, compatibility settings, schedules, migrations, resource identifiers and an inventory of secrets in a separate private recovery record. Compare it after every infrastructure change.

| Worker | Source | Connections to preserve |
| --- | --- | --- |
| coolcode-visitor-api | [Visitor](../services/cloudflare-visitor/worker.js) | coolcode-reports, signed reporting endpoint and Admin Metrics service binding |
| coolcode-admin-metrics | [Admin](../services/cloudflare-admin/worker.mjs) | Calls the Visitor API through a service binding |
| coolcode-preview-counter | [Public counter](../services/preview-counter/worker.mjs) | coolcode-reports snapshots |
| coolcode-edge-history | [Edge history and modules](../services/cloudflare-edge/) | ArchiveClock Durable Object, Cloudflare analytics and coolcode-reports |
| coolcode-robotwatch-collector | [Collector](https://github.com/jsdyer/robotwatch/blob/main/worker/collector.mjs) | Reads traffic through the VPS reporting endpoint, keeps edge evidence in coolcode-reports and updates coolcode-robotwatch |
| coolcode-robotwatch | [Feed](https://github.com/jsdyer/robotwatch/blob/main/worker/feed.mjs) | coolcode-robotwatch and release delay |
| coolcode-mobility-api | [Mobility](../services/provider-apis/mobility.mjs) | coolcode-provider-health and upstream providers |
| coolcode-reference-api | [Verified deployed revision](https://github.com/jsdyer/jsdyer.github.io/blob/425e0d8432739a882a10ce12570139b804ef2aa9/services/provider-apis/reference.mjs) | coolcode-provider-health and upstream providers. At review, this Worker matched an older revision. Review the diff before any upgrade. |
| coolcode-beacons | [Beacons](../services/beacons/worker.mjs) | coolcode-beacons saved lighthouse designs |
| coolcode-thatone | [Relay](https://github.com/jsdyer/thatone/blob/main/relay/worker.mjs) | Room Durable Objects |

GitHub preserves source, workflows and published snapshots. Separately protect the registrar and DNS settings, proxy rules, Cloudflare bindings and data, GitHub App access and recovery keys, Actions secrets, private Admin workflows, Google identity and Search Console access, provider keys, service overrides, TLS configuration, persistent volumes and local queues. Do not commit those backups. Document which credentials can be reissued. A database export cannot recreate a Worker or its Durable Objects.

## Where D1 can grow

The four databases draw from the same daily account allowance. Track **rows read and rows written** in UTC, including index changes and cleanup. A single query can scan many rows. See [D1 billing units](https://developers.cloudflare.com/d1/platform/pricing/). The following are **planning targets after migration** for a combined 5% ceiling. They are not deployed limits. Check a full UTC day after migration and exclude one-time transfer and verification reads from steady-state estimates.

| Database | Daily reads | Daily writes | Growth risk and first response |
| --- | ---: | ---: | --- |
| coolcode-reports | 100,000 | 2,000 | Track edge HTTP history, API lookups, user settings, small snapshots and emergency queue operations. Detailed reporting runs on the VPS. |
| coolcode-robotwatch | 60,000 | 1,000 | Timed probes and retention create a baseline. Uncached archive requests and more cases can raise it. Serve delayed public snapshots, retain the heartbeat, and monitor edge queries separately from local traffic reads. |
| coolcode-provider-health | 40,000 | 700 | A cold lookup can update several records. Per-provider caps allow combined usage to grow. Cache only safe public results before D1, combine duplicate lookups and set a global budget across both API Workers. Preserve private and no-store behaviour. |
| coolcode-beacons | 15,000 | 300 | Local editing and ordinary homepage views do not touch this database. Shared views look up an ID. Saves, edits, deletes and even some rejected attempts write limiter state. Throttle before D1 and preserve existing owners' access. The storage cap alone cannot bound daily work. |
| Shared reserve | 35,000 | 1,000 | Leave room for operational changes, discrepancies, retries and unexpected growth. |
| **Account target** | **250,000** | **5,000** | Count every database, including future additions. |

Use per-database Cloudflare Analytics outside D1. Alert at 80% of either allocation or when usage trends toward exhausting it before UTC midnight. Investigate the most expensive route, cache misses, scheduled work and rejected writes. Defer optional recomputations first. Avoid storing a D1 row for each quota check. Revisit placement when a service regularly exhausts its share. A shared limit cannot guarantee isolation.

## Direct reporting handoff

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
2. Set up [encrypted off-site recovery](../services/remote-backup/README.md) with keys you generate. Publish a verified pair on the VPS, pull it from the second computer and restore a copy in isolation. Publishing and pulling are separate manual operations. The recovery point is the last successfully pulled snapshot. No automatic failover is configured.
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
