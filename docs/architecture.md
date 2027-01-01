# CoolCode service map

Reviewed 31 December 2026. [Open the full-size diagram](coolcode-architecture.svg) · [Set up the reporting mirror](../services/analytics-vps/README.md) · [Rebuild a VPS](vps-rebuild.md) · [Copy the site](copying-coolcode.md) · [Live dependencies by tool](live-dependency-inventory.md)

![How visitors reach CoolCode, how the catalogue refreshes and how traffic reaches the databases. The fourth row is a proposed migration.](coolcode-architecture.svg)

## What stays available during a failure

| Path | Ownership and dependencies | Failure behaviour |
| --- | --- | --- |
| Public website | Cloudflare DNS, HTTPS proxy and caching in front of the GitHub Pages hub and individual project sites. GitHub Actions builds and publishes reviewed files. | Existing static pages and bundled data can keep working during a VPS or D1 outage. Check DNS, the proxy and the Pages origin separately. |
| Updates | Each repository owns its refresh workflows. The [VPS watchdog](../services/refresh-watchdog/README.md) can request an overdue GitHub run every five minutes subject to cooldowns. | Existing publications remain available when a run is late. Both scheduled and dispatched runs need GitHub. Check the data timestamp as well as job success. |
| Optional VPS collection | [Source recovery](../services/source-recovery/README.md) fetches selected sources directly. A separate sender with GitHub App credentials hands approved evidence to the receiving workflows. | A local queue and cooldown state must survive a rebuild. Check the sender and receiving workflow before repeating a dispatch. |
| Live tools | Some lookups use Workers or third-party APIs. [Harbour Now](https://github.com/jsdyer/harbournow/blob/main/docs/VPS.md) has its own HTTPS proxy, container, vessel feed and SQLite volume. | Test the live observation time. A loaded map or a successful Pages build says nothing about the vessel feed. |
| Traffic and Admin | Browser events go to the Visitor API. It records counts and additional detail in D1. Edge history also imports Cloudflare analytics. The public counter reads two saved rows on a cache miss. | A tool can load while reporting fails. A request seen at the proxy, a successful event write, a filtered open and a meaningful action are different things. Keep original counts and applied deductions separately. |
| RobotWatch | Cloudflare collects evidence and publishes a delayed feed. GitHub archives and builds the public site. | A fresh page can show old evidence. Check the collector heartbeat, archive dates, release delay and the latest successful publication. Preserve historical cases. |

The scheduler, source recovery, vessel collector, RobotWatch collector and analytics mirror do different work. The VPS is a shared failure point for the jobs installed there. The source inventory describes deployable software. Run the [host inventory](../services/analytics-vps/inventory.sh) to find what is actually installed.

## Worker source and state

All ten CoolCode-prefixed Workers had corresponding source in GitHub at review time. Match deployed code before rebuilding. A Pages deployment does not reinstall Workers. Keep binding definitions, routes, domains, compatibility settings, schedules, migrations, resource identifiers and an inventory of secrets in a separate private recovery record. Compare it after every infrastructure change.

| Worker | Source | Connections to preserve |
| --- | --- | --- |
| coolcode-visitor-api | [Visitor](../services/cloudflare-visitor/worker.js) | coolcode-reports and Admin Metrics service binding |
| coolcode-admin-metrics | [Admin](../services/cloudflare-admin/worker.mjs) | Calls the Visitor API through a service binding |
| coolcode-preview-counter | [Public counter](../services/preview-counter/worker.mjs) | coolcode-reports snapshots |
| coolcode-edge-history | [Edge history and modules](../services/cloudflare-edge/) | ArchiveClock Durable Object, Cloudflare analytics and coolcode-reports |
| coolcode-robotwatch-collector | [Collector](https://github.com/jsdyer/robotwatch/blob/main/worker/collector.mjs) | Reads coolcode-reports and updates coolcode-robotwatch |
| coolcode-robotwatch | [Feed](https://github.com/jsdyer/robotwatch/blob/main/worker/feed.mjs) | coolcode-robotwatch and release delay |
| coolcode-mobility-api | [Mobility](../services/provider-apis/mobility.mjs) | coolcode-provider-health and upstream providers |
| coolcode-reference-api | [Verified deployed revision](https://github.com/jsdyer/jsdyer.github.io/blob/425e0d8432739a882a10ce12570139b804ef2aa9/services/provider-apis/reference.mjs) | coolcode-provider-health and upstream providers. At review, this Worker matched an older revision. Review the diff before any upgrade. |
| coolcode-beacons | [Beacons](../services/beacons/worker.mjs) | coolcode-beacons saved lighthouse designs |
| coolcode-thatone | [Relay](https://github.com/jsdyer/thatone/blob/main/relay/worker.mjs) | Room Durable Objects |

GitHub preserves source, workflows and published snapshots. Separately protect the registrar and DNS settings, proxy rules, Cloudflare bindings and data, GitHub App access and recovery keys, Actions secrets, private Admin workflows, Google identity and Search Console access, provider keys, service overrides, TLS configuration, persistent volumes and local queues. Do not commit those backups. Document which credentials can be reissued. A database export cannot recreate a Worker or its Durable Objects.

## Where D1 can grow

The four databases draw from the same daily account allowance. Track **rows read and rows written** in UTC, including index changes and cleanup. A single query can scan many rows. See [D1 billing units](https://developers.cloudflare.com/d1/platform/pricing/). The following are **planning targets after migration** for a combined 5% ceiling. They are not deployed limits. The parallel comparison still runs the existing D1 workload.

| Database | Daily reads | Daily writes | Growth risk and first response |
| --- | ---: | ---: | --- |
| coolcode-reports | 100,000 | 2,000 | Per-event work, limits, aggregate tables, repeated scans, Admin and edge analytics. Move ingestion, detailed review and history processing to the VPS. Keep compact snapshots and small operational records. |
| coolcode-robotwatch | 60,000 | 1,000 | Timed probes and retention create a baseline. Uncached archive requests and more cases can raise it. Serve delayed public snapshots, retain the heartbeat, and move repeated scans of the reporting day to incremental VPS processing. Those reads currently charge **reports**. |
| coolcode-provider-health | 40,000 | 700 | A cold lookup can update several records. Per-provider caps allow combined usage to grow. Cache only safe public results before D1, combine duplicate lookups and set a global budget across both API Workers. Preserve private and no-store behaviour. |
| coolcode-beacons | 15,000 | 300 | Local editing and ordinary homepage views do not touch this database. Shared views look up an ID. Saves, edits, deletes and even some rejected attempts write limiter state. Throttle before D1 and preserve existing owners' access. The storage cap alone cannot bound daily work. |
| Shared reserve | 35,000 | 1,000 | Leave room for operational changes, discrepancies, retries and unexpected growth. |
| **Account target** | **250,000** | **5,000** | Count every database, including future additions. |

Use per-database Cloudflare Analytics outside D1. Alert at 80% of either allocation or when usage trends toward exhausting it before UTC midnight. Investigate the most expensive route, cache misses, scheduled work and rejected writes. Defer optional recomputations first. Avoid storing a D1 row for each quota check. Revisit placement when a service regularly exhausts its share. A shared limit cannot guarantee isolation.

## Direct reporting handoff

The diagram at the top is the December baseline. The [January capacity audit](capacity-audit.md) explains the change. Use the [pinned release handoff instructions](../services/reporting-vps/README.md) for setup, verification and restore. A published receiver does not mean DNS, secrets or browser routes have changed.

```mermaid
flowchart TD
    B[Browser] --> C[Cloudflare proxy]
    C -->|Site assets| G[GitHub Pages]
    C -->|Direct events and totals after verification| A[Apache HTTPS]
    B -->|Older clients and Admin| V[Visitor Worker]
    V -->|Signed plans and statistics| A
    V -->|Settings, issues and cached totals| D[Reports D1]
    V -->|Encrypted retry only during outages| Q[D1 outbox]
    Q -->|Replay same ID| A
    A --> S[Local reporting service]
    S --> I[Encrypted SQLite inbox]
    I -->|Idempotent replay| R[Reporting SQLite]
    R -->|Private review| L[Robot and traffic reports]
    R -->|Read-only signed queries| T[RobotWatch collector]
    T --> H[RobotWatch D1 archive]
    H -->|Delayed evidence| P[Public cases]
    D -.->|One verified seed| R
```

1. Verify the dedicated HTTPS receiver and both signing roles. No traffic changes during installation.
2. Configure RobotWatch first. Switch the whole Visitor Worker deployment to durable capture. Leave the browser bridge on its existing route.
3. Drain old writes, stop the comparison timer, verify a frozen seed and replay accepted messages exactly once. Audit old D1 against the frozen seed. Never restore an older live writer blindly.
4. Match the reach key, confirm trusted proxy headers and check direct access. Publish the browser switch separately. Keep the Worker compatibility route for older pages. Test backups and track the remaining shared quotas.

## Small additions with a high recovery value

- Send the watchdog's existing optional heartbeat to an external monitor such as [Healthchecks](https://healthchecks.io/). Add separate success and freshness checks for the backups and collector. Monitoring on the same VPS cannot report that the host has disappeared.
- Back up consistent SQLite copies and private configuration to an independent machine, for example [restic over SFTP](https://restic.readthedocs.io/en/stable/030_preparing_a_new_repo.html) to a NAS on a private network. Keep a versioned copy the VPS cannot erase and store the recovery key separately. Respect retention for short-lived detail.
- Restore on a spare VM before any reformat. Run with outbound jobs disabled, validate the restored data and timestamps, then transfer one timer at a time. Repeat the exercise after schema changes. Keep the recovery record outside both GitHub and the VPS.
