# CoolCode visitor Worker

For the remaining database move, use [Retiring the reporting D1 database](../../docs/retire-reporting-d1.md). The [direct VPS handoff](../reporting-vps/README.md) was a separate, earlier step. Leave the receiver live and the comparison timer disabled.

## Moving the remaining Visitor data

The target below requires explicit activation. A code-only release preserves existing bindings and settings. Check `STORAGE_MODE` on both Visitor and Edge before using any older D1 setup notes.

| Mode | Visitor behaviour |
| --- | --- |
| Unset or `d1` | The original `DB` handles application records. If `OUTAGE` is present it already takes precedence for retries and snapshots. Reconcile the old queue before moving it. |
| `paused` | Stop application writes for a verified final copy. Most APIs, including Admin and votes, return 503 with a 60-second retry hint. `/event` and `/event-backup` still accept deliveries. Scheduled retries and snapshot updates wait for resume. |
| `vps` | [operations-sql.js](operations-sql.js) directs `DB` to signed `operations` requests on the existing `REPORTING_VPS` bridge. Unavailable operations fail without writing to the old database. |

Both `paused` and `vps` require `REPORTING_VPS` and `OUTAGE`. Keep both API hosts, the quarter-hour trigger and existing credentials. After the verified import, check the [Edge archive](../cloudflare-edge/README.md#move-the-http-archive-to-the-reporting-vps), the owner session, a public poll read, RobotWatch and the two queues. Keep the frozen copy private.

* `operations.sqlite` holds issues, settings, sessions, API state, private sharing reports, HTTP archives and the owner route summary. Edge uses the same signed operation. RobotWatch reads completed HTTP days through the restricted `edge-summary` operation and retains its own D1 archive.
* `reports.sqlite` retains event history, traffic analysis and route samples. The local encrypted inbox handles delivery and receipts.
* `coolcode-outage` is the only D1 store used by Visitor after the switch. `OUTAGE` holds the encrypted outbox, its admission count and two public snapshots. Preview reads those snapshots via `COUNTS`. Never apply application schemas here.

## Generate and deploy

`worker.template.js`, `request-history.js`, `../../admin/request-kinds.mjs`, `agent-label.js`, `crawler-networks.js`, `tool-evidence.js`, `incident-archive.js`, `old-web.js`, `tool-activity.js`, `gateway.js`, `halifax-gateway.js`,
`inspection-gateway.js`, `parcel-corporate-gateway.js`, `screenplaces-gateway.js`,
`planehere-gateway.js`, `second-batch-gateway.js` and `shieldcheck-gateway.js` are the reviewed source.
The two app-owned adapters record their upstream path and SHA-256 in
`app-owned-modules.json`; regeneration includes them rather than overwriting
previously deployed routes.
`worker.js` is generated from them and every ID in `data/tools.json` plus explicitly measured unlisted IDs in `data/unlisted-tools.json` by
`python3 scripts/sync_operations.py`. Never hand-maintain a second tool array.

The existing `coolcode-visitor-api` Worker provides aggregate visits, private issue
reports, owner-only administration and the read-only tool APIs below. `/registry` returns public catalogue IDs
without reading visitor data or inserting a test event. It supports deployment audits.

After generating and testing a changed Worker, use the connected Cloudflare tools or:

```sh
python3 services/cloudflare-visitor/deploy.py
python3 scripts/check_live_registry.py
```

The deploy script asks locally for the existing account and a Workers Scripts Write
token. It refuses to overwrite unreviewed live changes, uploads through Cloudflare's
**content-only** endpoint, and downloads the deployed module to verify its bytes.
It preserves the storage bindings, secrets, settings, routes and database contents.
Commit `data/operations/cloudflare-deployment.json` with the generated Worker.
No token or private report belongs in Git.
For the optional `LOC_DIAGNOSTIC_CONFIG` secret, see [Newspaper receiver check](#newspaper-receiver-check).

An equivalent connected-tool deployment must produce the same verified receipt.
The operations audit rejects a generated Worker whose code hash differs from that
receipt and compares the live `/registry` response with the catalogue. The offline
homepage build can still publish while a provider deployment is blocked; that does
not mark the Worker integration complete.

See [the complete tool lifecycle](../../docs/tool-lifecycle.md).

## Visitor API hostnames

One production Worker, `coolcode-visitor-api`, serves both addresses. The primary
address is `https://api.coolcode.ca`. Keep
`https://coolcode-visitor-api.jeffdyer.workers.dev` enabled for older clients and
passive RobotWatch observation. Both reach the Worker directly and consume
the same account allowance. A VPS firewall cannot intercept either request
before invocation. Keep the original host serving requests without a redirect.

### Configure and verify

1. In Cloudflare, open **Workers & Pages → coolcode-visitor-api → Settings →
   Domains & Routes**. Confirm the production `workers.dev` address is enabled.
   If restoring the [Custom Domain](https://developers.cloudflare.com/workers/configuration/routing/custom-domains/),
   check that no other service owns the name, then use **Add → Custom Domain**
   for `api.coolcode.ca`. Cloudflare provisions DNS and TLS. The entire hostname
   belongs to this Worker. Leave `intake.coolcode.ca` on the proxied VPS.
2. Retain the storage bindings, service bindings, signing keys, scheduled trigger and
   existing protections. Deploy the reviewed Worker and verify the active
   deployment receipt. The hostname change needs no new application secrets.
3. Wait for both HTTPS checks below to pass before publishing callers. Each
   health request should return HTTP 200 with `ok` true. The backup preflight
   should return 204 and allow the site origin and POST. These probes use
   Worker requests and skip diagnostic sampling. They create no pageview.

```bash
(
  set -eu
  for host in api.coolcode.ca coolcode-visitor-api.jeffdyer.workers.dev; do
    printf '\n%s\n' "$host"
    curl -fsSi -H 'DNT: 1' "https://$host/health"
    curl -fsSi -X OPTIONS -H 'Origin: https://coolcode.ca' -H 'DNT: 1' \
      -H 'Access-Control-Request-Method: POST' "https://$host/event-backup"
  done
)
```

4. Publish the [shared API origin](../../assets/service.mjs), Admin origin
   check, metrics bridge and its content security policy together. Check
   independent tools, templates, live registry checks and automated callers.
   Verify the deployed [registry](https://api.coolcode.ca/registry), open
   Admin and try a live lookup. A saved Admin session on the original hostname
   may require a fresh sign-in. Keep credentials on their intended origin.
5. Follow the [VPS upgrade](../reporting-vps/OPERATIONS.md#existing-live-host)
   to move the poll refresh and install the host comparison. Verify direct
   intake, the public counter and poll. [Rehearse the outage](../reporting-vps/OPERATIONS.md#rehearse-without-affecting-production)
   in isolation. A successful preflight alone cannot validate the queue.

Record the UTC publication and host upgrade times separately. Use the
[RobotWatch comparison](../reporting-vps/OPERATIONS.md#robotwatch-on-the-vps)
to track remaining traffic on the original hostname. A call to either address
can still target either event route. Keep historical samples without a measured
hostname separate. Compare full UTC days with Cloudflare usage for totals.

**If the new domain fails**, restore the previous working client origins and
matching security policies together. Keep the Worker serving both hosts and
preserve `/event-backup`, the D1 queue and the same VPS receipts. Check the
published bridge after rollback. Do not redirect requests containing credentials,
delete the custom domain while clients depend on it or repeat the D1 handoff.
See the [service map](../../docs/architecture.md).

## Remembered owner access

Keep the storage settings for the current rollout phase and add the service binding `ADMIN_METRICS` to `coolcode-admin-metrics` in production. The metrics service retains its existing `COLLECTOR` binding for its own independent owner check. Code-only uploads preserve both. The saved dashboard uses this private service route for the on-demand Cloudflare report. Tab-only access continues to use the original HTTPS endpoint.

Edit `admin-session.js` and `worker.template.js`, then regenerate with `python3 scripts/sync_operations.py`. Only the owner can start a saved session. The application database creates the encrypted session table on the first successful opt-in. See [site administration](../../docs/site-administration.md) for expiry, revocation and browser requirements. Never log authorization or cookie headers.

The authenticated `GET /admin/saved/credential-inventory` route reads only the generated private JSON summary from the admin repository on main. It accepts no upstream destination or branch from the client. A missing permission leaves the inventory unavailable. The API keys panel also supports local opening of the generated report. Keep the report out of public assets, request logs and caches.

For [Data Drawer → History](../../docs/site-administration.md#data-drawer-owner-preview), `GET /admin/saved/drawer-history` reads only `reports/drawer-history.json` on `main` in the private `jsdyer/coolcode-admin` repository. The Worker requires the `https://coolcode.ca` origin, `X-CoolCode-Session: 1`, a valid remembered session and a fresh owner check. The token needs Contents read access to that repository. Tab-only sign-ins read the same file directly through GitHub.

The [Google Search Console dashboard](https://coolcode.ca/admin/#search-console) uses the same owner checks for `GET /admin/saved/search-console`. It reads only `reports/search-console.json` on `main` in the private `jsdyer/coolcode-admin` repository. The daily archive and Google authentication stay in that repository. The Worker needs no Google credentials.

Both routes ignore client-supplied destinations and branches, refuse redirects and return `Cache-Control: no-store`. Keep private reports and search terms out of logs, fixtures and public assets. Refreshing either dashboard rereads its saved report. Private GitHub Actions workflows collect the measurements independently. No new Worker binding or scheduled trigger is needed here.

After regenerating the Worker, run `node --test tests/owner-session.test.mjs` from the site repository root. Use the content-only deployment and registry checks above. Verify that a signed-out request cannot read the report and that a remembered owner can refresh History and Search Console.

## Site page counts

Run `python3 scripts/build.py` to generate the public page list and its ID allowlist from eligible static pages. The ID is the first 16 hex digits of SHA-256 of the published route. The counter reads a fixed tag and sends no visitor URL, query, fragment or account. Participating tools use the tool ID. A pageview may also carry a reduced source, a navigation category and a WebDriver flag. See [private traffic signals](#private-traffic-signals). Admin, report forms, previews, redirects and tool opt-outs remain excluded. When adding a new public section, include it in `scripts/site_pages.py` and check the built coverage test.

For a site pageview the Worker checks the ID against the public list, cached for five minutes. Missing, invalid or unknown IDs fall back to the original combined count. The otherwise empty experiment dimension on site pageviews stores that ID in the same single daily and minute increments. Featured reports select only clicks and impressions. No database migration or historical rewrite is needed. Deploy the compatible Worker first, then publish the catalogue and check the page labels under **Stats & reports**. New pages in these sections need only a site build.

### Check page attribution

Open the site page breakdown in Admin and choose **Check page counting now**, or run `python3 scripts/check_live_registry.py`. Both compare the collector’s public `GET /registry/pages` response with the published page labels. The existing catalogue audit runs the command too. This check uses the same cached list as event intake, never sends a test visit, and needs no owner token or database read. A failed refresh is reported as stale if a previous list remains usable, otherwise unavailable. Allow for cache propagation immediately after publishing pages.

The original lookup used a redirect mode unsupported by the deployed Worker’s compatibility date. It discarded the ID before saving the aggregate. The December 7, 2026 fix at 11:15 UTC requests manual redirect handling and requires a direct HTTP 200. Never follow redirects on this lookup. The original totals remain valid. A blank ID cannot be reconstructed. The dashboard distinguishes those counts from IDs missing from the current labels.

## Shared homepage poll, announcements and V2 settings

Both homepages use the same poll and settings data. Open [Homepage & polls](https://coolcode.ca/admin/#homepage)
and sign in as the owner to publish or close a poll, review past results, enter
separate offline counts, or change the announcement and links. These edits take
effect on the next fetch. They require no site build or Worker deployment.

The first request creates `community_polls`, `community_ballots` and
`community_homepage` in the application database and seeds the first question
with zero votes. Existing questions survive restarts. No extra binding or manual
migration is needed. The V2 configuration occupies a separate row in
`community_homepage`. Its initial values open Halifax shopfronts, link to
Popular records and 100 barrels, and leave the optional tool list empty.
Editing these choices leaves the original homepage lineup unchanged.

* `GET /poll` with the CoolCode origin returns the open question (or null),
  online counts, separately labelled manual counts, shared `settings` and the
  independent `v2` selection.
  If storage is unavailable the Worker returns an error. Never display that
  as an empty tally.
* `POST /poll` accepts JSON with `poll`, a private random UUID v4 `token`, and
  an optional `choice`. Send a choice key to cast or change a vote, null to
  withdraw, or omit the field to read the current selection. Each returns that
  question, totals and the selection for that key. Keep tokens out of URLs,
  analytics and logs. A closed question rejects new votes and changes but
  permits withdrawal with the original key.
* Each active ballot stores the poll ID, a poll-specific SHA-256 digest of its
  key and one choice. Withdrawal deletes the row. Votes have no names, contact
  details or IP addresses attached. The existing temporary network limiter
  allows 24 writes per five-minute bucket. People can vote again with another
  key, so totals measure ballots and cannot establish how many distinct people voted.
* Owner-authenticated `GET /admin/homepage` returns all questions newest first
  and current settings. POST to the same route with one of the actions below.
  Each successful edit returns the updated view. On HTTP 409, preserve any
  draft, reload the current values and reconcile before submitting again.

| Action | JSON fields accompanying `action` |
| --- | --- |
| `start` | `previous` open poll ID or null, `title` up to 140 characters and `options` with 2–8 distinct labels of up to 90 characters. Starting a question closes its predecessor in the same transaction. |
| `close` | `poll` ID. Results stay in the archive. |
| `manual` | `poll` ID, `manual` totals by choice ID (integers 0–1,000,000) and `previous` totals. Include all choices, even zeros. These are replacement totals for responses received separately. |
| `settings` | `settings` and `previous`, each containing an `announcement` up to 400 characters and up to three `links`. Each link needs a `title` up to 70 characters and a `url` up to 500 characters. Use a root-relative CoolCode path or an HTTPS URL on coolcode.ca or funapps.ca. Empty text and an empty list clear the notice. |
| `v2` | `v2` and `previous`, each containing one `opening` exhibit ID, an ordered list of up to four exhibit IDs in `shortcuts` and an ordered list of up to four registered tool IDs in `tools`. Each list may be empty and cannot repeat an ID. The site resolves these IDs against its current exhibits and browser tools. |

For API changes, regenerate and deploy as above. Run
`node --test tests/cloudflare-poll.test.mjs` and verify `GET /poll` with the
CoolCode Origin header. If testing writes live, withdraw test ballots with their
original keys and check the result. Never seed example votes.

## D1 daily protection and visit totals

The private routes `GET /admin/d1-budget`, `GET /admin/visit-days` and `GET /admin/verify-owner` use normal owner authorization. The last one only verifies the owner and avoids loading seven days of reports. The automatic stats request uses `live=1` so the service can pause it before running a large query. Existing manual requests remain available.

1. Review the free daily allowances and thresholds in `d1-budget.js` and the labels in `admin/d1-budget.mjs`. Keep the launch procedure and [report definitions](../../docs/site-administration.md#cloudflare-usage) in sync. The account readings use the existing service binding and timer. No visitor makes a separate analytics call.
2. Initialize the additive `budgetSchema` if deploying before the next quarter-hour. The timer also creates the table. `visit-days.js` creates its separate aggregate table on demand. No existing rows or event schemas need migration.
3. Regenerate with `python3 scripts/sync_operations.py`. Run `node --test tests/cloudflare-open-diagnostics.test.mjs tests/cloudflare-admin.test.mjs tests/visit-days.test.mjs tests/bridge-visits.test.mjs` and the Worker type check. Publish the visitor code first, then the metrics companion with both modules. Verify the 15-minute trigger, saved settings and module hashes before publishing Admin and the counting bridge.
4. Check anonymous requests to the private routes return 401. After the next quarter-hour confirm a current UTC timestamp and plausible account totals in the safeguard card. One row per date stores the most recent check time, high-water marks and first activations. A failed reading leaves the last mode intact. Simulate limits with the SQLite tests, without generating production traffic.
5. The new daily browser counts use existing pageview requests. A marked eligible open updates one row. Earlier data stays intact. The first visit after release can be a long-time reader with no saved date. Pageviews remain independent of storage availability. No additional cron, secret or VPS change is needed.

## Optional Shield Check comparison

Only use `POST /api/shieldcheck/compare` after the visitor chooses the relay.
Send JSON such as `{"domain":"www.google.com"}` with the CoolCode origin. Strip
paths and convert internationalized names to ASCII in the browser. Direct mode
must never switch to this service automatically. A relay answer describes the
Worker's network location. A visitor's local network can get a different answer.

Each comparison sends an IPv4 address question by DNS over HTTPS POST to the
eight fixed resolver profiles in `shieldcheck-gateway.js`. Keep their IDs and
hosts aligned with `jsdyer/shieldcheck/web/config.json`. No request goes to the
submitted website. The result includes the domain and an `answers` object
keyed by profile. Each entry is a standard base64 DNS reply or a short error
object. Decode with Shield Check's regular DNS parser. HTTP 200 means the
comparison ran. Inspect individual entries for failures, including in health
checks. The private outcome panel tracks the overall HTTP status.

The Worker accepts one hostname per request, rejects common private suffixes
and limits the JSON body to 512 bytes. Resolver requests have an 8.5 second
timeout and a 16 KiB response cap. They carry no user-supplied HTTP headers.
The Worker never puts hostnames or answers in its database, application logs,
URLs or cache. Cloudflare processes relay traffic and each DNS provider receives
the hostname. Their own logging policies apply. Use public names only.

The existing limits table counts comparisons per UTC minute, up to 30 per
daily salted network identifier and 180 overall. HTTP 429 includes Retry-After.
There are no new bindings, keys, migrations or background jobs. Regenerate and
deploy as described above. Verify with `node --test tests/cloudflare-shieldcheck.test.mjs`
and a public example from Shield Check. Confirm a failed resolver stays visibly
unavailable alongside successful answers. Check both direct and relay modes.

## Traffic periods

The owner report includes `lifetime` alongside the selected period. The daily
pageview sum matches the original public all-time count. Site and tool subtotals
include historical and unnamed rows. For day ranges, `outside` is an independent
sum of the other dates. For rolling windows it is null because minute coverage
is shorter and omits the current minute. The two storage tables represent the
same loads at different resolutions. See [the counter check](../preview-counter/README.md).

Owner-only GET `/admin/stats` accepts one of `days` (whole numbers 1–365, default 7), `months=3` or `hours` (whole numbers 1–48). Daily ranges include today in UTC. The three-month start is three calendar months before tomorrow, clamped to a valid date. Daily totals keep their existing schema and history.

Rolling windows cover completed UTC minutes, from the inclusive `from` timestamp up to the exclusive `through` timestamp. The `hourly` trend uses 60-minute slots starting at `from`. Short reports also return `intervals` on the same time origin, with `slotMinutes` of 5 for 1–2 hours and 15 for 3–12 hours. `available_from` gives the first observed date or minute for the selected resolution, or null before counts exist. A late start means partial coverage. Never apportion earlier daily counts across hours.

The first measured event or rolling report creates `count_minutes` and the single-row `count_coverage` marker in the reporting database. Each accepted event increments both daily and minute aggregates in one transaction. Only minute totals within 48 hours plus the current minute are kept on the next event or rolling read. The dimensions match the daily counter. Neither table adds a visitor identifier. Deploy the generated Worker before publishing the new admin controls, then compare a rolling report and a daily report. Run `node --test tests/cloudflare-{traffic,visitor}.test.mjs` from the root.

During bursts, `writeCounters` skips repeated schema and expiry checks that already committed in the same Worker instance, database and UTC minute. It stores only the minute for each maintenance function. Cold starts, concurrent calls and failed batches can repeat those checks safely. Each accepted increment still runs, and rolling reads retain their expiry checks. This saves SQL statements while keeping the same data writes. Run `node --test tests/cloudflare-open-diagnostics.test.mjs tests/tool-activity.test.mjs` after regeneration to check repeated opens, rollback and expiry.

### Private tool reach and audience overlap

The owner-only report adds `reach` for `hours=1…48` and `days=1`. A row contains only `tool`, `measured` pageviews and the distinct-address `estimate`. The dashboard uses that same numerator for views per estimated IP. Omit unsupported periods, keep unavailable measurements distinct from zero and never backfill. `breakdown` carries the peak views per minute or day and, when comparable, the earlier and later pageview totals. Hourly reports also include a sparse map of UTC minute numbers to ordinary views per tool for the private busiest-hour graph. This uses existing totals with no extra collection. Rolling reports compare equal halves. Reports covering at least three dates compare the most recent two finished UTC dates. The public total, browser payload, limiter and issue forms have independent purposes and unchanged schemas.

The visitor Worker uses a separate encrypted secret named `TOOL_REACH_KEY`. Generate it in the destination secret manager using 32 random bytes in hex. Never reuse a provider credential or commit a value. Disable automatic invocation logs, enable query redaction and keep traces off for this Worker. Verify these settings and the existing D1 and service bindings after deployment. The application never logs the inputs or maps. The existing rate limiter still uses its own temporary daily values.

For accepted tool pageviews with a Cloudflare address, HMAC-SHA-256 over a fixed purpose, UTC report end date, tool ID and address selects one of 4,096 bits. Only sparse aggregate bitmap words and a coverage count go into `reach_minutes` per tool and UTC minute. The current date and two following end dates use separate maps so a 48-hour window spanning three dates can merge one generation without counting midnight twice. Keys for matching the rate limiter, full digests and IP addresses never enter this table. The owner API merges the chosen generation using bitwise OR and applies linear counting, capped at the covered count. At 98% occupancy it withholds the estimate. Estimates can vary slightly at a UTC boundary as collisions change.

The private `breadth` estimate adds coverage (`n`) and sparse 32-bit words (`b` prefix) to the same rotating maps starting December 23. A separate HMAC purpose maps the address into one of 65,536 buckets per report end date. A tool-specific offset relabels the positions at rest. This is a statistical sketch, not an anonymity guarantee. Treat the maps as sensitive, restrict database access and never export them. Only the Worker aligns the merged period maps in memory. It counts positions occupied by one, two, three to five, six to ten or eleven or more tools. The report gives each tool its own counts for exclusive and shared positions, plus an overall distinct estimate among fully covered single-IP rows. It does not return positions, pairs or visit sequences.

Overlap counts are approximate occupied buckets. Collisions can understate reach and overstate sharing. Above 10% occupancy the split is withheld. Earlier per-tool maps remain usable, contribute nothing to overlap coverage, and are never reconstructed. An outage, absent signal or recent deployment reduces measured coverage. An address can represent a shared connection or an automated client.

The table is created on demand. Maintenance expires rows outside the last 48 hours plus the current minute on counts or recent reports. The optional write runs after the normal transaction, so an outage can lower coverage without losing views. No address, no key or a tool exclusion means no estimate contribution. GPC and DNT also stop direct event requests before counting. This collection began at 06:55 UTC on December 23, 2026.

For the [VPS handoff](../reporting-vps/README.md#3-bypass-workers-on-browser-analytics), keep the active binding throughout. If the old value is lost, back up first and replace the value in place after checking the frozen seed and before enabling direct browser intake. Use a UTC date boundary where practical. Record the change, recreate IP exclusions and keep all historical aggregates. Distinct-IP estimates spanning a rotation can overcount. Treat the affected 48-hour and seven-day windows as non-comparable. Never delete the binding or clear historical tables as a rotation step. Once direct processing is active, rotation needs a coordinated update to both writers. Run `node --test tests/cloudflare-{traffic,visitor,reach}.test.mjs tests/admin-{tool-traffic,traffic-trend}.test.mjs`, regenerate and publish as above. Confirm anonymous stats requests return 401, verify the live registry and check measured coverage under **Stats & reports** without injecting test events.

## Private API error log

[Live errors](https://coolcode.ca/admin/#errors) reads owner-only GET `/admin/errors?days=7`. Windows include today and span 1, 7 or 30 UTC dates. The response lists up to 250 groups, newest failure first, with a truncation flag. Each group contains the fixed route, status, safe reason, count, first and last failure minutes and latest successful response minute for that route within the window.

The Worker creates application table `api_outcomes` on demand. It counts 5xx, recognized shared 429 limits and explicit upstream newspaper access refusals. A shared refresh already in progress (`refresh_in_progress`) counts as a 429 even if the browser retries successfully. Check the later success time before investigating. Invalid inputs, individual throttles and ordinary misses are excluded. Successful responses update a minute marker, including cached answers. Scheduled probes also count. No queries, request bodies, client identifiers or raw provider messages enter this table. Rows older than the current 30 UTC dates are pruned on a monitored write or review. Background logging is best effort. A failure before the handler runs or while D1 is unavailable may leave no record.

The separate `api_lookup_daily` table counts the same eligible failures plus every monitored HTTP success. It stores aggregate elapsed milliseconds, count and first minute by UTC date, route, normalized status, safe code and a boolean sample marker. The marker comes from the public `X-CoolCode-Sample: service-check` header on automated Worker samples. Anyone can supply it. It grants no access, excludes no failures and cannot identify visitors. Mean time includes provider waits until the Worker has a response, excluding transfer to the browser. The same rolling deletion applies. No historical success counts are backfilled. If the daily result would exceed 6,000 groups the report omits rates and recommends a shorter window. No new binding or manual migration is needed.

Owner-only POST `/admin/errors` runs the Inspection Trail parser against a fixed incomplete response. It contacts no external source and cannot alter the visitor cache. A successful test returns a receipt for the expected 502. The GET report includes a separate `tests` list from `api_error_tests`. Keep this history independently of the 30-day visitor window. Records contain a random test ID, environment, route, status, fixed reason and times. The first entry was imported from the [local replay](../../docs/inspection-trail-replay.md) using its actual report times. Tests never count as visitor incidents.

For a new public adapter, review the fixed path in `monitoredRoutes` and safe reasons in the template. Update the [inventory](../../docs/live-dependency-inventory.md), add a [scheduled example](../../docs/external-checks.md) where useful, regenerate and deploy as above. Run `node --test tests/cloudflare-outcomes.test.mjs` from the repository root. Verify an ordinary public lookup and the private panel. Never trigger a real outage to test logging.

For Library of Congress newspaper searches, the Worker forwards validated Retry-After guidance on HTTP 502, 503 and 504. Both newspaper tools skip their single delayed retry when that header is present. Each attempt passes through normal pacing and error logging. The existing shared cooldown for HTTP 429 still applies.

## Deployment history

The owner deployed the seven-tool release with 257 catalogue IDs and new Halifax
Transit, Nova Scotia inspection, Canada Post and federal-corporation handlers.
The final deployed module was downloaded and verified at 09:11 UTC on November 25.
Canada Post quotes/outlet searches, ISED corporation details and live provincial
inspection search/reports passed production checks. Halifax live predictions,
alerts and vehicle positions also passed after correcting upstream MIME
negotiation and the Workers redirect mode, then using native bounded streaming.
The final cold trip-feed request used 8 ms CPU; all three feeds returned 200.
Canada Post opening hours also passed after accepting canonical numeric-string
day values. That release’s receipt recorded the seven-tool source. Later releases must replace it only
after downloading and verifying the actual deployed module.
Instructions for future updates are in [seven-tools-setup.md](seven-tools-setup.md).

The November 25 discovery update generates 271 catalogue IDs and adds actor credits,
Wayback capture queries and optional Wolfram answers. The owner has received the
complete source for manual deployment; publication of this source does not imply
that those new routes are live. See [second-batch-setup.md](second-batch-setup.md)
for limits, existing Secret bindings and the exact verification requirements.
The existing Screen Places and Plane Here handlers are preserved.

For a later manual update, copy the complete generated source from
[worker.js](https://raw.githubusercontent.com/jsdyer/jsdyer.github.io/main/services/cloudflare-visitor/worker.js),
preserving all existing bindings and settings. Download the deployed module,
verify its source and `/registry`, and record the resulting receipt. Deployments
through `deploy.py` continue to require exact uploaded/downloaded bytes and refuse
to overwrite unexpected live changes.

On November 30 the public `/registry` returned all 342 expected IDs, including Vacancy Window, EI Desk, Member Ledger, Radon Regions and Beach Sheet. All five tools serve their data through their project Pages sites. At that time the deployed module included manual edits outside the tool list.

On December 3 (UTC), the three existing diagnostic settings were moved from the live script into `LOC_DIAGNOSTIC_CONFIG`. A content-only deployment preserved the other bindings and runtime settings. The downloaded active module matched the generated `worker.js` byte for byte. The [deployment receipt](../../data/operations/cloudflare-deployment.json) tracks the latest verified version. Git history preserves earlier receipts.

## Public tool APIs and secrets

Use the existing Worker **Settings → Variables and Secrets → Secret**. These are
runtime bindings, never public frontend variables or files in tool repositories.
The existing four provider keys remain configured. The new Canada Post and ISED
bindings have been added as Secrets; real Canada Post and ISED requests passed
production verification on November 25, 2026.

| Tool | Secret bindings | Routes below `/api/` (GET unless noted) |
| --- | --- | --- |
| Podcast Route | `PODCASTINDEX_API_KEY`, `PODCASTINDEX_API_SECRET` | `podcastroute/search?q=`, `episodes?id=`, `feed?url=`, `show?id=`, `episode?id=` (live only, no edge or D1 response caching) |
| Channel Queue | `YOUTUBE_API_KEY` | `channelqueue/channel?id=` or `handle=`, `playlist?id=&pageToken=`, `videos?ids=`, `search?q=` |
| Recipe Math (USDA only) | `FDC_API_KEY` | `recipemath/search?q=&page=`, `food?id=` |
| Distro Pilot | None | `distropilot/project?name=` |
| Feed Harbour | None | `feedharbour/feed?url=` |
| Halifax Next | None | `halifaxnext/realtime?feed=vehicles`, `feed=alerts`, `feed=trips&stop=` |
| Inspection Trail | None | `inspectiontrail/search?q=&town=&address=&mode=`, `report?id=&q=&town=&address=&mode=` |
| Parcel Bench | `CANADAPOST_CLIENT_ID`, `CANADAPOST_CLIENT_SECRET` | `parcelbench/rates?origin=&destination=&weight=&length=&width=&height=&mailingDate=`, `offices?postal=`, `office?id=` |
| Corporate Ghosts | `ISED_CORPORATIONS_API_KEY` | `corporateghosts/corporation?id=` |
| Screen Places | `TMDB_READ_ACCESS_TOKEN` | `screenplaces/title?wikidata=` |
| Plane Here | Default `PLANEHERE_AUTH_MODE=anonymous` uses the public tier with a local ceiling of 450 calls per UTC day. To use a provisioned `ADSBLOL_API_KEY`, explicitly choose `auto` (public fallback on key rejection) or `key` (required). Both modes honour provider retry delays. | `planehere/nearby?lat=&lon=&radius=` |
| Screen Radar | `TMDB_READ_ACCESS_TOKEN` | `screenradar/person?wikidata=` |
| Domain Biography | None | `domain-biography/archive?domain=&mode=&from=&to=` |
| Measure Bench | `WOLFRAM_APP_ID` | POST `measurebench/answer` with JSON `query`. No answer cache. Keep only quota counters and link to each result. |


`/api/status` returns configuration booleans only. Successful lookups return
`{fetched_at,data}`; failures return `{error:{code,message}}` with non-2xx status.
Halifax real-time feeds are the exception: successful responses stream bounded
`application/x-protobuf` bytes and expose `X-CoolCode-Fetched-At`. The browser
decodes and filters the public feed, keeping that CPU work out of the Worker.
The captured time survives cached reads. The browser's saved private work remains
unchanged when a provider fails. Search terms and public feed URLs are sent to
Cloudflare and the relevant provider. Private notes, recipes and listening state
are not sent to this API.

Plane Here rounds the search centre to one decimal place before requesting a 60 nautical mile circle from [ADSB.lol’s documented API](https://api.adsb.lol/api/openapi.json) at `/v2/point/{lat}/{lon}/60`. The browser filters that shared result to the selected distance. Keep the fixed provider, five-minute cache and shared daily budget. The provider marks the older `/v2/lat/…/lon/…/dist/…` route as deprecated. Never probe both paths for one request. Honour a provider pause before sending another lookup.

The existing `DB` binding holds two additive tables, `gateway_cache` and
`gateway_budget`. Existing visit/report tables and administration are retained.
Ordinary cached responses have a 256-entry cap and a 500 KB response limit
(1 MB for package evidence). Halifax requires the official feed’s positive Content-Length (at most 5 MB) and
uses a native FixedLengthStream to enforce it without JavaScript per network chunk.
It uses three fixed public feed keys in the edge Cache API with 30-second
expiry. Feed responses are bounded at 5 MB and decoded/filtered in the browser;
no protobuf decode, JSON expansion or gzip work runs in the Worker.
Halifax's IIS source requires `application/protocol-buffer` in the upstream Accept
header. The relay requests identity encoding and uses `redirect: 'manual'`, rejecting
non-success responses without following them. Workers does not support the Fetch
standard's `redirect: 'error'` mode; the regression fixture enforces this difference.
Inspection and corporation details expire after five minutes. Parcel quotes and
outlet lookups are never persisted in the shared cache and return no-store.
Errors are not cached. SQL upserts enforce
shared budgets across Worker instances: 50 YouTube searches/day, 5,000 ordinary
YouTube calls/day, 500 USDA calls/hour, 1,500 Podcast Index calls/day, 3,000 feed
fetches/day and 600 Repology calls/day. Repology also has an atomic 1.1-second
spacing lease. Requests rejected by that lease do not consume its daily allowance.
Cached reads remain available after source budgets are exhausted.

Repology's source deadline is 35 seconds; inspection sessions use 30 seconds,
Canada Post/ISED requests 15 seconds, and the other providers 12 seconds. Distro
Pilot waits 45 seconds. Production Repology succeeded after 25 seconds during
verification, and a subsequent request reused the same capture. Source timeouts
return `504 source_timeout`; network failures and invalid source data remain
separate failures. Source response bodies are bounded before parsing. The app
logs only fixed source identifiers and error categories, never provider URLs or
key values.

Feed fetching uses Cloudflare's ordinary public-network `fetch` only. Do not give
it private-network/VPC outbound access. Every URL and redirect must be public
HTTPS, with no credentials, custom ports or common secret-token parameters;
callers must not submit secret-bearing feeds. No caller cookies/authorization
are forwarded. DTD/entity declarations and non-feed documents are rejected; XML
is returned as JSON text for the frontend's safe parser. This endpoint does not
scrape full articles or bypass access controls.

Backbone Compare's optional `PEERINGDB_API_KEY` belongs in that repository's
**Settings → Secrets and variables → Actions**. Its browser uses public APIs and
does not receive the secret. The other new tools need no keys; Recipe Math's
complete Canadian food dataset also works without USDA access.

## Additional provider limits and validation

The new adapters use fixed official upstream hosts and reject unsupported paths,
repeated parameters, redirects and oversized responses. Inspection queries are
limited to 1,500 shared requests/day. Halifax allows 4,000 source requests/day/feed;
short caching normally serves many visitors from each download. ISED is limited
to 50 uncached requests/minute with a shared 1.1-second spacing lease. Canada Post
uses an 80-request/minute application budget and a shared 300ms spacing lease,
including token calls. Canada Post tokens are kept only in bounded isolate memory
and expire or are replaced when the configured credentials change.

Canada Post API Key maps to `CANADAPOST_CLIENT_ID`; its matching API Secret maps
to `CANADAPOST_CLIENT_SECRET`. Use Secret bindings for both. A customer number is
not needed for the consumer counter quotes. No account pricing or label purchase
is requested. Federal details include public names and lifecycle records, with
explicit truncation flags; personal street addresses and birth dates are omitted.

Run `npm ci --prefix services/cloudflare-visitor --ignore-scripts` and
`npm run check --prefix services/cloudflare-visitor` for the dashboard JavaScript
check against pinned Cloudflare types. The JavaScript check is intentionally
non-strict to match this existing plain-JavaScript Worker; no diagnostic is
suppressed. Runtime suites exercise malformed UTF-8, source contracts, credential
redaction, cache separation and source budgets against SQLite.

### Optional native runtime verification

With an existing official workerd executable, run:

```sh
python3 tests/check_halifax_native.py --workerd /path/to/workerd
```

This local test loads the actual relay helper and checks exact, short and excess
bodies plus native cache-clone bytes and capture timestamps. It makes no provider
requests and does not deploy anything. Production CPU telemetry remains separate
from this correctness test.

## Unlisted prototypes and connection diagnostics

Unlisted tools can participate in aggregate statistics without becoming public catalogue entries. `data/unlisted-tools.json` is the reviewed source for these IDs and admin display names; they remain absent from the homepage, search catalogue and sitemap. Town Heritage uses this path. Removing noindex or promoting a prototype is a separate decision.

Browser Receipt can explicitly request `GET /api/browserreceipt/connection` with the CoolCode Origin. It returns only the visitor connection IP and available Cloudflare ASN/organization/country/edge/protocol fields; missing values are null. It accepts no query arguments, stores none of these fields, contacts no external provider and sends `private, no-store`. The shared log counts route outcomes and timing only. These are connection observations, not proof of a complete DNS resolver chain.

### Visitor charts

Set the following secrets directly on the visitor Worker. Keep the separate Actions secrets in place for weekly collection. The Worker cannot change a GitHub tracking list. A missing key disables only the relevant live lookup.

- GovGrade uses `GOOGLE_WEB_PERF_API_KEY` with the Chrome UX Report API. `POST /api/govgrade/history` takes a public HTTP(S) origin. Only Google receives the request. The result contains up to 40 overlapping 28-day periods and the phone LCP p75 in milliseconds. A 404 means no usable history. Limit new provider queries to 12 per minute globally and requests to 20 per client per five minutes.
- Headline Vault uses `MEDIA_CLOUD_API_KEY`. `POST /api/headlinevault/counts` takes `query`, `mode` (all, any or phrase) and an optional `end` Sunday. Quote one to eight words and request only collection 34412234. Return weekly matches and totals for 12 complete weeks. Pause 32 seconds between uncached provider calls across all locations and cap these at 450 per UTC day, with five lookups per client per five minutes.

Both routes accept up to 1 KiB of JSON from the CoolCode origin. The provider sees the submitted site or words. CoolCode keeps search text out of the URL and operations logs. The application database caches only dated numeric results and capture time under a salted digest for up to six hours of reuse. Clients should keep saved data available when a lookup fails and respect Retry-After. The status flags are `govgrade` and `headlinevault_counts`. Validate with `node --test tests/cloudflare-gateway.test.mjs` and a submitted chart on each page.

### Live newspaper searches

Headline Vault and Old News Oddities use `GET /api/newspapers/search` for interactive Chronicling America searches. In the existing Worker's **Settings → Variables and Secrets**, add the encrypted secret `LOC_USER_AGENT`. Use the complete single-line value issued by the Library, exactly as in the two repositories' Actions secrets. Deploy the generated `worker.js` with the existing DB binding. `GET /api/status` exposes only the `newspapers` configuration boolean.

To check the live route, search **halifax** from **1800** through **1930** in Old News Oddities. The JSON request should reach the Worker, with an archive capture timestamp and up to twelve newspaper pages. The original-source and citation links still open loc.gov. Both tools share a four-second interval between upstream searches and a one-hour result cache. The service pauses new requests for an hour after an upstream rate-limit response.

The Worker requests the fixed HTTPS Chronicling America collection with `fo=json`, `Accept: */*`, an uncompressed response and the approved server-side User-Agent. The two apps use the same validated query order. To verify pagination, wait at least five seconds after a successful search before opening the next page. Check for a different source-linked page in the results.

An error such as `loc_http_403` or `loc_http_503` gives the HTTP status LOC returned to the Worker. `loc_connection` identifies a failed connection or body read, and `loc_timeout` identifies a timed-out request. LOC rate limits continue to use `source_cooldown`. The public error omits the raw upstream body and headers.

### Newspaper receiver check

`LOC_DIAGNOSTIC_CONFIG` preserves Jeffrey’s optional Library of Congress troubleshooting check. On December 3, 2026 (UTC), the three existing settings moved from the deployed script into one encrypted Cloudflare Workers binding. Cloudflare hides its saved value. Nothing needs to be entered for day-to-day operation.

Use this check when comparing how a request sent by Cloudflare arrives at a diagnostic receiver. The JSON object has three fields.

| Field | Purpose |
| --- | --- |
| `path` | Private Worker route for the manual check |
| `target` | Fixed HTTPS receiver that records the test request |
| `userAgent` | Identity sent with that test request |

### Checking the binding from Linux

With Node.js and npm installed, run these commands as your regular Linux user. Device login lets you approve the connection in a browser on another computer.

```sh
npx wrangler@latest login --device
npx wrangler@latest whoami
npx wrangler@latest secret list --name coolcode-visitor-api
```

These commands leave the deployment unchanged. The last command lists binding names and types. A Worker binding exists in Cloudflare’s runtime. Logging in does not populate your shell environment. An empty local environment variable tells you nothing about the deployed value.

Cloudflare [hides saved Worker secrets](https://developers.cloudflare.com/workers/configuration/secrets/). Wrangler has no command to export their plaintext. To preserve the exact original, use a private copy saved when the setting was created. Leave the live binding unchanged if you only want a backup. A new secret value replaces the whole setting and can trigger a deployment.

If you already have a private copy, keep it in a password manager or a file readable only by your Linux account. For example, these commands check an existing local file without printing its contents or changing Cloudflare.

```sh
file="$HOME/.config/coolcode/loc-diagnostic.json"
chmod 600 "$file" &&
  jq -e 'type == "object" and ([.path, .target, .userAgent] | all(type == "string" and length > 0))' "$file" >/dev/null
```

This checks the shape only. To review your own copy in a private terminal, use `less "$file"`. Keep the original before editing. Avoid pasting private values into shell commands, logs or Git.

### Editing the check

The following template shows the format only. Replace every placeholder before saving a new configuration.

```json
{
  "path": "/<private-check-path>",
  "target": "https://<receiver>/<capture-path>?<valid-newspaper-search-parameters>",
  "userAgent": "<test request identity>"
}
```

Keep a private editable copy outside the repository. Cloudflare replaces the entire value on edit. Its dashboard cannot show the previous JSON. If you lack a copy, leave the binding alone until you have all three replacement settings. Changing the example in this guide has no effect on the Worker.

The path controls which requests trigger the check. Keep it private. The receiver must be one you trust and its query must pass the same parameter validation as a newspaper search. The test identity can differ from the normal search identity. It can contain contact information.

A matching manual POST makes the Worker send the configured test request. The response reports the receiver’s HTTP status and its capture ID if supplied. The ID lets the receiver operator match the test to a capture. A successful receiver check tells you the receiver answered. Test an actual newspaper search separately to confirm the archive is responding.

Headline Vault and Old News Oddities use `LOC_USER_AGENT` for ordinary searches. Leave that separate binding in place. The optional check does not run on a schedule, retry public searches or populate Live Errors. Removing only `LOC_DIAGNOSTIC_CONFIG` disables the manual check. Keep the original settings privately if you may want to restore it. Never publish the values in this repository, screenshots or issue reports.

### Nova Scotia shared inspection reports

The province can list several names or addresses with one detail ID. Validate the number of listing rows against the provincial total. Keep their order and flag shared IDs before limiting the response to 200 listings. The official detail page identifies the premises covered by its findings. Keep the parser in Inspection Trail’s `web/source.mjs` aligned with this adapter.

The existing hourly service workflow now requests `/api/inspectiontrail/search?q=food&mode=search` and checks the returned rows and count. A broken response fails that workflow even if the generic health endpoint succeeds. This uses at most one live lookup per scheduled run. The interactive admin checks skip that request. Run `node --test tests/cloudflare-inspection-gateway.test.mjs tests/service-checks.test.mjs` after building the hub. Regenerate, deploy and verify as described above. Test a shared listing against its detail page after deployment.


### Domain Biography archive checks

Wayback CDX sometimes groups a different host, a doubled slash or a query string
with an exact homepage. The Worker checks each original URL before returning or
caching it. A mixed response retains eligible rows and reports only the number
excluded. `capped` indicates the row limit, and `truncated` covers either reason
for a partial sample. Unexpected columns, invalid timestamps and wholly
out-of-scope nonempty responses still fail. The archive request has an 18-second
deadline inside the browser's 25-second limit. No new binding is required.

Run `node --test tests/second-batch-gateway.test.mjs tests/service-checks.test.mjs`
after the hub build. The hourly check requests the fixed public CIRA homepage
example, validates dates and exact hosts, and accepts a disclosed lower bound.
It shares the six-hour archive cache. Historical failures stay in the incident log.

## Mint Marks

POST /api/mintmarks/search accepts one short search from the CoolCode page. Set NUMISTA_API_KEY in the Worker’s encrypted secrets. The reviewed free plan allows 2,000 calls per month. A shared atomic counter stops at 1,900 in a UTC calendar month and spaces calls two seconds apart. Failed attempts can consume quota. No image matching, prices, pagination or bulk export are offered. Canadian circulation presets narrow issuer, denomination and year. Check the linked N# for the specific issue. The transient HTML response credits Numista and forbids caching. Monitoring counts route outcomes, sample markers and response times. Never log or persist queries, results or credentials. Recheck terms and quota before expanding.

Collector Catalogue can also POST a matched number and single-use ticket to /api/mintmarks/detail. The Worker keeps only a digest for up to 15 minutes, expiring at the UTC day boundary at the latest. Up to eight previews can follow a search. Each spends one call from the same quota. Display specifications temporarily. Show a photo only with an eligible open licence and credit. Never copy the response into saved inventory.

## Optional collection searches

All three routes accept a short search by explicit POST from CoolCode. Store keys only as Worker secrets. Search results are temporary, limited to ten links, and excluded from exports. The Worker limits each client to 12 requests a minute across these routes and each source to 30 requests a minute and 1,500 a day. Keep monitoring to paths and outcomes.

| Path | Secret | Display |
| --- | --- | --- |
| /api/arttimeline/harvard | HARVARD_ART_MUSEUMS_API_KEY | Credited object details and dates. Images open on the Harvard Art Museums site. |
| /api/headlinevault/trove | TROVE_API_KEY | National Library of Australia newspaper references only. Omit snippets, scans and article text. |
| /api/datasetexplorer/us | DATA_GOV_API_KEY | Data.gov records. Check individual publisher licences before reuse. |

## Setlist Atlas

POST /api/setlistatlas/search from the CoolCode site accepts a JSON object with artistName, tourName, cityName or cityId, venueName, countryCode, date or year, and optional page p. At least one filter is required. See [setlist.fm search](https://api.setlist.fm/docs/1.0/resource__1.0_search_setlists.html) for source fields and [terms](https://www.setlist.fm/help/terms) for display requirements.

Set SETLIST_FM_API_KEY as a secret on coolcode-visitor-api. The GitHub copy is for the optional manual connection check only. The Worker makes a direct request, limits pace and daily use, and returns a no-store response with source links. Neither the search filters nor the concert data go to the gateway cache. Keep them out of logs and examples. Check /api/status for the configured flag, then search from the live page and confirm songs and attribution open correctly. The separate Internet Archive search and local comparison work without this key.

Edit setlist-gateway.js and the dispatch in gateway.js, run python3 scripts/sync_operations.py from the hub root, then node --test tests/setlist-gateway.test.mjs. Follow the content-only Worker deployment procedure and verify the public registry before publishing the hub.

## African lakes and reservoirs

Radar Scenes serves five dated examples locally. A visitor can ask for a fresh reading or look up a different area. The three public GET routes use Digital Earth Africa’s [Waterbodies service](https://docs.digitalearthafrica.org/en/latest/data_specs/Waterbodies_specs.html) with a named CoolCode client and no key.

* `/api/radarscenes/nearby` takes latitude and longitude (`lat`, `lon`), `reach` in degrees on each side and `start` in multiples of eight. The fixed WFS query returns up to eight matching records ordered by footprint.
* `/api/radarscenes/outline` takes the WFS feature `uid` and returns its geometry.
* `/api/radarscenes/observations` takes a numeric waterbody `id` and returns source CSV, from 1984 through today in UTC. Wet area as a percentage of the historical footprint measures surface extent. Cape Town’s storage percentages come from a separate municipal file.

The Worker uses the existing request limiter, a shared 90 requests per minute and an 18-second source timeout. It does not store search coordinates or responses in the gateway cache. Hosts, projections, formats and selected properties are fixed. Requests pass no visitor headers to the provider. Check `tests/cloudflare-gateway.test.mjs` when changing the request or response shape.

## Chart Watch

`GET /api/chartwatch/list?chart=songs&country=ca` requests the current Canadian Apple Music Top 100. Both parameters are required. The response includes `chart`, `country`, `checked` (the UTC time the Worker retrieved the list), a `source` link and ordered `rows`. Each row has `id`, `title`, `subtitle` and `url`. The first row ranks first. Use `rows.length` for the displayed chart size. A failed or incomplete lookup never fills gaps by moving lower entries up.

| Provider | Chart | Country | Coverage |
| --- | --- | --- | --- |
| [Apple Music](https://rss.marketingtools.apple.com/) | `songs`, `albums` | `ca`, `us`, `gb`, `au`, `jp`, `fr`, `de` | Top 100, with a Top 50 fallback if the first feed is temporarily unavailable. |
| [Other Apple storefronts](https://rss.marketingtools.apple.com/) | `podcasts`, `episodes`, `books`, `freebooks`, `audiobooks`, `apps`, `paidapps` | `ca`, `us`, `gb`, `au`, `jp`, `fr`, `de` | Up to ten entries from the selected storefront. Books default to paid, apps to free. Availability varies by storefront. |
| [TMDB movies](https://developer.themoviedb.org/reference/trending-movies) and [TV](https://developer.themoviedb.org/reference/trending-tv) | `movies`, `tv` | `global` | First page of weekly trends, up to 20 titles. The year refers to release or first broadcast. |
| [Open Library](https://openlibrary.org/trending/weekly) | `reading` | `global` | Up to 25 works trending this week on Open Library. |

Apple and Open Library require no key. TMDB reuses the existing Worker secret `TMDB_READ_ACCESS_TOKEN`. Only the TMDB charts depend on it. Check `/api/status` for the `chartwatch_tmdb` configuration flag. Keep source attribution and provider links visible in the tool.

The Worker requests fixed URLs, rejects redirects, strips artwork and caches the current response for 15 minutes using a single replaceable D1 discovery cache entry per combination. Requests after expiry fetch a new list. There is no chart history or scheduled collection on this route. Do not use the retrieval time as the provider's publication date or assume that a storefront list represents a full week. The shared hourly limits are 400 Apple requests, 30 TMDB requests and 30 Open Library requests, in addition to the visitor limit. Open Library requests are also spaced at least 1.1 seconds apart.

Apple sometimes serves one feed size while another times out. Each chart has two fixed sizes in `chartAppleFeeds`. A network error, timeout or server error allows one retry at the alternate size for the same chart and country. Each attempt counts against the hourly allowance. Both attempts for music and the second attempt for other charts have up to ten seconds each. Other charts start with an eight-second timeout. The overall deadline is 20 seconds. Redirects, provider rate limits and invalid entries stop the lookup. Every chart links to one feed and keeps the order of that feed.

For songs and albums, the Worker checks the requested count and validates the type, ID and destination of every entry. Song links can point to an album page where the `i` parameter identifies the song. The music cache uses `chartwatch.v2` to avoid serving earlier ten-entry results. If you change the music feed sizes, update the tests and use a fresh cache version.

To change supported charts or markets, edit `chart-gateway.js` and the matching Chart Watch controls. Check feed availability for each new market. From the hub root run `python3 scripts/sync_operations.py`, `node --test tests/chart-gateway.test.mjs tests/cloudflare-gateway.test.mjs tests/cloudflare-outcomes.test.mjs` and `npm --prefix services/cloudflare-visitor run check` after installing the locked dependencies. Follow the content-only Worker deployment procedure. Confirm the registry and test the Canadian example and `?chart=reading&country=global` before publishing the tool.


## Label Compare second check

The browser sends one deliberately selected barcode via POST to `/api/labelcompare/check`. Add the encrypted secret `NUTRIGRAPH_API_KEY` to the existing Worker to enable the request. Confirm `configured.labelcompare` on `/api/status`, then use one matching package in the live interface. Leave it unset to keep only the local digit check and public comparison link. Never add credentials to a repository, the browser or a test fixture.

The handler requires the CoolCode origin, a valid check digit, database request limits and a matching response barcode. Maximum three requests per client per hour, three per minute globally and 25 per UTC day, including unsuccessful attempts. These are local ceilings. Provider limits may be lower. No scheduled requests. The lookup returns selected positive product and ingredient flags, traces and source fields for temporary display. D1 stores limits and aggregate request outcomes only. No barcode or product record is cached, logged in the application, added to history or exported. The provider has its own [privacy and usage terms](https://www.nutrigraphapi.com/legal.html). Follow the content-only release procedure above after changes.

### Signal Relics: Ingenium collection
Set the encrypted Worker secret `INGENIUM_API_TOKEN` (personal token from https://api.ingenium.ca/en/).
The browser submits deliberate searches to `POST /api/signalrelics/ingenium`.
The source receives object-only metadata requests, 20 at a time, up to 10 pages
per search. The gateway caps each client at 12 per minute, globally paces at
one request per second and caps the source at 1,000 requests per UTC day.
We store only limiter/aggregate operational counts, never searches or results.
No image retrieval, permanent archive or bulk mirror. Credit Ingenium and
link to the original catalogue record using the API's complete `id` (including part number).
The shared `objCatalogueNumber` is retained for attribution only; it is not a navigable record ID.

### Daily referring sites

The shared pageview bridge reads the parent document's referring site locally. It sends one short `via` value with the existing pageview. It does not send an extra request, the referring URL, a query, an account subdomain or a click ID. The four navigation codes are `internal`, `reload`, `history` and `unknown`. A normal external value is one registrable site. Site names do not identify the original search or distinguish webmail from search on a shared domain. An older bridge sends no source and leaves a gap in coverage.

The Worker validates the same ICANN suffix rules a second time. After accepting a pageview, it updates a separate daily `source_days` total. This table contains no page ID, IP signal, event time or browser history. For each UTC date a purpose-specific HMAC of the date and site groups matching reports. A readable domain is stored only on the third view that day. The source breakdown groups unnamed sites and sites beyond the 256-domain daily limit. It never returns a key. A failed optional source write or query leaves the main counter available. Private daily reports use the selected dates. Minute reports do not access this table.

The suffix data in `metrics/referral-suffixes.mjs` is derived from the [Public Suffix List](https://publicsuffix.org/list/) under MPL 2.0. This is a list of registration boundaries, not a list of traffic sources. Private hosting rules are deliberately omitted so account subdomains collapse to the hosting site. For an update, fetch the official list once, inspect the upstream version and licence, run `node scripts/referral_suffixes.mjs /path/to/public_suffix_list.dat`, then regenerate the Worker and run `node --test tests/traffic-sources.test.mjs`. Review the changes and deploy the Worker before Pages. Never fetch rules from a visitor's browser at a third party.

### Shared links and office records

`GET /admin/sharing?start=YYYY-MM-DD&end=YYYY-MM-DD` uses the same owner check and saved sessions as the other private reports. Dates are inclusive UTC, up to 93 days per call. Only the owner can read approved daily paths, totals, record groups and flags. See the [archive installation](../cloudflare-edge/README.md#private-sharing-archive) and [report rules](../../docs/site-administration.md#where-are-we-being-shared).

On initial external Postmark Places archive opens, the bridge can post `{domain, office}` to `https://api.coolcode.ca/share-office` after the usual counter responds. Do not pass a raw hash, query, referrer URL or event ID. This separate signal is limited to eligible browsers, one per initial navigation, and is never retried through the VPS. Keep the bridge CSP and activation helper in sync. The same-origin page restriction, opt-outs, automation check, owner exclusions, daily D1 budget and rate limit apply. The Worker checks the registered domain and the public December 18 range of 1–29,404. Review this range if the archive changes. The application database retains a keyed daily pair code until the third view permits a readable pair, with at most 256 distinct pairs per UTC day. Reports never expose that code. Regenerate with `python3 scripts/sync_operations.py` and run `node --test tests/shar*.test.mjs` before the normal content-only deployment.

### AI discovery under each domain

After a successful normal pageview, the bridge may send a separate text/plain POST to `https://api.coolcode.ca/share-ai`. Only a fixed assistant, signal (ref, tag, both), registered tool, approved landing path and control eligibility are accepted. Country comes from Cloudflare. The client checks privacy choices and browser exclusions again before its first meaningful action. It keeps the X-CoolCode-AI receipt only in memory. The code is common to a group within one minute, requires no per-visit lookup and permits actions across midnight on the landing day. An action cannot raise the count above eligible arrivals. A repeated client report could still distort the aggregate.

Apply the additive `edge_ai_sample_days` and `sharing_ai_counts` definitions in [schema.sql](../cloudflare-edge/schema.sql) to the shared application database before the freeze. After the switch verify both in `operations.sqlite`. Regenerate the public path module and Visitor Worker with `python3 scripts/sync_operations.py` after changing landing rules or catalogue IDs. Run `node --test tests/ai-sample.test.mjs tests/share-ai*.test.mjs tests/sharing-history.test.mjs`. Publish the edge collector, Visitor Worker and then Pages with the bridge CSP. Verify anonymous GET /admin/sharing returns 401, and a browser with a privacy signal posts no group. Use local fixtures for count changes.

Only the authenticated sharing report reads these tables. The bridge never sends an account credential. The Worker rejects ineligible inputs and ignores detected automation, excluded addresses, missing address information and reduced D1 modes. It limits each address to twelve reports in five minutes and admits up to 512 groups per UTC date. An unavailable group report leaves the primary counter intact. For recovery restore the last matching code in reverse deployment order, preserve both tables, and let ArchiveClock retry missed sample dates. Never rebuild actions or subtract owner guesses from cumulative totals. No VPS upgrade or new secret is required.

### Private AI sources

For fresh, non-internal navigation the bridge checks the initial navigation URL and the referring host locally. The existing request can include a fixed service plus one of ref, tag and both, or the token none or conflict. The Worker checks the token against the existing domain or unknown category before counting. An unrecognised tag provides no attribution. A recognised tag beside an inconsistent referrer or mixed tags is counted separately. Never transmit a raw query. The original browser counters and small-source rule are independent.

The private daily all-traffic stats response includes aiSources. The ai_referral_days table is created on demand, with aggregate counts of filtered opens and detected automation by UTC date, fixed service and signal. A repeated no-match marker is ignored for the same date. No backfill, cookie, external service, new binding or timer is required. Check both admin reports with tests/drawer_browser.py and run node --test tests/traffic-sources.test.mjs tests/tool-activity.test.mjs. Regenerate with python3 scripts/sync_operations.py, deploy and verify the Worker content before publishing the bridge and admin build. For rollback restore the previous bridge and dashboard first, then the previous Worker version. Keep historical rows intact.

[Try the GitHub referral experiment](../../docs/referrer-test.md) to check a normal browser navigation without an additional test event.


### Private traffic signals

Since December 24, 2026, qualifying pageviews can update additional owner-only summaries in the reporting database. The screen and supporting aggregate counts use the existing `TOOL_REACH_KEY` and honour the DNT and GPC gates. Estimated reach, audience, software and referring-site summaries are independent and can have lower coverage. First interactions use separate browser messages. The browser 404 message was retired on December 25, 2026. The report never backfills earlier views or exposes the underlying maps.

* **Automation** covers eligible tool views with an address. The Worker checks Cloudflare's optional `request.cf.botManagement.verifiedBot` first, then explicit crawler and link-preview names in the User-Agent, then recognized headless clients or scripts and finally the browser’s WebDriver declaration. The raw header is discarded. A browser label is a software claim. Only a supplied boolean increments `checked`. A false value still allows a client declaration to count. Zero checked means verification was unavailable. The remaining views are unclassified. Never infer a human count or use these signals to deny service.
* **Recent estimates** use separate HMAC purposes from tool reach and referrals. `automation_minutes` keeps three rotating 65,536-bit map generations. For a given report end date, merge all measured positions and all flagged positions independently. Count each occupied position once per set and withhold estimates above 10% occupancy. Collisions can merge different addresses. One address can carry flagged and unflagged activity. The owner receives only counts for the selected period. No tool, network or location fields are attached. The next measured tool load or recent report expires rows outside 48 hours plus the current minute. Treat all short-lived maps as sensitive. Never log, export or publish them.
* **Daily history** uses several independent tables. `automation_days` counts the same tool view categories without maps. `country_days` uses a day-specific keyed bucket of the Cloudflare country code. Only the fifth view in a UTC day stores its readable country code. Earlier groups stay pooled on every report. Missing and special values remain unknown. `network_days` stores only a broad group and count. Both connection charts cover site and tool views, without a joint breakdown. No client payload fields can set country, ASN or Cloudflare verification.
* **Network groups** use a limited reviewed list of ASNs for selected access and hosting providers. The connection can be a shared, business, mobile or VPN exit. No residential inference is made. To refresh the list, verify operator ownership against [PeeringDB](https://www.peeringdb.com/) and the operator or registry, then update `accessNetworks` and `cloudNetworks` in the template. Leave ambiguous providers unclassified. Keep the sets disjoint. No ASN, organisation, city or coordinates are stored in these tables. [Cloudflare request fields](https://developers.cloudflare.com/workers/runtime-apis/request/#incomingrequestcfproperties) describe availability.
* **GitHub traffic** for saved sessions uses three GET operations under `/admin/saved/traffic/{repository}/` for views, clones and referrers. The build generates the repository list from the shared site and catalogue. GitHub source labels are reduced to public domains or known service labels and pooled below three views. No D1 history is written from these calls.

After edits, run `python3 scripts/sync_operations.py`, `node --test tests/cloudflare-signals.test.mjs tests/signals.test.mjs tests/owner-session.test.mjs` and `npm run check --prefix services/cloudflare-visitor`. Deploy the generated module before Pages. Verify anonymous stats requests still return 401 and check coverage from normal traffic without sending synthetic events.


### Screening and daily audience comparisons

The original owner stats request returns the full counts. Append `&traffic=clear` to a period on `GET /admin/stats` to request only pageviews without recognised automation. The view covers crawlers identified by Cloudflare or their software name, scripts, previews and headless browsers by excluding their requests. Country and network never decide which views to exclude. The [public counter](../preview-counter/README.md) separately reads filtered opens, filtered pageviews and all recorded views. No traffic filter blocks access to a page.

* `screening_start` records the first covered minute. `screened_minutes` and `screened_days` keep measured and included counts by the existing tool or approved site page key. The API reports coverage beside the original number of pageviews. Older screenings ran separately and can have gaps. Never backfill older rows. The filtered response omits the raw lifetime count, featured experiments, referrals, legacy origin tables and bot charts, which use different populations.
* The old `screened_reach_minutes` and the new nested clear map both use independent rotating counters. The same qualifying address can be present in both raw and filtered estimates, even after making a flagged request. The screened minutes and marks expire outside the rolling window on the next screened pageview or filtered report. Screened CSV exports identify their coverage. A cleared filter restores the original report.
* `bot_days` only contains a date, a fixed family label, a count and how many had verified bot status. Older categories have no name. Update the ordered families in the Worker template alongside the Admin allowlist in `admin/audience.mjs`. Never accept a client-supplied name or store full browser strings. This daily table is separate from the short-term breakdown below.
* `audience_days` holds daily totals for eligible tool loads through December 25, 2026 UTC. From December 26, `audience_rollups` stores all segments in one atomic row per date. Separate sketches for unflagged loads, Canadian unflagged loads, selected access networks and their intersection use independently keyed positions per group and date. These counters contain no tool, time of day, provider or bot family. The next measured tool load or daily read clears previous days’ marks. Counts remain. The three narrower groups appear only on dates with at least five occupied positions each. Only Today includes IP estimates, withheld above 10% occupancy. Never add daily reach or overlapping groups. Never treat these segments as residential verification or a score for an individual.

Run `node --test tests/cloudflare-{signals,bot-names}.test.mjs tests/{audience,admin-traffic-export}.test.mjs` after regeneration. Exercise all five traffic filters in the Admin browser fixture. Deploy using the same binding and logging configuration as the existing visitor service.

### Database write costs and the December 26 cutover

The homepage reads a filtered subset. Every accepted pageview, including detected automation, contributes to the raw series and supporting summaries. A D1 write measures a changed row, including index changes and deletions. Batching alone does not reduce that total. Review [D1 pricing](https://developers.cloudflare.com/d1/platform/pricing/) and the account-wide UTC day in Admin. Database totals include expired rows, background archives, service errors and caches. Do not divide the total by the public counter.

The first-minute markers now update only when an earlier minute arrives. At the start of December 26 UTC the visitor service also switches event and interaction limits to `event_limits`. The primary key begins with the five-minute bucket, so expiry needs no secondary index. Each kind still has its own 240-report window and the same daily salt. Other services continue using `limits`. Cached browser 404 messages remain a zero-write response.

Before the cutover, apply [counter-2026-12-26.sql](counter-2026-12-26.sql) once to the existing reporting database. The edge collector also needs the `edge_days.summary` column described in [HTTP history](../cloudflare-edge/README.md). Deploy the compatible readers, including Robot Watch and the preview counter, before enabling compact writes. The migration leaves all recorded history in place.

Starting December 26 UTC each pageview increments the same minute and daily rows for raw, screened, included, known navigation, open and unflagged refresh totals. The four `traffic_screened_*` and `traffic_open_*` views combine previous data with those rows. Queries must use the views when reading across the transition. The independently keyed audience maps for each traffic filter share a single tool-minute row in `reach_minutes`. Old maps expire normally. The changes save four counter writes and up to two reach writes per load.

Ship the same build to all traffic before the change of date. Preserve `compactCounterDay` and both sets of readers in subsequent releases, including any rollback. Splitting one date across incompatible audience formats can lose coverage and reset a limit. There is no historical rewrite. Check the first UTC day in the 7-day and rolling reports. Compare tool and site crawler totals separately, verify retained audience thresholds and confirm that retired daily maps are null.

Run `node --test tests/cloudflare-{compact-audience,open-diagnostics}.test.mjs` after regenerating the worker. A local D1 simulation with an existing tool, known navigation, referral category and a Canadian access network measured 30 writes on the December 25 path, 22 for the initial cutover plan and 16 with the shared rows, excluding unrelated cleanup. A repeat site-page report measured 12, a typical declared crawler on a tool 19 and a first interaction another 3. New rows, source coverage, navigation and asynchronous maintenance change the cost.

### Filtered opens and spike investigation

Publish the Admin UI after both Workers support the new schema. Regenerate the Worker, run `node --test tests/cloudflare-open-diagnostics.test.mjs tests/preview-counter.test.mjs tests/admin-traffic-detail.test.mjs tests/admin-country-map.test.mjs` and follow the content-only release steps above. Additional diagnostic tables initialize automatically. Apply the counter migration above to existing tables first. No new secret, provider, client ID or script on each independent tool is required. A cached older bridge can report an ordinary pageview with unknown navigation until it refreshes.

* For the same requested window `traffic=automation` returns measured minus included, even when navigation is unknown. `traffic=reloads` counts unflagged reloads only. An unknown navigation is never inferred to be a refresh. Older reports can have totals without a corresponding network, country, agent or reach breakdown. Show missing coverage explicitly.
* The owner-only `comparison` object always covers all five measures. [edge-period.js](edge-period.js) selects matching UTC boundaries from the HTTP summaries. [traffic-comparison.js](traffic-comparison.js) counts browser reports, unflagged views, filtered opens and first interactions between those same boundaries, using complete dates and partial minutes exactly once. The end is exclusive. When comparable HTTP data is unavailable, requests are null and the browser numbers use the selected completed minutes. The detailed filter below still uses the full selection.
* `GET /admin/stats?hours=12&traffic=opens` selects unflagged `navigate` or `history` loads. `open_start` begins when a browser first reports a recognized navigation type. In `traffic_open_days` and `traffic_open_minutes`, measured equals included plus flagged plus other reloads. A flagged reload is counted only under flagged. Legacy and unknown navigation remain outside that denominator. The Worker saves the three series, coverage markers and new breakdowns in a single D1 batch. If a required statement fails, the write fails and the client gets a failure response. Reconcile the daily totals against completed minutes within retention. Check that the original count is at least the screened count and that the latter is at least the open count for the same rows.
* The old `open_reach_minutes` and the new nested opens map both use independent rotating counters. Estimate reach only within the selected population. For a rolling report, the Worker also merges tool counters within each complete minute and chart interval to show the number of covered tools and the approximate reach of a burst. Never sum minute estimates to count visitors. A minute with twenty views from one estimated address could be a testing job or a shared network.
* `detail_minutes` groups all three populations by minute, tool (or the single site bucket), validated Cloudflare ASN, fixed browser family, classification and navigation. The API returns up to 10,000 most recent groups and marks truncation. The authenticated rolling report can read these fields. The private Robot Watch collector also reads grouped minute, browser and classification counts for eligible bursts. It releases only delayed, thresholded software family totals after checking each covered minute. See [Robot Watch](https://github.com/jsdyer/robotwatch#what-did-the-software-call-itself). No country, source, version, unique address key or full header enters this table. `asn_days` holds separate sitewide counts for the three modes. The first 100 networks and a pooled remainder are available for each period. Zero means unknown. The owner can explore one network in context without blocking an operator.
* `region_minutes` and `region_days` group countries independently, using a dedicated daily keyed bucket. Only the fifth raw view that UTC day can store a readable country code. A named country needs five included views in a single UTC date within the selected window. Small groups stay pooled. Daily raw reports may use the existing `country_days` for longer coverage. The private map uses local outlines. Refresh those separately with `python3 scripts/build_country_map.py` and review attribution and the generated outlines.
* `use_minutes` and `use_days` count the first trusted pointer or keyboard press on an eligible visible tool document within 30 minutes. The shared bridge sends a single `engaged` signal only after a successful pageview response. The Worker independently checks tool, navigation, automation, origin, privacy headers and rate limits. It keeps no visit identifier, so it cannot authenticate browser claims, join the two messages or guarantee once-only behaviour from an arbitrary client. The time of interaction can differ from the open. No event target, coordinates or key value are collected.
* `unusual_minutes` and `unusual_days` count selected visitor service errors in one transaction and retain historical browser 404 categories. Routine minutes expire after 48 hours. Daily totals persist. The first scheduled scan or owner report in days imports the remaining minutes once. It reconciles overlapping daily writes with the higher count and saves the earliest available minute in `unusual_start` in the same transaction. A day can be partial. Older categories cannot be reconstructed.
* On December 25, 2026 the static `404.html` stopped sending browser reports. The [Cloudflare HTTP archive](../cloudflare-edge/README.md) now supplies hourly 404 totals and daily groupings. Keep `assets/missing-page.mjs` side-effect free. Its classifier is used to generate the edge inventory, and stale HTML can still import it. Keep the fixed historical labels in `admin/request-kinds.mjs` for older reports and incidents. Proxied HTTP responses cannot show which error pages ran JavaScript. Do not sum the overlapping sources.
* Deploy the visitor Worker first. Cached scripts sending an otherwise valid `/event` message of type `missing` receive 204 before any D1 operation, even with obsolete categories. Returning 400 would generate error writes. Publish the static build and verify that the 404 page loads the finder without the reporting module or an event POST. Run `node --test tests/missing-page.test.mjs tests/cloudflare-open-diagnostics.test.mjs services/cloudflare-edge/test-labels.mjs` and `python3 services/cloudflare-edge/generate_inventory.py --check`. No migration or change to the pageview series is needed.
* Minute tables retain the current minute plus up to 48 complete hours, cleaned on subsequent writes or relevant reads. Daily totals persist. Private responses are owner-only and uncached. Never include raw requests, report data, browser strings, IP addresses or production samples in a commit or public case study.

Verify `/health`, both registry routes, anonymous denial on `/admin/stats`, the three series in the separate preview counter’s `/total`, the bridge, homepage counter and custom 404 after release. Check counts as organic traffic arrives. A null series means missing coverage. A zero means a covered population had no included views. Never seed events to make a report look populated.

### Charity Flows import

A private, read-only job can request a numbered page of active federal
nonprofits with filing history, or the filings on a corporation number left
out of the page scan. The Worker holds the existing ISED key. The importer
uses a separate random bearer token in the Charity Flows repository secret
`NONPROFIT_EXPORT_TOKEN`. This is for a trusted server job only. No visitor
credentials or browser requests are supported. The importer publishes only
allow-listed filing fields, never the raw response.

To rotate, generate a fresh 32-byte random value encoded as 64 lowercase
hex characters. Set the SHA-256 digest of those characters (no newline) in
`nfpReaderDigest`, rebuild with `python3 scripts/sync_operations.py`, test,
deploy the verified Worker and replace the Actions secret with the original
64 characters through secure input. Test the importer before the next run.

### Private incident archive and user agents

The Visitor Worker uses the reporting database for these incidents. The separate scheduled Robot Watch collector and public feed do not read the incident archive. Run `python3 scripts/sync_operations.py` after changes to either fragment. Run `node --test tests/agent-label.test.mjs tests/cloudflare-open-diagnostics.test.mjs tests/admin-agent-report.test.mjs tests/admin-incident-archive.test.mjs`, the TypeScript check and both integration checks. Deploy the generated module using the content-only procedure and verify its hash. In Cloudflare Workers → coolcode-visitor-api → Triggers, retain the UTC cron trigger `*/15 * * * *`. The source and this trigger are separate deployment steps. No VPS change is needed.

The existing event transaction writes a fixed software label and optional bounded major version. `agent_days` keeps daily sitewide totals. `agent_minutes` adds a tool for up to 48 hours. Both have independent raw, screened and filtered-open counts. Older measurements are unavailable. The reporting endpoint returns the top 100 labels plus a remainder. The full user-agent header, minor builds, URLs, arbitrary tokens, device models and visitor identifiers are excluded. Detection still operates on the incoming header independently of the reduced label.

The first scheduled pass reads up to 48 hours of available counters. Subsequent scans resume from `traffic_archive_state` and revisit recent minutes with a two-minute lag. Check that `checked` and `through` advance (Unix minutes, through exclusive). Compare them with current UTC time. A missed run is retried from the last successful cursor. Downtime beyond the available buffer increments `gaps`. Investigate stale checks before age-out. Summary writes and cursor advancement commit together. A stale concurrent run cannot replace a newer scan.

`traffic_incidents` stores private, permanent counts when five minutes contain at least 10 loads on one tool or combined site pages, 20 loads across at least five tools, or 10 recorded visitor API errors. Older records can include browser 404s. Detection crosses UTC hour and day boundaries. A record holds up to one UTC hour of a burst. The first or last piece may therefore be below threshold. Incident and minute reach estimates require full coverage and use a single generation of rotating marks. The archive retains only scalar estimates. It keeps first interaction counts for eligible tool minutes since open measurements began. Earlier rows and excluded scopes have no interaction count. A press can land in a later minute than the open. These figures never influence the thresholds. It stores separate minute tallies by software, browser, network, navigation, signal, tool or unusual request category, grouping after 40 values per dimension. No saved marks, exact IP addresses, visitor keys, URLs, countries or referrers. Signals measured across tools are context only. Raw counts never change due to an archive scan.

Check that signed-out GET requests to `/admin/incidents` return 401. The owner list uses the same session check as stats and pages through 50 records with `before`. The `id` query selects one private record. Verify the newest scan in [Incident archive](https://coolcode.ca/admin/#incidents) and compare coverage with [User agents](https://coolcode.ca/admin/#user-agents). Keep records and exports private. Never seed production views to test the scanner.

### Crawler network checks

The visitor Worker checks the network of the counter report for an existing crawler declaration. The three traffic counts retain their definitions. The network result never grants access or changes classification. These pageview checks cover only clients that report a view. The [private Worker report](#private-bot-network-comparison) separately samples calls to the Visitor API. No individual request address is saved, passed to SQL, sent to a publisher or included in a report. Cloudflare’s optional verified bot verdict remains independent.

The existing 15-minute scanner refreshes each public list when six hours have elapsed since a successful fetch. No visitor triggers a download. Only fixed HTTPS locations in [crawler-networks.js](crawler-networks.js) are used. The private crawler_lists table holds only the publishers’ public networks, edition text and download minute. Publisher creation dates may be much older than the most recent fetch. Failed or invalid downloads leave the last good edition intact. No edition is used 24 hours after its last successful retrieval. Review freshness with the following read-only query.

```sql
SELECT source, outcome, datetime(attempt*60,'unixepoch') AS tried_utc, edition,
       datetime(fetched*60,'unixepoch') AS fetched_utc, json_array_length(prefixes) AS ranges
FROM crawler_refresh LEFT JOIN crawler_lists USING(source) ORDER BY source;
```

The 17 feeds cover [OpenAI](https://developers.openai.com/api/docs/bots) search, GPTBot, ads and user fetches separately, [Google](https://developers.google.com/crawling/docs/crawlers-fetchers/verify-google-requests) common and special crawlers separately, [Bingbot](https://www.bing.com/toolbox/bingbot.json), [Applebot](https://support.apple.com/en-us/119829), [Anthropic](https://claude.com/crawling/bots.json) shared by its three supported names, [Perplexity](https://docs.perplexity.ai/docs/resources/perplexity-crawlers) search and user fetches separately, [Common Crawl](https://commoncrawl.org/ccbot), [DuckDuckBot](https://duckduckgo.com/duckduckgo-help-pages/results/duckduckbot) and [Amazonbot, Amzn-SearchBot and Amzn-User](https://developer.amazon.com/docs/amazonbot/amazonbot) separately. Some operators share ranges between products. A matching range supports the source network only.

Each eligible claim increments a family and outcome by tool temporarily in `crawler_minutes`. Through December 25, 2026 UTC, `crawler_days` stores the sitewide totals. From December 26, `crawler_rollups` holds one daily count per tool, family and outcome. Sitewide queries sum those counts and the tool breakdown excludes the site key. A match and an outside result require a valid connection address and current list. A missing list or unusable address is unavailable. Missing product mappings are unsupported. Daily totals and selected private incident summaries persist. Through December 25, the private crawler_tool_days table also records grouped counts by UTC day, tool, family and outcome in the same batch as the view. It excludes site pages. The scheduled job in tool-evidence.js runs a one-time catch-up on available minutes, marking surviving declared names from before the first network check as unchecked. The crawler_tool_start row records the earliest covered minute and crawler_history_import marks completion. Daily names alone cannot reconstruct older tool assignments or network matches.

Robot Watch reconciles the daily report with the minute counts, even without an incident. Its tool list publishes presence for supported automatic crawlers with at least ten matched reports across eligible public tools that day. Small totals, outcomes and differences stay private. See [Everyday crawlers](https://coolcode.ca/robotwatch/#crawlers).

If the direct Common Crawl download fails, the Worker also checks the timestamped copy of the public list built by Robot Watch from the official URL. A valid copy records a reference result. The original retrieval time sets the same expiry. Check **How detection changes** in [User agents](https://coolcode.ca/admin/#user-agents) for the current state. Review new product names separately from the automatic network updates.

For a new list verify the official URL and actual schema, test exact product selection and both address families, and review the public family allowlists in Robot Watch. Run `node --test tests/crawler-networks.test.mjs tests/cloudflare-open-diagnostics.test.mjs tests/admin-agent-report.test.mjs tests/admin-incident-archive.test.mjs` after regeneration. Follow the content-only procedure and verify list freshness, the archive cursor and all three original totals. The independent Robot Watch collector also needs its own content-only deployment for any publication rule changes. No extra trigger or VPS change is needed.


## Private crawler studies

`GET /admin/behaviour?start=2026-12-25&end=2026-12-26` accepts both forms of owner sign-in and up to 31 inclusive UTC dates through today. The [collector](../cloudflare-edge/README.md#private-crawler-studies) prepares the daily summaries on its existing timer. The dashboard fetches seven dates when opened or refreshed. Sign-out clears the view. Missing captures remain gaps. The reader validates every summary, has no public fallback, and never returns the private archive of record positions. Run `node --test tests/cloudflare-visitor-behaviour.test.mjs tests/cloudflare-behaviour.test.mjs tests/admin-behaviour.test.mjs` before release.

### Owner access to recurring patterns and replays

`GET /admin/patterns?start=2026-12-25&end=2026-12-26` accepts the same two sign-in methods and 31-day UTC range as the behaviour studies. It returns `{version:1,start,end,days,cases}` with owner-only matches through the latest completed capture. A missing date is a gap. A present date can have an empty signal list. The response also includes approved interactive cases across all dates, before their public release. Send `&cases=0` on subsequent refreshes to skip the replay query and get an empty cases array. Keep the original replays only in the signed-in view.

A signal’s firstSeen and lastSeen are the exclusive UTC capture boundaries where the rule first and most recently matched. All timestamps use epoch milliseconds. An inactive signal matched earlier that day but no longer qualifies. Sampling and incomplete days can change results. The collector seals a day after midnight. The [public release](../cloudflare-edge/README.md#recognizing-recurring-crawler-patterns) keeps its own hold and uses the final matches.

1. Apply the additive `edge_pattern_private` and `edge_pattern_cases` definitions from [the collector schema](../cloudflare-edge/schema.sql) to the shared archive database. Update the visitor reader before enabling new collector labels. The visitor reads only these two tables for this report. It never reads raw evidence or compressed checkpoints.
2. Keep the reviewed IDs, SHA-256 pins and recognized names in `worker.template.js` aligned with [the collector](../cloudflare-edge/patterns.mjs). Unapproved, missing or altered replays are skipped individually. Keep real observations, credentials and response bodies out of public assets, fixtures and logs.
3. Run `python3 scripts/sync_operations.py`, then `node --test tests/cloudflare-visitor-patterns.test.mjs tests/cloudflare-visitor-behaviour.test.mjs tests/cloudflare-visitor.test.mjs` and `npm run check --prefix services/cloudflare-visitor` after installing the locked development dependencies. Use the content-only deployment and receipt procedure at the top of this file.
4. Confirm an unsigned GET receives HTTP 401. In a signed-in dashboard check the latest capture, replays and subsequent refreshes. Sign out and confirm the panel clears. The public release schedule, Worker bindings and VPS checks stay unchanged.

[Crawler matches and replays](https://coolcode.ca/admin/#crawler-patterns) loads 14 UTC dates on demand. While this panel is open and visible, Today checks for new results every four minutes. Picking an earlier end date pauses polling. The latest matching check may have occurred before a day closed. Earlier-only matches and private-only names can therefore be absent from the public archive. The replay selector keeps the original windows separate from the date filter.

After changing the charts, check the case IDs and directory snapshot against Robot Watch. Build from the root with `python3 scripts/build.py` and run `python3 tests/browser_smoke.py`. The pattern test uses synthetic data to exercise owner sign-in, all fifteen charts, polling, filters and expiry. Publish the dashboard through the normal catalogue Pages workflow after verifying both Workers.

The additional outside, focus, clock and self matches use the same authenticated endpoint. Deploy the visitor reader before the collector. The full archive stays private while the public importer waits for the release day. Replays require identical checksums on the collector, visitor reader and importer. Never bundle a pending case payload in the static site.

## Existing Old Web reporting

The deployed `old-web` event remains separate from pageviews. The existing `old_web_daily` table holds choice totals by day, experience and dimension. `GET /admin/old-web?days=7` reads the totals after owner sign-in. The pattern change preserves that path and its separate rate limit.

When updating the Old Web extracts, run `python3 scripts/sync_operations.py` to rebuild the city allowlist in the generated Worker from Canada by Year and Evening Online. Keep the city keys and subdivision rules consistent with [the evening model](../../assets/old-web/evening-model.mjs). Check them with `node --test tests/cloudflare-visitor-old-web.test.mjs` before using the content-only deployment procedure above.

## Old Web choices

Apply [old-web.sql](old-web.sql) once on the reporting database before deploying the generated Worker. This creates only the daily aggregate table. Regenerate with the [Old Web steps](../../docs/old-web.md#measuring-the-three-experiences) and use the content-only deployment procedure above. Verify the deployed module digest, configuration and receipt before publishing the site. No new binding, route, scheduled task or watchdog permission is needed.

The existing metrics bridge waits for the guide’s pageview to succeed. It sends a separate `old-web` event to `POST /event` containing just the experience and new choices. The handler in [old-web.js](old-web.js) validates fixed experience codes, year bounds and public city IDs. It screens automation and uses the existing origin and privacy checks. A separate rate bucket keeps choices from consuming the pageview allowance. The writer returns before the standard count, reach, audience, referral and pageview processing. Each request increments one to three independent totals in a single statement. The daily table contains no visitor identifier, full URL, local search text, event log or combined year and city rows.

Only the owner can read `GET /admin/old-web?days=7` with the normal dashboard credentials. An unauthenticated GET should return 401. A new deployment can be verified by reading the table and running the intercepted browser tests. Keep synthetic choices out of the live counter. For an empty interval expect a zero for each experience and empty year and city lists.

## Meaningful actions by tool

The private [Tool rankings](https://coolcode.ca/admin/#tool-rankings) and Data Drawer Website rankings use the same `/admin/stats` report. Hourly windows of 1 to 48 hours use completed minutes. Today uses the UTC date through the current minute. The first action time series always follows filtered opens. Automation and reload breakdowns omit it. Hourly reports and Today return `actionReach`. Calendar windows of 2–365 days return `dailyActions` and the first covered minute `actionReachBegan`. The table `action_days` retains counts after expiry. The first upgrade transaction copies surviving minute counts once, without turning older presses into actions.

For 2–7 UTC dates, `weeklyActionReach` and `weekViews` use independent tool-specific counters. The first weekly counter date, covered actions and covered views can differ from the first daily count. A missing estimate stays null. Each day marks seven possible report end dates inside a single sparse daily row. Only one generation enters the union for a window. No daily unique counts are added together. No IP addresses are stored. Expired rows from `action_week_marks` and `view_week_days` are deleted by the quarter-hour job and on use. The broader audience overlap counters remain minute-only.

The optional `burstReview` applies the same rule to hourly filtered opens and up to seven UTC dates. Eight or more opens in up to three consecutive minutes on one tool, with one browser family and either zero first presses or as many presses as opens, flag those minutes. The revised rule also sets aside a one-press exception at 16 or more opens across four or more known ASNs with one identified browser family. First presses are separate counts. An automation signal can be missed and a shared link can qualify. Original counts and public reports are unchanged. Require a complete per-tool review and recompute reach outside flagged minutes. Never subtract distinct counts. If a complete earlier sample still fits the rolling counters, a single rolling estimate can cover that tool while the new weekly counters fill. Otherwise partial coverage stays explicit.

The regular quarter-hour job closes the preceding UTC day after the midnight overlap. `review_marks` reuses per-tool marks for the active 48-hour buffer. `review_days` holds reduced counts and combined marks for up to seven dates, with a separate first-date calculation when a burst crosses midnight. Browser families, minute detail and network numbers are absent from this table. The `minuteSummary` response holds active-minute counts and one- and five-minute highs only for complete reviews.

`ranking_history` keeps one count-only snapshot per window and UTC date with no automatic expiry. The first scan, six-hour checkpoints and the 23:45 UTC backup are provisional. The midnight job closes the preceding date, replacing a provisional capture. Historical reports preserve measured coverage. The owner-only `GET /admin/ranking-history?tool=robotwatch&window=48h&days=30` accepts `48h` or `7d`, 30, 90 or 365 days per request and an optional `through=YYYY-MM-DD` for older pages. Use Compare saved tool counts in either ranking. Changes require two non-overlapping complete windows. Avoid adding successive windows together. Dates before collection have no snapshots.

After editing the Worker modules, run `python3 scripts/sync_operations.py`, `npm run check --prefix services/cloudflare-visitor` and `node --test tests/tool-activity.test.mjs tests/admin-traffic-history.test.mjs`. Follow the content-only release steps. Verify a signed-out history request returns 401, then verify two rows per date in `ranking_history` after the next scheduled run. No new binding or schedule is needed.

The `suggestion` event accepts only a source tool, another public tool, navigation, automation flag and show or follow. The counter omits the privacy tools, blocks reloads and automation, and keeps only daily counts per pair in `question_days`. Results are private under `/admin/tool-activity`. All new tables are created on demand. The existing scheduled job and bindings need no changes.

* The [bridge](../../metrics/bridge.mjs) waits for an accepted filtered open. On the six tools below, the first valid `used` batch doubles as the action signal. On other eligible pages with a recognised control in the main region, the browser reports the first recognised action via `POST /event` with just `type: "tool-action"`, tool ID and navigation category. It checks visibility, trusted events, the 30-minute limit, automation and privacy preferences. The separate first-press counter still works independently.
* Changes to ordinary fields and selectors, activating checkboxes or radio buttons, deliberate submissions, download links and selected task controls qualify. A custom result or map control can opt in with `data-coolcode-action` on the activating element inside the tool's main region. Leave it off wrappers, navigation and menus. Do not add the attribute to every button. Test a trusted activation, an incidental tap and a keyboard press on the live markup in a local intercepted browser. Only a qualifying action should send a signal. No input, target, URL, coordinates or key name is needed.
* The Worker checks privacy headers, origin, tool, navigation and automation signals again. An independent rate limit protects the generic action route. It cannot authenticate the browser's claim that an action followed a particular open. No session or visit identifier joins these messages. A covered open means the bridge found matching task controls when it started. Many pages enable or reveal controls later as data arrives. Coverage cannot guarantee a successful data load or catch controls inserted only after startup. Static pages with no matching controls still count as opens. Historical coverage before this check can include read-only pages.
* The reporting database creates `action_reach_minutes` and `action_reach_start` on demand. Each eligible measured open adds one coverage increment. A first action increments the signal count and atomically marks a tool-specific 4,096-bit rotating counter with its own key purpose. No raw addresses, per-visitor rows, feature names or choices go in these counters. A separate rotating daily sketch for the growth report expires with the existing 48-hour minute rows. The next eligible write, recent report or existing quarter-hour maintenance run removes rows older than 48 hours plus the current minute. The first coverage minute is retained. There is no new trigger, binding or watchdog target.
* The response contains only tool ID, covered filtered opens (`opens`), action signals (`measured`) and the distinct address estimate (`estimate`). One generation spans the full window, including a change of UTC date. A tool with coverage but no signals has zero. Older clients without coverage leave no row. Saturation yields a null estimate, and an unavailable report returns null. A signal can arrive in a later window than its open. Do not use these fields to compute a visitor conversion rate.

Use `python3 scripts/audit_action_coverage.py PATH` with saved landing pages named `<tool-id>.html` to check the catalogue and merged routes offline in Chromium. The audit uses the actual bridge selectors without running the tools or sending events. Notice Guide and PwnCheck remain excluded. Browser tests also exercise the six feature adapters and shared actions with intercepted requests. A dialog dismissal, a toolbar search and a tap on a heading never qualify. The Name Waves peak and comparison controls, Status Ledger exports and Data Drawer shuffle are scoped to their respective tools.

Run `python3 scripts/sync_operations.py`, `node --test tests/tool-activity.test.mjs tests/admin-action-reach.test.mjs tests/cloudflare-reach.test.mjs` and the standard catalogue checks. Deploy the Worker by the content-only procedure above before publishing the bridge and Admin. Verify the no-store 401 when signed out and exercise the signed-in views with intercepted fixtures. Keep synthetic activity off the live service.

## Tool Activity

[Data Drawer → Tool Activity](https://coolcode.ca/admin/#dd-tool-activity) reads owner-only daily aggregates for Business Bench, Import Trail, Gambling Regulator Watch, Robot Watch, Domain Market Almanac and Shareware Shelf. The shared same-origin metrics bridge enables this on the six tool routes, including eligible subpages. These tools already use the shared counter. No separate schedule, public listing, project release or VPS change is needed.

### Reading the reports

* **Most used features** ranks deliberate actions. Each feature contributes at most one use on a page load.
* **Tool breakdown** compares active loads (at least one supported action) with filtered opens using this edition of the bridge. A page used for three tasks contributes one active load, three feature counts and one ordinary pageview.
* **Completion rates** compares finish counts with start counts. A finish requires a start on the same document. Daily totals can cross a date boundary, so the ratios are estimates. The report suppresses undefined and impossible rates.
* **Popular selections** counts each permitted choice once per control and document. Switching from BC to Ontario and back adds one to each province. The chosen sector and region are independent totals.
* **Hidden gems** requires five or more eligible opens, fewer opens than the median of qualifying tools, and at least 50% active loads. Small samples, reading without interaction and undetected automation can all affect the rankings.

The reporting windows cover 7, 30, 90 or 365 UTC dates including the partial current day. Coverage starts with the first recorded aggregate. Earlier activity cannot be reconstructed. The original Website report still counts raw pageviews, screened views, filtered opens and first interactions independently.

### Collection and deployment

1. Apply [tool-activity.sql](tool-activity.sql) to the reporting database before updating the Worker. The additive migration is idempotent. Run the catalogue's normal operations sync and content-only Worker release. Check the deployed module digest and update the deployment receipt before publishing the site.
2. Maintain the fixed menus in [activity-commercial.json](../../assets/activity-commercial.json) and [activity-explorers.json](../../assets/activity-explorers.json). Use their companion modules to translate trusted control changes into those IDs. Keep the six opt-in routes in [the bridge](../../metrics/bridge.mjs) aligned. Never accept free-form values, full URLs, amounts, website names, file names or raw form data. Keep choice IDs stable for historical reports.
3. The existing pageview carries a coverage flag. After normal counting, an independent aggregate records eligible opens. An accepted view enables a document-local recorder for up to 30 minutes. The recorder requires a visible page, trusted events, a known open navigation and no privacy opt-out or detected automation. Concurrent marks travel together. The separate tool-activity handler on POST /event validates every mark, uses its own rate bucket and exits before pageview or first-interaction counting. The activity table contains only a UTC date, tool, dimension, fixed feature and choice IDs and a total. Identifiers for sessions and people are unnecessary.
4. Rebuild the catalogue, run the tests below and publish the reviewed source and receipt on main. Verify anonymous GET /admin/tool-activity?days=7 returns 401 with no-store. Check the signed-in panel using the intercepted browser fixtures. Never submit synthetic events to the live service.

Run from the catalogue root. The optional last two commands require a local directory containing snapshots of the published tool paths with their scripts and public data. Every browser request in these tests is intercepted.

```sh
python3 scripts/sync_operations.py
python3 scripts/build.py
node --test tests/tool-activity.test.mjs tests/activity-explorers.test.mjs tests/drawer-tool-activity.test.mjs
python3 tests/activity-commercial-browser.py
python3 tests/drawer-tool-activity-browser.py
ACTIVITY_MIRROR=/path/to/snapshots python3 tests/activity-explorers-browser.py
TOOL_ACTIVITY_SAMPLES=/path/to/snapshots python3 tests/tool-activity-browser.py
```

### Statistics recording health

Admin → Live errors shows the most recent completed Visitor API archive run. The existing quarter-hour schedule records a heartbeat after all maintenance jobs complete. The overview calls attention to a missing heartbeat or a delay over 45 minutes. A failed ranking save leaves dependent maintenance for a subsequent pass, while independent jobs still run. Check the cron history and the affected date before drawing conclusions about coverage.

The Worker creates `recording_health` on demand. Each UTC day has at most one row per fixed stage, containing the total failed operations and the last minute, plus one heartbeat row. The owner report reads the selected 1, 7 or 30 days separately from route failures. No request contents, addresses, tool names or exception text are recorded. These counts start with this deployment. Multiple operations can fail for one visit. If D1 is completely unavailable, the Worker can only emit a fixed console warning. Never replay a pageview to repair a secondary estimate.

## Owner traffic view

* Admin → My traffic reuses the local flag `coolcode:exclude-browser=1` to send the boolean `ownerTraffic` on allowed counter events. Privacy controls still disable counting. A browser or exact address match records a subset alongside the original event, once even if both match.
* Owner-only `GET /admin/ip-exclusions` lists opaque IDs, address families, dates and current connection matches. The POST form accepts `{"action":"current","days":1}`, `{"action":"add","address":"192.0.2.1","days":7}` or `{"action":"remove","id":"…"}`. Allowed days are 1, 7, 30 or 0 for no expiry. Do not put addresses in URLs. D1 stores a purpose-specific HMAC from `TOOL_REACH_KEY`, compared in memory. Recreate rules if rotating that key. Workers can cache settings for 30 seconds. The existing timer and rule access prune expired rules.
* The optional `mine=hide` on authenticated growth and growth-tools GETs returns deltas alongside unchanged primary figures. Admin subtracts only marked opens and first meaningful actions outside suspicious bursts. Action IP and tool use estimates remain separate. The Worker keeps the first supported minute in `owner_tracking_start`, stores minute totals in `owner_counter_minutes` for 48 hours and folds them into `owner_counter_days` after the original daily review closes. No IP or rule IDs enter these totals.
* An authenticated owner report or settings request from a matching current connection can estimate earlier contributions in `owner_past_totals` from up to seven UTC dates. Only the current Cloudflare connection can supply an address for this comparison. The original weekly counter positions must agree across all generations. A single-address group can contribute repeated opens. Mixed groups contribute one likely visit per matched connection unless the surviving minute counts reconcile and distinguish repeats. Count actions independently. The earlier archive never changes. A dedicated temporary match code in `owner_past_checks` prevents duplicate imports and expires after seven days.
* Regenerate with `python3 scripts/sync_operations.py`. Run `node --test tests/owner-filter.test.mjs tests/tool-activity.test.mjs tests/admin-growth.test.mjs`, the Worker type check and the owner, counter and Data Drawer browser fixtures. Deploy the Worker before publishing the bridge and Admin. Confirm the archive heartbeat, the marked and original views, saved-rule expiry and the anonymous 401 responses. No new secret, trigger or VPS service is needed.

## Private growth and search reports

The authenticated GET paths `/admin/growth` and `/admin/search-referrals` accept `days` (1–365, default 30) and an optional inclusive `through=YYYY-MM-DD`. Select earlier ranges to read older dates. These are display windows only. Both reports use the existing DB binding, owner authentication and no-store responses.

* `growth.js` runs after ranking closure on the existing quarter-hour timer. It imports surviving sealed UTC reviews without changing them. A UTC date in `growth_history` is inserted once and kept indefinitely. The rolling 48-hour and seven-day snapshots remain in `ranking_history`. The current day and an unsealed previous date are provisional. Missing coverage stays unavailable. Existing reviews keep their original rule version.
* The same schedule stores insert-only per-tool totals in `growth_tool_history` for fully reviewed dates. Backfill uses surviving reviews whose totals and rule match the original day. The authenticated GET `/admin/growth-tools` accepts up to 730 days for two periods of up to 365 days, ending with yesterday UTC or an earlier inclusive `through`. This query window never removes older history. Each day includes opens, held opens, opens outside bursts, coverage, first actions outside bursts where measured and the rule used. The client groups sections under their parent. Missing dates remain gaps.
* A separate daily 65,536-position sketch uses tool offsets inside the same short-lived action rows. Eligible positions are aligned across tools only in memory, omitting flagged minutes. Only aggregate estimates and counts survive in the growth archive. Gaps in the marks leave IP estimates unavailable. Earlier per-tool estimates cannot be summed or backfilled.
* `search-referrals.js` keeps `search_referral_days`, one count row per fixed category and Pacific arrival date. The bridge classifies locally. No additional event or browser storage is needed. Only accepted opens with instrumented controls receive an in-memory group code. It is identical across all tools and visitors in that category on that Pacific date. The bridge echoes it once on the first tool action or the first used feature batch. The Worker checks the group, date and eligibility again and only increments an existing aggregate. This is a measurement aid, never proof that an action is human. Failures go to the existing Referrers health counter. No raw referring URL, account subdomain, tool, address, request identifier or time of day is stored in the search table. The older domain-name table retains its existing disclosure threshold. All dates before the first classified report remain unmeasured.
* Regenerate via `python3 scripts/sync_operations.py`. Run `node --test tests/cloudflare-growth.test.mjs tests/tool-activity.test.mjs tests/traffic-sources.test.mjs` and the type check above. Deploy the generated Worker before the updated bridge. Verify the owner-only endpoints reject anonymous GET, the existing schedule is intact and the next quarter-hour run has preserved previous summaries. No additional secret, trigger or VPS change is required.

### Automatic HTTP case files

The owner-only patterns endpoint can include a validated `httpCases` array on a day, even when the archive of manually reviewed studies is skipped during refresh. It reads the same summary as the signal list. No extra visitor events or SQL statements are needed. Run `python3 scripts/sync_operations.py` after changing the shared validator in `admin/http-case-model.mjs`. Follow the [release order and storage notes](../cloudflare-edge/README.md#automatic-http-cases).

### Distributed traffic in Growth

The main traffic selector and the private Growth report answer different questions. Growth starts with tool opens that passed the automation and navigation checks. It takes out short bursts first and then checks for sustained activity across tools. The owner option acts last on the remaining opens and first actions. The original view counters, five traffic series and access policy stay intact. The action IP estimate includes owner activity and counts distinct network addresses with a qualifying action within a UTC day. Address sharing, changes of address, incomplete tracking and scripted actions can affect the estimate.

The shared review in `distributed.js` uses the existing per-tool minute aggregates. It groups eligible opens by browser family and UTC date with gaps of at most eight minutes. It leaves out mixed or unknown browsers, unknown networks, previously held minutes and each tool's minutes within three minutes of a first press or meaningful action. A tool must contribute at least ten opens over eight active minutes on eight networks. At least three tools must qualify, including two with at least twenty opens each. Together they must account for sixty opens spanning at least twenty minutes and thirty networks. These are indicators of possible automation. A real campaign can qualify. Missing engagement alone cannot qualify.

Growth and ranking views calculate the rule over available minutes. The Growth response reports the sum of both exclusions in `held`, with the second pass alone in `distributed`. In a fictional example, start with 500 eligible tool opens. Set aside 40 opens in short bursts and 180 in distributed waves. That leaves 280 before owner exclusions. For those tools the public total includes 280 opens, plus the site pages that pass their separate checks. Use invented figures in examples and fixtures. The current day is provisional. The first scheduled run reconciles the previous complete revised day against each archived tool, including the old short-burst counts. Only a complete match with surviving minute data receives a separate overlay. Older archives retain their recorded rule and values. The overlay never edits historical counters.

The 15-minute timer creates `distributed_reviews` automatically. The VPS replaces the provisional daily row every 15 minutes. Deployments using only D1 run these scans hourly and pause them in low and reserve modes. The normal daily close saves the final case even during savings mode. Admin reads private cases via the existing authenticated patterns report. A day can combine multiple matching waves. The public GET `/public/distributed-cases` returns only sealed cases starting 24 hours after the end of the UTC date. It provides counts, allowed tool names and hourly totals. Small groups and small remainders are suppressed. Robot Watch imports the latest 366 cases every six hours, preserves earlier files, and generates the public replay and Observatory download. No per-visit write, new credential, cron trigger, blocking rule or VPS change is required.

To update the rule, edit the source fragment, regenerate with `python3 scripts/sync_operations.py`, and run the Growth, owner, tool activity and pattern tests plus the Worker type check. Deploy the Worker content first and verify the downloaded module and receipt. Check the private case, anonymous 401 responses and the delayed public feed. Publish the Robot Watch and Observatory changes and the catalogue on their main branches. Check the staged and deployed builds, including a phone width. Use synthetic fixtures to preview a release before the delay expires.


## Reviewed public count

`public-counter.js` runs inside the existing distributed checkpoint. The same review supplies the private tool history, case and public tool deductions. Growth still excludes the site bucket. Personal filters have no effect on public numbers.

* Use approved page keys from the site minute totals. Check their sum against the independently recorded eligible site traffic for that minute. Unknown keys, mixed browser families and missing networks cannot qualify. The page key and network counts are separate aggregates. A minute with several pages can contribute page loads but cannot supply a network count for any one page.
* Check each page for eight eligible opens under one browser family within three minutes. Site pages do not have tool input telemetry. Apply the full distributed rule independently across site pages using unambiguous minutes. Never combine views from separate pages into one page’s burst.
* During an independently detected tool wave, a page can also qualify under the same browser family within eight minutes of marked tool activity. Split on gaps over eight minutes and at UTC midnight. Require at least ten opens, eight active minutes and eight networks on the page alone, using single-page minutes to meet these thresholds. Count matching page opens in the qualifying sequence only once. This deliberately leaves an isolated slow visit pattern on a single page in the total without supporting evidence.
* The first run reads the archived daily Growth checks including sealed corrections and replays the previous UTC date’s site activity while all minute records survive. Unavailable or inconsistent historical checks leave the relevant totals intact. The first two opening dates predate saved daily checks. A later review may lower the displayed total when a pattern becomes apparent.
* Each pass adds one bounded site-page query to the minute review, normally every 15 minutes on the VPS or hourly on D1. The first pass after midnight with enough context also closes the previous date. A comparison crossing a write can wait for the next tick. D1 savings can pause D1-only reviews. Local SQLite reviews continue. The read-only counter continues serving the last successful snapshot with its timestamp.
* The reporting database stores a small daily row in `counter_days` and a single reconciled row in `counter_snapshot`. The same batch writes both. No new event-time queries, timestamps per visitor, page histories, source identifiers or per-visit writes. The original views, eligible opens, tool rankings and released case records stay separate. The private stats route exposes the latest arithmetic in `counterReview`. Public responses return only the reviewed opens, its dates and the two pre-existing view totals.

After editing, regenerate using `python3 scripts/sync_operations.py`. Run the growth and counter tests and the type check. Deploy and verify the visitor Worker first. Let the existing 15-minute timer create both tables and populate the initial review, then verify the arithmetic and deploy [the counter reader](../preview-counter/README.md#publication-and-verification) and Pages. No new binding, Cron Trigger or watchdog action is required.

## Small public snapshots and VPS validation

The existing quarter-hour task updates a single rolling public_page_totals row independently of the reviewed counter. The VPS normally updates both every 15 minutes. The Worker copies the latest successful projections to `coolcode-outage` through `OUTAGE` on its existing schedule after activation. See [the counter deployment and verification steps](../preview-counter/README.md). Raw and screened totals keep their original definitions. Unchanged daily aggregates before the saved split are never reread on the public path.

The [private analytics mirror](../analytics-vps/README.md) was used before the handoff. Keep its timer disabled. The live reporting databases and their receipts now belong to the VPS.

## Reporting outage recovery

The primary browser target is the proxied VPS. The Visitor Worker accepts a final retry on `https://api.coolcode.ca/event-backup` with the original version-4 event ID. Its encrypted D1 queue and scheduled delivery also serve older Worker clients. Deploy the Worker before the browser and preserve existing secrets, bindings and the quarter-hour schedule. A receiver upgrade enables batch acknowledgement automatically. See [operations and tests](../reporting-vps/OPERATIONS.md).

## Visitor Worker usage

Open the Cloudflare panel in Admin for account usage and the latest hour of Worker activity. The owner-only requests to `/admin/vps?routes=1h` or `?routes=24h` return samples including the current UTC minute. The visitor Worker records a bounded background aggregate in VPS SQLite by minute, fixed route, method and response status. No full URL, IP, request text, browser name or delivery ID enters this table. SIN means the data centre and SG means network geolocation. The Origin header is a claim. A repeated receipt means the VPS recognized an ID. A replay of a legacy request with no original ID is indistinguishable from a new request. Pageview payloads can include rejected or repeated deliveries.

Opt-outs, congestion, VPS failures and early cancellations can leave gaps. Use account analytics for totals. Diagnostic writes back off on failure and never enter the encrypted delivery queue. After activation the quarter-hour maintenance job replaces one private `worker_route_status` summary in `operations.sqlite`. No D1 writes are needed for those measurements. Keep worker_route_minutes on the VPS. Compare GET and OPTIONS separately and inspect /event (older clients) alongside /event-backup (modern retries). After deploying the generated module, keep both routes enabled, verify the reporting probes, and check the owner panel before drawing conclusions. A snapshot taken during an upgrade may have incomplete coverage.

Expand **What reached the older /event address?** for successful HTTP 204 samples beginning with the later diagnostic release. Only fixed report categories and three format or preflight groups are stored per minute in SQLite, in the same signed background batch. No list of request headers is kept. The additional groups can cover fewer minutes than the original meter. The older endpoint advertises two hours of permission reuse for successful CoolCode preflights. Clients can apply a shorter lifetime or ignore it. The POST checks and the outage path are unchanged. Those groups describe request formats across hosts. For hostname comparisons, use the [VPS RobotWatch report](../reporting-vps/OPERATIONS.md#robotwatch-on-the-vps) after upgrading the receiver. The new `worker_host_minutes` aggregate records the hostname group in the same diagnostic batch. Keep it on the VPS.

<a id="private-claude-user-comparison"></a>

### Private bot network comparison

Deploy the generated Visitor Worker through the existing release process. Both [API hostnames](#visitor-api-hostnames) use the installed receiver. Keep the scheduled [network list refresh](#crawler-network-checks), the VPS copy of the lists and the signed reporting binding. No VPS installation, DNS change, additional credentials or blocking rules are required. Emergency delivery remains independent.

For requests claiming a supported bot name, the Worker compares `CF-Connecting-IP` in memory with a cached network list. The signed VPS connection supplies the list. No request triggers a download from the publisher. The current release recognises 30 product names across 17 feeds. Several products can share the same address ranges. A mismatch alone cannot establish impersonation.

The background batch writes counts to `worker_bot_minutes`, which SQLite creates automatically. No client addresses, raw paths or User-Agent strings enter this comparison. DNT and GPC exclusions still apply. Preserve the separate `worker_claim_minutes` table as the original Claude-User history. All new samples, including Claude-User, go to the new table. The owner route summary combines the two sources. Older snapshots without a bot field cover Claude-User only.

Check **Cloudflare usage → What called the visitor API? → Bot network checks** in Admin. The `claims` array groups calls by reported bot, receiving host, request category, method, status and network result. The summary flags the 512-group limit when reached. Smaller groups may then be missing from Admin. The scheduled owner snapshot reuses the route summary write. Compare the [read-only VPS report](../reporting-vps/OPERATIONS.md#private-bot-network-comparison) over a matching interval. Allow for delayed samples and the current incomplete minute.

### Public bot cases

[GET /public/bot-claims](https://api.coolcode.ca/public/bot-claims) reads precomputed, sealed Worker summaries from the VPS. The Worker reads up to 60 sealed dates from `worker_bot_days` in SQLite. Public reads leave the private minute tables alone. The earliest release for a UTC day is 00:00 UTC two calendar dates later. Each source needs at least ten outside observations for the same bot on the same day. An optional `.env` subtotal stays hidden if either that count or the remainder is between one and nine. Raw labels, addresses and private request details stay out of the public cases.

The [RobotWatch Pages workflow](https://github.com/jsdyer/robotwatch/tree/main/.github/workflows) archives eligible Worker cases. It separately evaluates existing public browser evidence in `archive.json` under `bots[].network`. Never pool HTTP calls with browser pageviews to cross the threshold. Verify the release delay, counts and source labels against the [service map](../../docs/architecture.md#public-robotwatch-cases). An empty public result can reflect the delay, the threshold or missing coverage.

After changing supported products, keep the Worker and [Admin labels](../../admin/worker-pressure.mjs) in sync. Run `node --test tests/worker-pressure.test.mjs tests/worker-claims.test.mjs tests/crawler-claims.test.mjs tests/crawler-networks.test.mjs` after regeneration.
