# CoolCode refresh watchdog — maintained in GitHub

This service is maintained in `jsdyer/jsdyer.github.io/services/refresh-watchdog/`. It supersedes the standalone ZIP. The catalogue and audited workflow registry generate `targets.json` and `repositories.txt`; do not maintain a separate repository list here.

See [optional VPS source checks](../source-recovery/README.md) for direct collection when a scheduled run starts but cannot retrieve selected public sources.

## Back-to-back service reports

The GitHub outcomes job checks the read budget before starting browser checks
or timestamping a new observation. It uses the response headers from a monitored
project's workflow and run history because the general quota can differ from
the allowance for reads across repositories. It estimates two requests per
workflow plus one per four targets for additional evidence. When the remaining
budget is low and the reset is close, it waits once for up to 15 minutes and
checks again. A longer delay or a second low reading fails the job and preserves
the last complete report. A missing estimate leaves normal request limits in
force. The live API can still stop the observation if other jobs use the balance.

Read the budget and wait in the outcomes step log. The lookup samples publish
separately before this check. Verify the next saved report by matching its
run URL to the successful workflow. No VPS install or credential change is needed.

## Check a missed refresh

The CoolCode VPS runs an independent timer. GitHub still runs the collectors and publishes their results. Start with the specific project and due time, in UTC.

| Question | Where to look | What it tells you |
| --- | --- | --- |
| Is this workflow covered? | Search [targets.json](targets.json) for the repository and workflow filename. | Check the schedule, any per-workflow overrides and the published fields that the watchdog can verify. A manually maintained tool can have no target. |
| Did GitHub run the collector? | In [Update log](https://coolcode.ca/admin/#activity), select the project and **Workflow runs**. Switch to **Watchdog dispatches** for runs started by the watchdog App. | A GitHub schedule and a recovery dispatch can appear separately if GitHub starts its own run late. A weekly schedule guard only requests enablement of listed workflows. |
| Did the result reach the website? | Check [Tool outcomes](https://coolcode.ca/admin/#outcomes) and the linked metadata. | Compare the successful retrieval time with the expected refresh. A successful check can find the same source edition. A failed run can leave yesterday’s valid file online. |
| Is the VPS working? | Check the private heartbeat, then the [timer, journal and local report](#4-verify-the-installation). | Compare the report time, runtime version, `watchdog_health` and individual target findings. The hosted observer can keep reporting while the VPS is down. |

The timer runs every five minutes with up to 25 seconds of jitter. By default a run becomes eligible for recovery after half the schedule interval, capped at two hours. For example, a daily refresh due at 10:41 UTC becomes eligible at 12:41 UTC. A queued or running job normally blocks a duplicate. A manually disabled workflow stays disabled. See [recovery attempts](#continuing-recovery-attempts) for retry limits and [the queue exception](#december-10-update-for-stuck-github-queues) for superseded jobs.

### Uneven refresh intervals

[Pantry Prices](https://github.com/jsdyer/pantryprices/blob/main/.github/workflows/refresh.yml) checks on the 2nd and 23rd of each month at 09:13 UTC. The gap from the 2nd to the 23rd is 21 days. The return gap can be much shorter. Its date-only publication check allows 22 days to cover the longer gap and the missing time of day. Tool outcomes also checks the import and publication steps. A missing scheduled run is still eligible for recovery at 11:13 UTC on either due date. Changing the freshness limit does not postpone the dispatch.

## First installation

For an existing installation, [check its version](#4-verify-the-installation) before considering a [runtime update](#install-this-runtime-update).

```bash
git clone https://github.com/jsdyer/jsdyer.github.io.git
cd jsdyer.github.io/services/refresh-watchdog
sudo bash ./install.sh
```

The installer prompts locally for GitHub authentication, installs a restricted systemd service, and starts a five-minute timer. No web server, open port, database or container is required. Existing collectors, validation and GitHub Pages publication remain in their own repositories.

**Automatic target updates:** before each pass, the service downloads the current generated `targets.json` from this GitHub repository, validates it and atomically replaces its local cache. It retains validated last-good targets during a fetch failure and reports an error if the registry cannot be refreshed for more than a day (or has never been fetched). Runtime Python code is not downloaded or executed automatically.

A newly added repository must also be accessible to the existing GitHub App installation. If the App uses selected repositories, add that repository to its installation; the watchdog cannot grant itself access. Missing access is reported, not silently ignored.

## Do tool updates require a server update?

| Change | What the server owner needs to do |
| --- | --- |
| A tool's interface, parser, tests or README changes | Nothing to the watchdog. That tool's GitHub workflow runs the updated code. |
| A tool's schedule, dispatch inputs or freshness probe changes | Nothing after the reviewed registry is published here. The next watchdog pass downloads the new targets automatically. |
| A new scheduled repository is added | If the GitHub App covers all repositories, nothing. If it uses selected repositories, grant the new repository access. A target entry alone cannot grant that access. |
| A browser-only calculator or private installable tool is added | No target or server change; there is no public collector to dispatch. |
| The watchdog program, dependencies or systemd service changes | Pull the reviewed update and rerun the installer using the runtime-upgrade instructions below. Automatic target updates do not install new program code. |

## Visitor checks in the hosted observer

The GitHub observer also runs a [daily sample of public visitor tasks](../../docs/data-integrity.md#checking-the-answer-a-visitor-sees). It installs the pinned browser client in a temporary directory and uses the hosted runner's Chrome. A missing browser or interrupted test gets its own warning. Look in **Admin → Data integrity → Visitor checks** for the timestamp and the two screen results. The local watchdog does not launch a browser or require a new installation. Check the VPS heartbeat separately.

## Meadow Trove price archives · December 27

| Daily check (UTC) | Collector | Published check |
| --- | --- | --- |
| 11:17 | [Recreation Atlas](https://github.com/jsdyer/recreationatlas/actions/workflows/price-refresh.yml) checks ski tickets, pottery memberships and ice rentals. | [Price status](https://coolcode.ca/recreationatlas/data/prices/status.json) |
| 11:37 | [Market Weekend](https://github.com/jsdyer/marketweekend/actions/workflows/pages.yml) checks market, craft show and convention booth fees. | [Fee status](https://coolcode.ca/marketweekend/data/booths/status.json) |

In [Admin → Tool outcomes](https://coolcode.ca/admin/#outcomes), compare the collection step with the published `checkedAt` timestamp. Both probes flag checks older than 36 hours. An unchanged file can pass a new check while keeping its previous capture date. Meadow Trove's dates describe when the publisher checked individual prices. Market opening hours and holiday closures still require separate editorial review.

The existing timer downloads these targets automatically. If the GitHub App uses selected repositories, add `marketweekend` and confirm `recreationatlas` is still included. No runtime upgrade is required. After the next pass, check both entries for access errors.

```sh
sudo python3 -m json.tool /var/lib/coolcode-watchdog/report.json | grep -E -C 12 'marketweekend|recreationatlas'
```

## Robot Watch archive · December 24

The registry checks `jsdyer/robotwatch/pages.yml` every six hours. The workflow reads delayed summaries and publishes the validated archive. A separate Cloudflare Worker detects bursts while minute totals are available. The watchdog can request another publication. It cannot recreate expired source counts.

Check [the archive status](https://coolcode.ca/robotwatch/data/status.json) for `checked_at`. The registry flags checks older than 30 hours. The case count can stay unchanged after a successful check. The existing timer picks up this target automatically. If the GitHub App uses selected repositories, grant it access to `robotwatch`. After the next pass, run `sudo python3 -m json.tool /var/lib/coolcode-watchdog/report.json | grep -C 12 robotwatch` to check access.

## Radar Scenes credential advisory · December 19

The registry now includes `jsdyer/radarscenes/earthdata-expiry.yml`. The daily check examines a local expiry hint without contacting NASA or updating terrain. An expired, missing or nearly expired credential needs a renewal in [Radar Scenes secrets](https://github.com/jsdyer/radarscenes/settings/secrets/actions) and a new successful run. The schedule guard protects only the advisory and itself.

The existing watchdog receives this target automatically. If the GitHub App uses selected repositories, include `radarscenes` in the installation. After the next pass check access with `sudo python3 -m json.tool /var/lib/coolcode-watchdog/report.json | grep -C 12 radarscenes`. The runtime is unchanged.

## December 10 update for stuck GitHub queues

[Install the runtime once](#install-this-runtime-update) to get version `2026-12-10-queued-runs`. Registry sync alone cannot install this change.

GitHub can keep a manual run queued for days with zero jobs, even after the same workflow runs again. When recovery is due, the watchdog can set aside that listing only if all these checks pass.

* The first attempt of a scheduled or manual run is still queued and unchanged for at least a day and beyond the configured run duration.
* A later scheduled or manual run on that branch completed with success or failure.
* GitHub reports exactly zero jobs across all attempts and a second read confirms the unchanged queue entry.

The report records those IDs in `superseded_empty_queue_ids` when evaluating recovery. No run is cancelled, deleted or counted as a success. Other active work still blocks dispatch. Normal cooldowns, dispatch limits and publication checks apply.

## Explore pages in the hourly report

At minute 37 each hour GitHub schedules `service-monitor.yml` under the existing `jsdyer/jsdyer.github.io` target. The [hourly samples](../../docs/external-checks.md#explore-activities-and-directory) cover every activity in [the Explore catalogue](../../data/experiences.json), the directory and 17 site and lookup checks. Edits to `data/experiences.json` on main also trigger the workflow. The directory check compares each launch link and both recommendations with destinations in the published HTML. It also verifies each trail follows the first recommendation at every step, checks the ordered links and verifies each card links back to its trail. Admin groups the saved checks by trail using the public index. The 100-event history limit does not cap the number of pages observed by the VPS. The page count comes from the catalogue at run time. The ten original project checks keep their IDs, module checks and controls. Each page has a separate streak, including pages that share a tool and the two topic guides, Old Web Explorer and Canadian Data Quiz Night. This adds no pageview IDs.

The [From the archives trail](https://coolcode.ca/explore/#trail-archive) has three checks with separate streaks, `long-distance`, `bc-hydro-history` and `robintrack-replay`. Each checks the page markers, canonical URL, script reference and four controls. The [browser tasks](../../docs/external-checks.md#project-pages-with-application-checks) also check results on phone and desktop under the three parent tool IDs. The rates and holder counts are fixed editions. Keep the existing weekly telecom and monthly appliance checks separate from this material. No collector, permission change or VPS update is needed.

A first push can run beside Pages publication. It checks the already published activities and leaves `explore-index` for the first hourly or manual sample. After that sample, relevant pushes check the directory too. Verify its ID and the activity IDs in the public report, since a successful workflow alone cannot confirm membership.

On each pass that includes the monitor, the watchdog reads the [public report](https://raw.githubusercontent.com/jsdyer/jsdyer.github.io/collector-outcomes-log/service-checks.json). Compare its `run_id` and `checked_at` with the private `service_checks` summary. A failed page appears by check ID even when its parent or another page in that project succeeds. A failed sample can coexist with a successful execution heartbeat. Use [Admin → Service status](https://coolcode.ca/admin/#services) for the page links and full history.

```bash
sudo python3 -m json.tool /var/lib/coolcode-watchdog/report.json | grep -A 25 '"service_checks"'
```

The VPS observes the report and handles missed runs through the existing workflow target and 60-minute recovery cooldown. The VPS does not repeat the page requests. This change adds no per-page collector, GitHub App permission, runtime upgrade or timer change. Satellite Pass keeps its separate orbital data refresh. A passing HTML check alone cannot confirm current orbital elements or a successful weather lookup.

## December 7 update for hourly service checks

One workflow, `service-monitor.yml`, publishes both the hourly lookup samples and the tool update report. A single timed-out lookup can fail the run even when both reports were saved. If GitHub misses subsequent scheduled runs, the old six-hour recovery interval could leave both reports overdue.

The watchdog can now retry this monitor one hour after its last recovery attempt. The normal schedule grace, active-run checks, dispatch budget and GitHub rate limits still apply. Other workflows keep their existing retry intervals. This changes how often the watchdog can request a new inspection. It does not retry individual tool updates or clear earlier failures.

The current watchdog picks up the per-workflow interval on its next successful registry sync and recalculates any pending retry from the last dispatch attempt. No install, timer restart or state reset is needed for this change.

## December 4 update for hourly service checks

This change first shipped in `2026-12-04-service-samples`. The existing timer and credentials are sufficient.

Older installations already monitor `service-monitor.yml` as a scheduled workflow when it appears in the registry. A failed sample fails that run. The normal due time, grace period, active-run checks and recovery cooldown apply. A successful run in the same due window can still satisfy the scheduler. A workflow verdict alone cannot identify the failing lookup.

With this update, each pass that includes the CoolCode service workflow also reads its [public report](https://raw.githubusercontent.com/jsdyer/jsdyer.github.io/collector-outcomes-log/service-checks.json) without credentials. Look for `service_checks` in the private report and systemd journal. It gives the sample time, run ID, total checks and failed IDs with HTTP status and consecutive failed **samples**. Repeated five-minute reads of the same hourly sample leave that streak unchanged. An HTTP 200 can still fail content validation. A missing HTTP response has a null status.

- `passed` means the latest readable sample passed and is at most two hours old.
- `failed` identifies failures in a recent sample.
- `stale` means the report is over two hours old. Any failures shown belong to that old sample.
- `invalid` or `unavailable` means the report could not be validated or retrieved. Check the runner and publication step.

For details, visit [Service status](https://coolcode.ca/admin/#services) or open the [workflow history](https://github.com/jsdyer/jsdyer.github.io/actions/workflows/service-monitor.yml). The public file can lag publication by several minutes. The VPS reads the latest sample only. GitHub retains the history. Individual visitor requests outside the shared Worker remain outside its private log.

A sample finding contributes one error to overall report health. Reading the summary never dispatches anything or changes the execution heartbeat. A green Healthchecks ping can therefore coexist with failed lookups. This update adds no notification destination. For independent alerts see the [monitoring guide](../../docs/external-checks.md).

## December 8 petition, street, merger and outage histories

The registry checks Power Return hourly, Petition Pulse daily, and Licence Streets and Merger Diary weekly. The timer picks up the published registry automatically. If the GitHub App has selected access, include `powerreturn`, `petitionpulse`, `licencestreets` and `mergerdiary`. Check the next server report for access failures. No runtime upgrade is needed. Radar Scenes, Doctor Compass and the Market Weekend calendar use reviewed editions.

## December 8 licence, bank and vehicle lookups

The generated targets add daily Device Ledger checks and weekly Bank Family and Food Licence checks. Notice Garage reads Recall Radar’s monthly vehicle file. Its retrieval date has a separate 40-day freshness check on the existing Recall Radar job. The VPS runtime is unchanged. If the App uses selected repositories, check access for `deviceledger`, `bankfamily` and `foodlicence` in the next server report.

## Earlier service health and collector changes

The generated registry adds Canada Board (weekdays), Selfhost Finder (weekly),
Car Bench and Signal Relics (monthly), and the new monthly Tariff Bench appliance
collector. Charge Gaps gains an AFDC probe; Rack Expiry and Inflation Basket gain
separate checks for their additional datasets. Tariff prices remain manually
reviewed. Existing all-repositories App access covers these repositories. Target
changes arrive automatically; they do not install the runtime fix.

Browser Receipt, Session Harbour, Heat Bench and DIN Compare need no scheduled
collector. [Town Heritage](https://coolcode.ca/townheritage/) is now publicly listed.
Its place selections are refreshed manually, so it has no watchdog target. The optional
DNS observer is a separate VPS service.

## November 30 Canadian data collections

The watchdog checks thirteen additional source refreshes. Consultation Watch, Bill Clock, Terminal Pulse, SARA Atlas, Ballot History, Pollutant Ledger and Research Grants publish their checked capture date at `data/index.json`. Headline Vault, Occurrence Atlas, Grid Pulse, Library Workbench, Spectrum Explorer and Harbour Now each publish `status.json` under the new collection’s page. The generated targets contain their exact URLs, collection steps and expected intervals. The existing watchdog downloads these targets on its next pass.

Civic Lookup’s 343 profiles use a fixed 2021 Census edition on 2023 electoral boundaries. Its README identifies the source archive, checksum and manual rebuild command. The representative lookup queries Open North when a visitor searches.

## Shared collection after the December 26 moves

The Ferry Counts daily timetable and monthly SeaBus passenger checks run separately. The monthly job verifies the same passenger edition at both published URLs. Donair After Dark checks both menus weekly. Its Clam Counter receipt records the last successful source check, while editorial prices retain their own review dates. Science Arcade runs the monthly GWOSC comparison alongside the separate weekly planet check. Photo Lab and Map Editions publish their additional tools during the normal build.

These hosts were already covered by the registry. An existing installation picks up the replacement targets during its regular sync.

## Earlier registry additions

Park Ready and Clam Counter added scheduled work: park/advisory collection and menu
source-change checks respectively. At that point Tariff Bench used only reviewed
rate editions; its appliance collector is registered in the current release.
Basket Math remains a local calculator. Those earlier additions changed the
registry, not the installed watchdog program. Confirm the next
server report sees any newly granted repositories; a public GitHub deployment
cannot confirm the private server's credentials or running version.

The earlier eleven-app release added five collector targets: `tripbrief` (hourly),
`portwindow`, `distropilot` and `backbonecompare` (daily), and `recipemath`
(monthly). Their
published `data/status.json` files supply actual `checked_at` timestamps; alert
ages are six hours, 72 hours for the daily jobs, and 45 days for Recipe Math.
The other six new apps fetch data on demand or calculate locally and need no
collector target. This release requires no watchdog runtime reinstall. If its
GitHub App uses selected repositories, grant those five repositories access and
confirm the next private server report sees them.

The seven practical apps add six scheduled repositories: `halifaxnext`,
`inspectiontrail`, `carecompass` and `weatherwindow` (daily), `fuelwindow`
(twice daily) and `wagewindow` (weekly). `parcelbench` uses on-demand Canada Post
requests and needs no scheduled collector. The existing `tide-and-dark` repository
also adds a daily official CHS daylight collector beside its monthly modeled
night-tide workflow. The registry contains reviewed successful-check probes and
exact collection step names; source edition dates remain separate from successful
download dates. Failed imports retain the earlier good data and its check time.

These additions do not change the installed watchdog program. Its next pass
downloads the generated targets from GitHub. An installation restricted to selected
repositories needs access to the six new scheduled repositories listed above.
The private server report must confirm that access; passing public GitHub CI does
not prove the server's credentials or installed runtime version.

## Service Promise, Meet by Time and Rebate Routes

The registry checks the Service Promise inventory monthly, the Meet by Time
Halifax schedule daily and the Rebate Routes directory weekly. The probes read
the collection time so a new check can succeed even when the edition is unchanged.
The existing all-repositories installation picks up the three targets automatically.
Confirm the three collector outcomes in the private report after their next due runs.

## November 25 discovery batch

The generated registry adds the previously published collectors for Address Chronicle,
Budget Mirror, Canada Pulse, Move Bench and Screen Places, plus Civic Revision and
Open Seed. Civic Revision checks every six hours; Open Seed checks daily. Wage
Window, Housing Pulse and Release Receipt keep their existing schedules and gain
explicit probes for their additional CPI, compatible-series and watchlist datasets.
That batch accounted for 190 scheduled workflows; `targets.json` is the current
inventory and includes subsequent additions.

This batch changes targets and documentation only. **No watchdog runtime reinstall
is needed.** The existing all-repositories GitHub App installation covers the added
repositories; the next pass downloads their targets automatically. The private
server report remains the place to confirm dispatch access and actual collection
outcomes. Notice Guide and Measure Bench have no scheduled collection.

## What changes

- GitHub's existing schedules continue running. The Linux server checks for a successful refresh covering the most recent due occurrence, allowing a grace period for normal queueing.
- It recovers workflows disabled specifically for inactivity. Manually disabled workflows stay disabled.
- It dispatches missed or failed refreshes, avoiding jobs already queued or running. It attempts at most ten dispatches per pass. Unresolved refreshes keep receiving recovery attempts at least six hours apart by default (up to four per day), without a lifetime attempt limit.
- A successful dispatch request is **not** reported as a successful refresh. Later passes check the completed run and, where configured, the actual published data timestamp.
- Published freshness checks use reviewed collection/check timestamps from `data/operations/freshness.json` in the hub. Old upstream observations and intentionally retained captures are not silently treated as fresh. Every scheduled data-publishing workflow has a reviewed probe; the six workflow-only exceptions are listed below. The generated `targets.json` is the current inventory.
- An optional Healthchecks-compatible heartbeat monitors watchdog execution: completing checks, requesting eligible recovery and saving the report. Collector failures and stale data stay in reports without failing this heartbeat. Without that URL, reporting is local through the JSON report and systemd journal.

The separate weekly GitHub schedule guards are an immediate mitigation, not a documented exemption from GitHub's inactivity policy. This server provides the independent scheduling backstop. **Execution and publication still depend on GitHub Actions**; migrating the collectors themselves to your server would be a separate step.

## Published timestamp coverage

Every scheduled data-publishing workflow has a published timestamp check. The catalogue refresh publishes the highlights check time at `/latest/status.json`.
The remaining five jobs monitor credentials or audit existing material without publishing a
source-data snapshot.

| Repository | Workflow | Purpose |
| --- | --- | --- |
| `atlanticdial` | `station-schedules.yml` | Check station schedule pages for changes |
| `jsdyer.github.io` | `canada-probes.yml` | Check Canadian source access |
| `jsdyer.github.io` | `catalogue-audit.yml` | Audit repository and deployment integration |
| `jsdyer.github.io` | `service-monitor.yml` | Monitor services |
| `radarscenes` | `earthdata-expiry.yml` | Check the local Earthdata expiry window |

Checks use the date of a successful source retrieval or validation, including an
unchanged response. Source edition dates, historical observations and manual
review dates are not refresh dates. Existing date-only fields retain their
one-day precision allowance. A retained fallback keeps its original date.

Prefix Diary publishes a date-only successful-retrieval field and refreshes
Tuesday–Saturday at 10:22 UTC. Its reviewed maximum age is four days (345600
seconds): the three-day Saturday-to-Tuesday gap plus one day for date precision.
The generic daily limit incorrectly flagged Saturday's snapshot on Tuesday morning,
before another run was due. This tolerance does not delay recovery of a missed
scheduled workflow; the due-run check remains separate and unchanged.

## What Healthchecks monitors

The heartbeat answers **“Is the watchdog service executing and saving its results?”**
It does not measure whether individual collectors, downloads, GitHub workflow reads,
or recovery requests succeed. Handled external errors remain visible in the report
and the admin's independent **Tool outcomes** observation. They do not send `/fail`
or make a completed `--apply` pass exit unsuccessfully.

| Situation | Healthchecks | Report/admin finding |
| --- | --- | --- |
| Collector fails, source returns 403/410, data is stale, public metadata is unreadable | Success after a completed pass | Collector problem stays visible; normal recovery continues |
| One repository's GitHub API read or dispatch returns 403/404/5xx, times out or supplies malformed data | Success after recording the result | Target error; the next target is still checked |
| Remote requests consume the ten-minute pass budget | Success after saving explicit deferred targets | Unchecked targets keep their old check time and are prioritized next pass |
| GitHub rate-limits requests | Success after recording a safe deferral | Current error and unchecked targets stay visible; requests resume after the saved retry time |
| Workflow history exceeds the safety cap | Success after recording the result | Target needs review; no uncertain duplicate dispatch |
| Registry download fails but validated cached targets are available | Success after a completed pass | Cached registry and warning remain visible |
| Shared GitHub credential is rejected (401), credentials/configuration are missing or invalid, local state is corrupt, or state/report storage fails | Failure | Actual service setup/execution problem |
| Unexpected runtime exception or heartbeat delivery fails | Failure | Sanitized service failure; no exception bodies or credentials are logged |
| Process crashes, exceeds systemd's timeout, server stops, or timer stops | Missing heartbeat (or failure if caught) | Investigate the service/journal |

This narrows the earlier policy: handled per-target GitHub errors, rate-limit
backoff and history limits previously counted as watchdog execution errors. A
successful pass now means that these outcomes were safely handled and persisted,
not that the external services cooperated. API rate limits still pause requests;
dispatch timeouts still retain the retry cooldown so a possibly accepted dispatch
is never immediately repeated. Remote requests share a ten-minute time budget,
including retries and bounded response reads, leaving time to save results and
ping before systemd's fifteen-minute limit. Budget-deferred targets are marked
`not_checked` with reason `pass_time_budget`; their `last_checked` does not advance.
The next pass prioritizes the oldest targets. Successful timestamps are never fabricated.

| Report field | Meaning |
| --- | --- |
| `runtime_version` | Installed program identifier; this edition is `2026-12-04-service-samples` (UTC release date). |
| `completed` | Whether the main target-processing pass completed. A completed pass can still detect rejected shared credentials. |
| `watchdog_health`, `watchdog_errors` | Service health. Controls Healthchecks and the exit status in `--apply` mode. |
| `service_checks`, `service_errors` | Latest public service summary when configured. One overall error for a failed, stale, invalid or unavailable summary. |
| `collector_errors` | Error-level collector/output findings. |
| `target_errors` | Handled target API/recovery/history errors. These do not control the heartbeat. |
| `health`, `errors`, `attention` | Overall findings, retained for compatibility. **Not the heartbeat decision.** |
| `targets[].error_scope` | `watchdog`, `collector` or `target` for error-level findings; also included in the journal. |
| `heartbeat_scope` | `watchdog_execution`; use `runtime_version` to distinguish this narrower policy from the earlier edition. |

The admin's Tool outcomes report observes workflow execution, source-step results,
and published data independently, even while the service heartbeat is green. It
does not read your private VPS report or retry history. A dry run never sends the
production heartbeat and retains its nonzero exit for findings.

For the federal Lobby Trail export, Tool outcomes also compares the published source receipt with the production index and the seed manifest at the exact revision named in the deployed receipt. It checks the official archive URL, completion time, source edition, archive and seed digests, and organization and report totals. The receipt identifies whether the collector downloaded the export or imported a file. If an independent HTTPS check and a failed GitHub source step both have precise completion times, the dashboard shows their order. GitHub execution and the recorded source check keep their separate results.

The supplied report at `2026-11-26T04:04:29Z` already records
`watchdog_health: healthy`, `watchdog_errors: 0`, and `heartbeat: delivered`.
Its five attention rows are four recovery cooldowns and one accepted dispatch,
not a service failure. That latest snapshot does not identify earlier failed
pings; use journal entries from those timestamps for that diagnosis.

### Install this runtime update

Automatic target updates **do not install program changes**. From your existing
`services/refresh-watchdog` checkout on the VPS:

```bash
git pull --ff-only && sudo bash -e <<'SH'
systemctl stop coolcode-watchdog.timer
trap 'systemctl start coolcode-watchdog.timer' EXIT
while systemctl show -p ActiveState --value coolcode-watchdog.service | grep -Eq '^(activating|active|deactivating)$'; do
  sleep 5
done
bash ./install.sh
SH
sudo systemctl is-active coolcode-watchdog.timer
```

The installer preserves credentials, heartbeat URL and retry history. It restarts
the timer and starts a pass. After that pass completes, verify the installed policy:

```bash
sudo python3 -c 'import json; r=json.load(open("/var/lib/coolcode-watchdog/report.json")); print({k:r.get(k) for k in ("runtime_version","checked_at","completed","watchdog_health","watchdog_errors","collector_errors","target_errors","service_errors","service_checks","attention","heartbeat")})'
```

Expect `runtime_version: 2026-12-10-queued-runs`, a newer `checked_at` and a `service_checks` result.
Keep the existing five-minute Healthchecks period and twenty-minute grace.
No new key, port, monitor, database or Cloudflare deployment is required.
If installation fails, correct it and rerun the installer; do not leave the timer
stopped. Committing this code to GitHub does not update the VPS by itself.

## Continuing recovery attempts

A collector that exits unsuccessfully, including an HTTP 403 or timeout, does not
satisfy its due refresh. By default, after the first recovery dispatch, the watchdog waits six
hours before dispatching again, and continues at that interval until it observes a
successful scheduled/manual refresh covering the latest due occurrence. This replaces
the old three-attempt cutoff and exponential cooldown. The first overdue recovery
still happens on an eligible pass after the normal schedule grace period.

For feeds with short publication windows, a six-hour wait can outlast several
expected updates if GitHub also misses its schedules. The registry sets these
minimum intervals between unresolved recovery attempts.

| Workflow | Minimum retry interval |
| --- | --- |
| Border Pulse, Fleet Sheet (TransLink), Transit Receipt | 60 minutes |
| Grid Pulse, Nova Scotia and Newfoundland demand only (`refresh-ns.yml`) | 60 minutes |
| Data Drawer, full multi-source rebuild | 120 minutes |
| Service checks and tool outcomes | 60 minutes |

These limits apply after a failed or unconfirmed recovery request. They do
not schedule extra runs after a successful collection, even if an upstream
source is still stale. Data Drawer gets extra time for its larger rebuild.
A runtime with per-target cooldown support applies the intervals on registry
reload, relative to the last dispatch. Confirm the next eligible time in
`retry_after` on the server. GitHub schedules and publication age limits
are independent of this setting.

The retry window survives service restarts and new cron occurrences; it is not reset
just because another scheduled time passed. A successful refresh clears the retry
counter and cooldown so that a later missed refresh can be recovered promptly.
Existing GitHub schedules continue independently. Queued/running jobs, intentional
manual disables, API rate limits, and the ten-dispatch pass budget still take priority.
Successful runs with failed published checks continue to require review rather than
causing redundant dispatches. No snapshot or source timestamp is advanced by retrying.

The report includes `recovery_attempts` and `retry_after` for recovery dispatches and
cooldowns. Previously exhausted targets resume under the six-hour policy using their
saved last-dispatch time; do not delete `state.json` to upgrade.

This change is included in the [current runtime upgrade](#install-this-runtime-update).

The installer preserves your GitHub App credentials, heartbeat URL and retry history,
then re-enables the timer and starts a pass. Inspect the next report for
`heartbeat_scope: watchdog_execution` and `watchdog_health`, and recovery rows for
`dispatch_requested` or `cooldown` with their next eligible retry time. If installation
fails, correct that error and rerun it; the stopped timer must be re-enabled before
monitoring resumes.

Seven apps needed small published metadata additions: Blocked or Gone, Contract
Patterns, Langley Trades, Lobby Trail, Metro Economy, Patent Attic and RegistrarWatch.
The other additions reuse existing fields after reviewing their collectors.
Contract Patterns exposes a small status file instead of requiring a 47 MB data
download. The probe label names the checked feed: for example, Patch Signal checks
KEV retrieval, while optional EPSS enrichment is reported by the app separately.
A fresh capture timestamp does not certify every optional feed or the accuracy of
the upstream data.

Contaminated Places checks the official Federal Contaminated Sites Inventory weekly
and publishes its successful `checked_at` timestamp in `data/status.json`. Its
generated target is adopted on the next registry refresh. Query Confessional and
Backup Ledger are private installable tools, so neither receives a public refresh
target. If the watchdog App uses selected repositories, grant it access to
`contaminatedplaces`; a catalogue update cannot change App installation permissions.

Air Check Diary uses `data/check.json.checked_at`, the time its collector successfully
checked the official CRTC archive catalogue. `awaiting_publication` means the next
monthly archive is not listed yet; it does not advance the retained archive's
retrieval date. A listed archive that fails to download still fails the collector.
See the [24 November collector repairs](../../docs/collector-repairs-2026-11-24.md)
for verified recoveries and the two remaining hosted-download restrictions.

Keep the probe mapping in `data/operations/freshness.json` current when adding or
changing a workflow. The operations test requires a probe for every scheduled job
except these five documented non-data jobs. This update changes probe configuration;
the installed service loads it automatically without a runtime reinstall.

The admin's [Tool outcomes report](../../docs/site-administration.md#tool-outcomes)
uses this same registry and timestamp-checking code in a read-only hourly GitHub
job. It displays workflow execution separately from published evidence and retains
recent result/count changes on the `collector-outcomes-log` branch. It is an
independent observation, not a copy of the Linux server's private report, and does
not dispatch collectors or send another heartbeat. The admin can explicitly request
a fresh observer run with its existing GitHub session (Actions write access required).
The page labels its saved snapshot age and waits for a newly completed report.
No installed-service update is needed
to use the admin report. Keep the observer's schema tests with this service.

## 1. Prerequisites

Use a Linux server with Python 3.10+, systemd 247+ and outbound HTTPS. Ubuntu 22.04+ and AlmaLinux 10 meet those version requirements with Python installed.

Ubuntu:

```bash
sudo apt install python3 python3-venv
```

AlmaLinux:

```bash
sudo dnf install python3 python3-pip
```

The installer creates an isolated Python environment with pinned direct dependencies. The service runs as an unprivileged temporary system user; credentials remain root-readable files and are handed to the service through systemd's credential mechanism.

## 2. Create GitHub authentication

**Recommended: a private GitHub App**, so the server can mint short-lived access tokens automatically without a periodically expiring personal token.

1. Open [GitHub App settings](https://github.com/settings/apps/new).
2. Give the app a unique name, such as `CoolCode refresh watchdog jsdyer`, and use `https://coolcode.ca/` as its homepage. Disable the webhook; no callback or public server endpoint is needed.
3. Under repository permissions, grant **Actions: Read and write**. Metadata read access is automatic. No code-write or account permissions are needed.
4. Make the app available only on your account. Create it, note its **App ID**, and generate/download a private key.
5. Install it on `jsdyer`, selecting the repositories in `repositories.txt`. Note the installation ID from the installation settings URL (`.../settings/installations/NUMBER`).
6. Copy the downloaded `.pem` file to the server through your normal secure file-transfer method. During installation, enter the two IDs and the local key filename. Do not paste the key into chat.

The installer copies that key to `/etc/coolcode-watchdog/credential` with mode 0600. Keep your original key in your normal secure backup; remove an unnecessary temporary transfer copy yourself after installation.

**Quick alternative:** create a [fine-grained personal access token](https://github.com/settings/personal-access-tokens/new) owned by `jsdyer`, with access to the managed repositories and **Actions: Read and write**. Enter `token` at the installer prompt. If GitHub's repository-selection limits prevent covering the full list, use the GitHub App. A personal token's expiry or revocation will stop recovery; the report records authentication failure. The App option avoids routine personal-token renewal.

## 3. Install and start

From this service directory in a current Git checkout, run:

```bash
sudo bash ./install.sh
```

The installer starts a first pass immediately and enables the five-minute timer. The first pass can take several minutes. A backlog is processed gradually rather than launching every collector at once.

To install without starting, use `sudo bash ./install.sh --no-start`, then start when ready:

```bash
sudo systemctl enable --now coolcode-watchdog.timer
sudo systemctl start --no-block coolcode-watchdog.service
```

For the optional heartbeat, create a check with a five-minute expected period and at least twenty minutes' grace, then enter its private ping URL at the installer prompt. Configure its notification destination in that monitoring service. A blank answer leaves external notifications disabled. No external monitor is created by this package.

## 4. Verify the installation

```bash
systemctl list-timers coolcode-watchdog.timer
sudo journalctl -u coolcode-watchdog.service -n 60 --no-pager
sudo python3 -m json.tool /var/lib/coolcode-watchdog/report.json
```

The report distinguishes `current`, `pending`, `dispatch_requested`, `cooldown`, `disabled_manually`, `published_stale` and authentication errors. Read `watchdog_health` for execution health and each target's status, severity and `error_scope` for findings; the overall `health` is not the Healthchecks result. Recovery no longer stops with `retry_exhausted`; retries continue at the configured interval. `verified_refresh: false` with `assurance: workflow_only` means the workflow succeeded but that target has no independent published-timestamp check. An accepted dispatch remains pending verification.

The journal immediately shows registry refresh, authentication, each target's
start and result, elapsed seconds, and final heartbeat/report stages. Watch with
`sudo journalctl -u coolcode-watchdog.service -f`. Progress lines are flushed
immediately and contain no credentials, request URLs or workflow inputs. During
a oneshot pass systemd displays `activating (start)`; use these progress lines to
see what it is doing. Completed targets are checkpointed so an interrupted pass
does not forget which repositories it already checked.

If an older installation reports `credential_file_must_be_private_0600_or_0400`
under systemd, update this checkout and rerun `sudo bash ./install.sh`. Newer
systemd releases can expose `LoadCredential` files as root-owned `0440` with an
ACL granting read access only to the service user. The watchdog now validates
that exact ACL and the read-only credential location. Ordinary credential files
still require owner-only permissions. Keep the original `/etc/coolcode-watchdog/`
files at `0600`; do not try to chmod systemd's temporary credential mounts.
The installer preserves the existing App configuration, private key and ping URL.

An overdue source after a successful run is reported for investigation, rather than repeatedly redispatching the same apparently successful workflow. A source outage, changed data format or publication failure may still need an actual collector fix.

## Configuration and maintenance

| Path | Purpose |
| --- | --- |
| `/etc/coolcode-watchdog/targets.json` | Installed fallback registry for first startup |
| `/var/lib/coolcode-watchdog/targets.json` | Automatically refreshed, validated GitHub registry; do not hand-edit |
| `/etc/coolcode-watchdog/auth.json` | Authentication method and nonsecret App IDs |
| `/etc/coolcode-watchdog/credential` | Private key or token; root-only |
| `/etc/coolcode-watchdog/heartbeat-url` | Optional private monitor URL; blank disables it |
| `/var/lib/coolcode-watchdog/state.json` | Retry history, state cache and rate-limit backoff |
| `/var/lib/coolcode-watchdog/report.json` | Latest results; not served publicly |
| `/opt/coolcode-watchdog/` | Runtime and Python environment |

Published metadata reads are cached for up to half the schedule interval, capped at six hours. A new successful run, changed schedule occurrence or changed probe forces a fresh read; timestamp age is recalculated every pass. GitHub run checks still occur every five minutes.

The GitHub `targets.json` is generated from the catalogue and `data/operations/repositories.json`. Follow [the lifecycle checklist](../../docs/tool-lifecycle.md): refresh the workflow inventory, update reviewed freshness fields, generate files and commit them. The server adopts the committed targets automatically. New workflows also belong in their repository schedule guard, and new repositories may need App installation access.

`grace_minutes`, `cooldown_minutes` and `max_run_minutes` can be set globally or per target. The default stalled-run threshold is 180 minutes; pending runs with already stale published data report an error immediately. The default schedule grace is half the schedule interval, capped at two hours. The default recovery cooldown is a fixed 360 minutes (six hours), independent of the schedule interval and number of attempts. A configured `cooldown_minutes` overrides that interval. `freshness[].max_age_seconds` can override the published-age threshold. The default threshold is twice the workflow interval, with an extra day for explicitly date-only timestamps. Upstream publication cadence may justify a different limit.

After changing configuration in GitHub, inspect the next server pass. To validate the installed cache manually:

```bash
sudo /opt/coolcode-watchdog/venv/bin/python /opt/coolcode-watchdog/watchdog.py \
  --config /var/lib/coolcode-watchdog/targets.json --check-config
sudo systemctl start --no-block coolcode-watchdog.service
```

For runtime upgrades, pull the reviewed GitHub changes and rerun `sudo bash ./install.sh` from this directory. The installer preserves authentication and the fallback configuration. The live target cache updates independently from GitHub on the next pass. There is no unattended code update mechanism.

To pause recovery:

```bash
sudo systemctl disable --now coolcode-watchdog.timer
sudo systemctl stop coolcode-watchdog.service
```

For read-only diagnostics, run `watchdog.py` without `--apply`, using its documented `--token-file` or App credential arguments and separate state/report paths. Dry runs may save read caches and reports but do not enable or dispatch workflows.

## Validation and limits

The service includes fake-API and registry-update tests for due schedules, permissions, manual disables, retries, rate limits, credentials and published freshness. Run `python -m unittest discover -p 'test_*.py' -v` in this directory after installing its requirements. The full generated configuration is validated offline.

GitHub CI tests this service and its generated configuration. Deployment to your Linux server is a separate step; committing the service does **not** install it on your server. Its first authenticated server pass is the end-to-end deployment check. Keep your normal server monitoring and backups: neither a stopped server nor an unavailable GitHub Actions service can be repaired by a process that is not running.

Sources: [GitHub scheduled workflow policy](https://docs.github.com/en/actions/reference/workflows-and-actions/events-that-trigger-workflows#schedule), [workflow enable/dispatch API](https://docs.github.com/en/rest/actions/workflows), [GitHub App installation authentication](https://docs.github.com/en/apps/creating-github-apps/authenticating-with-a-github-app/authenticating-as-a-github-app-installation), [systemd credentials](https://systemd.io/CREDENTIALS/).

## November 29 provincial directories

SchoolCompass, CareHomeAtlas and TradeLicence add daily `pages.yml` collectors at 10:11, 10:21 and 10:31 UTC. Each imports and validates official directories before building, retains its last successful publication on failure, and exposes `data/status.json` with `checked_at`. Their separate schedule guards cover the collector and themselves. The generated registry adds these targets without changing the watchdog runtime. After publishing this registry, confirm the next private server report includes all three repositories and can read or dispatch their workflows. Existing all-repositories App access is expected to cover them; a local registry test does not verify the server's credentials.

### Provincial records batch — November 29, 2026

DIN Compare adds a Tuesday 10:29 UTC `refresh.yml` collector for BC formulary data and Health Canada DIN identities. Its freshness probe reads `bc_checked_at`. Ontario is a retained, explicitly dated capture: automated source retrieval encountered a CAPTCHA and is paused. A successful BC check must never advance the Ontario capture date or claim its listings were rechecked.

Wait Atlas adds a monthly source check on day 5 at 11:17 UTC. Its `checked_at` timestamp measures retrieval of the BC and NS sources, not the age of the reporting periods. Water Notice checks daily at 13:43 UTC and records a successful `checked_at` separately from its retained capture dates and upstream advisory editions. Both collectors and DIN Compare have separate inactivity guards with explicit workflow allowlists.

Inspection Trail's existing daily collector now checks Toronto DineSafe as well as its NS starter reports; both published timestamps are monitored. Well Layers' existing monthly collector now checks its Ontario sample, with a separate Ontario timestamp probe alongside the combined capture metadata. Collection step names are recorded for all five tools so the outcome observer can distinguish source collection from an ordinary deployment.

Rental Desk and Rebate Routes are manually reviewed reference catalogues and have explicit empty schedules. Their review dates may only advance after reading the actual official rules or program terms; an HTTP success is not a substantive review. No server runtime update or new data-provider secret is required for this batch. The server downloads the new validated targets on its next pass. Public Actions and published timestamps were verified; the private VPS report remains necessary to establish that server's actual dispatch access.


### Municipal, names and science collections

Bike Counts checks municipal bicycle counts weekly. Canopy Census, Name Waves, Street Namesakes, Burst Board and Respiratory Seasons check their named source collections monthly. Their workflow steps and public check timestamps are registered in `targets.json`. For Bike Counts, the city series and source-check dates distinguish Vancouver’s historical workbooks from the continuing Halifax and Montréal series. Crater Shelf uses the fixed September 2019 scientific compilation.

Quake Echo, Coal Below and Fossil Neighbours also expose small status files for their regional data. The watchdog checks these alongside the tools’ original data probes. An unchanged source edition can still have a newer successful retrieval date.

### Corporate Ghosts regional coverage

The daily federal snapshot and each regional source can succeed independently. Tool outcomes reads the small public `data/regional.json` report and names any Alberta, Québec or FINTRAC extract carried over from the previous edition. A later successful regional check clears that warning. The catalogue records each check date and count. FINTRAC counts jurisdiction listings, so one business can appear in several places. These reporting checks do not trigger extra builds.

### Wait Atlas regional coverage

The overall monthly check can finish while Québec still uses its earlier release. Tool outcomes checks the individual retention flags against the published list, names the affected source and shows its last successful check. A mismatch is reported as unverified.

### Municipal Ballot

The monthly `jsdyer/municipalballot` check runs on the eighth at 11:37 UTC.
The probe reads `checked_at` from `/municipalballot/data/status.json`. A
successful check can leave the national election coverage year unchanged.
The selected municipal supplements have their own publication dates.

The existing timer picks up the registry change. If the watchdog GitHub App
uses selected repositories, include `jsdyer/municipalballot`. After the next
pass check its entry and any access error in the private report.

```sh
sudo python3 -m json.tool /var/lib/coolcode-watchdog/report.json | grep -C 12 municipalballot
```

### December scheduled source checks for published tools

| Tool | UTC schedule | What the check records |
| --- | --- | --- |
| Plant Atlas | Day 6 at 08:17 | The check date for GeoNames, VASCAN and the NRCan sample points. The VASCAN edition has its own date. |
| Winter Road Calendar | Day 7 at 09:29 | Checks the link to the current GNWT Infrastructure historical PDF. The Bureau of Statistics workbook retains its own edition and is imported after review. |
| Sightlines | Day 7 at 12:23 | The retrieval date of the validated municipal map bundle. |
| Lock Profile | Day 9 at 13:19 | The retrieval date of Parks Canada's validated Trent–Severn Waterway chart. |
| Herring Shore | Day 9 of March, June, September and December at 12:29 | The retrieval date of the validated DFO spawn index. The source edition and last herring season have separate fields. |
| Trawl Deck | Day 10 of January, April, July and October at 15:23 | The check time of the validated DFO tow archive, with separate dates for retrieval and the last observation. |
| AbusePulse | Day 11 at 10:29 | Discovery of the newest published CRTC report. The chart’s figures are reviewed and transcribed manually. |
| Same Flight | Day 12 at 11:43 | The time the quarterly CTA export was checked. The saved export has a separate retrieval date. |
| Public Art Atlas | Day 16 at 10:19 | The time all ten municipal catalogues and Vancouver’s artist register were checked. |
| Prairie Grain | Day 18 at 09:23 | The time the Grain Commission publication and annual deliveries CSV passed validation. The annual edition has its own label. |
| Rail Crossings | Day 20 at 09:39 | The time Transport Canada's inventory was checked. The inventory edition remains visible separately. |
| Violation Sheet | Wednesday at 15:17 | The time the collection checked the eight Statistics Canada tables for a new edition or published correction. |

These registry changes use the installed service's existing download and probe support. If the GitHub App uses selected repositories, give it access to the projects in the table. Confirm the next VPS report lists these workflows without an access error. The catalogue audit checks [the recorded project datasets outside scheduled monitoring](../../data/operations/unscheduled-sources.json) for additions or obsolete entries.

The Winter Road Calendar's Bureau of Statistics catalogue and source workbook returned HTTP 503 during this review. The independent, reachable Infrastructure reference includes the 2025–26 season. The calendar's workbook edition still ends in 2024–25.

AbusePulse's initial GitHub Actions source check and retry received HTTP 403 from the CRTC. An independent retrieval succeeded and confirmed the report through March 31, 2026. The watchdog can report the hosted failures while the site keeps the verified link and existing figures.

Prairie Grain's hosted runs timed out on both the Canada.ca publication index and the Canadian Grain Commission's alternate index. Independent checks matched both official publications to the saved 2024–25 CSV. The live tool retains that edition and its verified check date until another check succeeds.


### What an update actually saved

The admin report checks the M-Lab query and record jobs separately. A preview or an already sampled day can skip recording. In that case the report looks back for a successful record job and checks its schedule and public timestamp. A missed sample or failed run remains visible. This changes reporting only and makes no BigQuery requests.

Document Trail keeps blocked retries visible under limited verification, with the last successful reading for each affected document. Failed checks still require attention.

Highway Frame reports any camera areas carried forward, with the last check for each. A single out-of-order camera on a freshly verified operator list is a separate condition shown in the tool.

### Repeated checks on the same day

The GitHub observer shows the next configured UTC schedule as of the report.
GitHub can start later. A push that skips collection leaves the earlier evidence visible.

Ballot History, Burst Board, Consultation Watch, Research Grants, Grid Pulse monthly generation, Library
Workbench provincial statistics, Occurrence Atlas pipeline incidents, Pollutant Ledger, SARA Atlas and Terminal Pulse keep their first check time when a second
collection on the same UTC day yields identical records. For these files,
the observer requires successful collection, save and workflow results and
compares the freshly read live status JSON with the corresponding file on main.
It displays the original time. A mismatch, unavailable comparison or earlier
UTC date leaves verification limited. Stale data and failed runs still need
attention. This check compares status documents and does not re-download the
entire dataset. It runs only in the GitHub observer. No VPS install is needed.

### GitHub observation limits

Each hourly pass reads current workflow state and run history. For an unchanged
completed latest attempt it can reuse the reviewed step results from the last
report. A new attempt, changed step names or a manual fresh pass reads the jobs
again. If GitHub limits the shared API client, the observation job stops before
publication. The last saved report keeps its original time. The job log gives
the retry time and the next scheduled run checks again. A limit from an
individual public data source remains local to that source.

Water Notice checks the provincial collection run, the last successful Nova Scotia
retrieval and the complete Québec regional refresh separately. A provincial outage
can leave older records on display while other lists advance. Check the individual
dates and source warnings when investigating a stale result.

### Toronto pet names

Pet Name Waves checks the current Toronto CSV monthly on the sixth at 12:37 UTC.
The watchdog reads the new target automatically. Its public check timestamp is
[status.json](https://coolcode.ca/petnamewaves/data/status.json). The next private
server report should include `jsdyer/petnamewaves`. If the watchdog GitHub App is
limited to selected repositories, grant it access to that repository with the
existing Actions read/write permission. No runtime upgrade is needed for this addition.

```sh
sudo python3 -m json.tool /var/lib/coolcode-watchdog/report.json | grep -C 12 petnamewaves
```

OBSI Ledger uses reviewed report tables and case links. Retro Computer Store
uses reviewed historical configurations. Yesterday’s Groceries uses fixed
historical price editions. Their repositories have no scheduled collectors.

### Poetry and US vehicle ratings

Book Graveyard refreshes its Project Gutenberg poetry catalogue at 10:23 UTC on
the third of each month. The probe checks the last successful retrieval in
`/bookgraveyard/sources/poetry-status.json`. PoetryDB searches run on demand.
Car Bench checks US ratings in the existing monthly job and reports their
last successful retrieval separately in `/carbench/us/status.json`. Check
the source edition before interpreting either date as a new release.

The timer downloads these targets automatically. For a selected-repositories
installation, include `jsdyer/bookgraveyard` alongside `jsdyer/carbench`.
Check the private report after its next pass.

```sh
sudo python3 -m json.tool /var/lib/coolcode-watchdog/report.json | grep -C 12 -E 'bookgraveyard|carbench'
```

### Nobel records and three browser tools

Prize Paths checks the Nobel Prize API each Tuesday at 09:23 UTC. The probe
reads `checked_at` from [/prizepaths/data/status.json](https://coolcode.ca/prizepaths/data/status.json).
It records when the source was successfully checked. The first and last years
describe the awards. The timer picks up the target automatically. If the
GitHub App uses selected repositories, include `jsdyer/prizepaths` and check
the next report.

```sh
sudo python3 -m json.tool /var/lib/coolcode-watchdog/report.json | grep -C 12 prizepaths
```

Opening Diary reads public game archives on request and can read a local PGN.
Chord Steps uses a reviewed set of guitar shapes. Pinball Years uses selected
collection records or a local CSV. These three tools have no scheduled jobs.

### Strike Watch Canada

The Pages workflow checks selected sources at minute 17 of each hour UTC.
The probe reads `checkedAt` from [the status file](https://coolcode.ca/strikewatch/data/status.json).
This records an automated check. A service summary can have an earlier review
date, and a failed source can still need attention. Check the individual source
results before assuming a labour notice has changed.

The timer downloads this target automatically. If the GitHub App uses selected
repositories, add `jsdyer/strikewatch` to that installation. Verify access and
the collection result in the next private report.

```sh
sudo python3 -m json.tool /var/lib/coolcode-watchdog/report.json | grep -C 12 strikewatch
```

### Chart Watch

The Pages workflow checks the Canadian Wikipedia and global ListenBrainz
archives at 21:35 UTC on Tuesday, Thursday and Saturday. The watchdog reads
`checked_at` from [Chart Watch status](https://coolcode.ca/chartwatch/data/status.json)
and allows four days between successful checks. The newest completed weeks
appear separately as `latest` and `artist_latest`. The Apple, TMDB and Open
Library charts load on request and have no scheduled snapshots.

The existing timer downloads the target automatically. To verify access and
the first collection, look for `jsdyer/chartwatch` in the next report.

```sh
sudo python3 -m json.tool /var/lib/coolcode-watchdog/report.json | grep -C 12 chartwatch
```

### Aid Atlas and Project Impact

Aid Atlas checks six Global Affairs Canada files on Wednesdays at 05:17 UTC.
The [aid manifest](https://coolcode.ca/aidatlas/data/manifest.json) records
the last successful check separately from the source edition. Project Impact
checks the three Canadian assessment layers and public comment notices daily
at 10:39 UTC. Its [index](https://coolcode.ca/projectimpact/data/index.json)
records the inventory's latest update separately from the time of collection.

Both targets dispatch `pages.yml` with `refresh_data=true`. The freshness
limits for `checked_at` are eight days and 36 hours, respectively. A failed
collection leaves the verified edition available. Parking Ledger, Disaster
Diary, Food Lab Ledger and Public Service Pulse cover fixed editions that
require review before replacement. Admin checks all six published datasets.

The existing service picks up both targets automatically. If the watchdog
App uses selected repositories, add `jsdyer/aidatlas` and `jsdyer/projectimpact`
under [installed GitHub Apps](https://github.com/settings/installations).
Check the next private report for both targets and any access errors.

```sh
sudo python3 -m json.tool /var/lib/coolcode-watchdog/report.json | grep -E -C 12 'jsdyer/(aidatlas|projectimpact)'
```

## School directory checks

The status report identifies the original capture and attempted check separately for each retained directory. Alberta can retain its workbook after HTTP 503. NLSchools can retain the English-language directory after a timeout. A successful publication still flags each affected source under Tool updates. The oldest retrieval date continues to govern freshness. A change of source, missing records or an unrecognised failure requires review. After an update, check `/schoolcompass/data/status.json` and the next service monitor result. Both notices clear when those directories are successfully checked again.

### Reusing browser task results

GitHub Actions runs the visitor checks at both phone and desktop widths. An unrelated push to the monitoring workflow can reuse an unchanged set of checks. The report retains its real check time and a fingerprint of the browser tests, runner, dependencies and effective tool routes. A missing or changed fingerprint requires a new run. Successful results last at most 24 hours and incomplete or failed results at most four hours. A manual fresh run still bypasses reuse. The VPS dispatch uses the normal schedule. No VPS component runs these browser tasks or needs an upgrade for this change.

Run `python3 -m unittest discover -s tests -p test_visitor_checks.py` at the site root. Verify `visitor_checks.checked_at` and `visitor_checks.suite_version` in the collector report before interpreting a reused result.

### Paused gambling registers

The weekly job still runs for active registers. Since 29 December 2026 the
tool excludes Tobique from the licence and warning checks. Its status file
keeps the last dates under `paused_sources`. The outcome report and Admin
show these dates separately from retained or failed checks. A pause that
overlaps an active check or failure is a reporting error. Only active
sources contribute to the all-success date. Leave historical data in place.
To resume, review permission first, then follow the tool's restoration steps
and update the freshness label in the hub before rebuilding the registry.
