# Complete a CoolCode change

Apply the [public page search convention](shared-layout.md#search-on-public-pages) to generated subpages as well as the tool homepage.

A repository is only one part of a tool release. **Do not call an addition, rename,
removal or update complete until its affected registrations, documentation,
generated files and deployed services agree.** Record any actual blocker precisely.
This applies to installable tools as well as browser tools.

Check the [first screen on tools and records](shared-layout.md#first-screen-on-tools-and-records) before publishing.

## Sources of truth

| Concern | Maintained source | Derived output or verification |
| --- | --- | --- |
| Discovery, IDs, destinations, categories, access and data meanings | `data/tools.json`; opted-in project `tool.json` | Homepage, search, dataset directory, README tables, report-form choices |
| Explanations, configuration, versions and limitations | Project README, marked guide excerpt and relevant hub notes | `scripts/sync_guides.py`, then `scripts/sync_readme.py` |
| Complete repository accounting | Full public GitHub inventory plus `data/repository-audit-exclusions.json` | `data/repository-audit.json`; no unreviewed repos |
| Actual schedules and dispatch inputs, including explicit absence of schedules | Each source repo's `.github/workflows/`, scanned into `data/operations/repositories.json` | Generated watchdog targets; guard coverage checks |
| Published freshness fields and tolerances | Reviewed `data/operations/freshness.json` | Generated watchdog probes; never infer check dates from source editions |
| Project datasets without scheduled freshness probes | Reviewed `data/operations/unscheduled-sources.json` | `scripts/check_refresh_coverage.py` reports unresolved gaps and catches missing or obsolete reviews in the catalogue audit |
| Visitor counts, issue acceptance and public tool APIs | `services/cloudflare-visitor/worker.template.js`, inlined API modules and public/unlisted measurement IDs | Generated `worker.js`, deployed Worker and verified deployment receipt |
| Architecture, hostnames and delivery paths | [Service map](architecture.md), its Mermaid diagrams and the affected service guides | Update the [current diagram](coolcode-architecture-current.svg) in the same release. Verify each dependency, fallback and recovery step. Keep dated snapshots intact. |
| Independent scheduling | `services/refresh-watchdog/` in this repository | Server timer downloads validated `targets.json` from GitHub every pass |
| Admin outcome reporting | The same generated watchdog registry and reviewed catalogue count definitions | Hourly or explicitly requested service observer saves workflow/output results on `collector-outcomes-log`; reviewed collection step names and cache allowances live in the same freshness registry |
| Search indexing | Catalogue routes and `scripts/build.py` | Generated `dist/sitemap.xml` and `robots.txt`; do not hand-edit them |
| GitHub inactivity protection | Each scheduled repo's separate schedule guard | Explicit allowlist includes all scheduled workflows and itself |

The watchdog is operational infrastructure for the catalogue. It lives beside the
other services here, not as a separately maintained ZIP or a public tool card.
Application source imports still belong in the individual tool repositories.

Use the [visitor task checklist](audits/visitor-paths-2026-12-17.md) to connect source checks to a real question, a comparable service, an expected result and the public handoff. Recheck the published result at phone and desktop widths after a change.

For new or changed collectors, follow [Checking downloads and historical comparisons](data-integrity.md). Verify how records survive parsing, grouping and comparisons, and test incomplete and reordered downloads.

## Independent experiences

When a change adds a game, planner, interactive story or other activity that someone could share on its own, review it for [Explore CoolCode](explore.md) as part of the release. Use the existing public destination and preserve its measurement owner. Check that a first-time visitor can see what to try, get a result and follow the next link on a phone. Promote the activity through the shared experience catalogue, a related topic and two onward links. Keep ordinary filters and individual record examples in the existing tool search.

## Required procedure

1. **Review the change.** Read the project's instructions and this document. Decide
   whether identity, URL, data fields, refresh cadence, dependencies, API key names,
   install commands or visible behaviour changed. Update the project's README,
   `tool.json`, tests and applicable notes accordingly. Remove obsolete instructions.
2. **Verify the actual tool.** Run its required tests and build; exercise the main
   user task on the published page or documented installation path. Check real source
   dates and data, not merely HTTP 200. Never list a starter, fixture or unfinished
   repository as a finished tool.
   Match a visualization to the scope of its data. Use a working comparison on
   the landing page when it represents the tool. Put a single-station, single-
   regulator or other focused study beside the relevant selection and give it a
   direct link. A homepage feature can showcase that study with its place and
   time span visible. Test the chart and its route from the tool on phone and
   desktop, including search, source dates and links to the original records.
   For a numeric visualization, link the selected marks or figures to the same
   rows in the CoolCode tool and to the publisher's original table, file or
   register. Identify the edition, keys, units and relevant time or geography.
   Show how to reproduce derived figures, including the denominator or baseline.
   If a publisher offers one file for many records, name the sheet and fields or
   the row identifiers needed to find the observation. Update the evidence with
   the controls and include a worked example in the first render. For archival
   images, credit the creator or collection and link the exact scan or plate.
   Apply this also to the answer reveal in a data-based game. Distinguish its
   scoring and simulated choices from observations in the source.
3. **Register or reconcile.** Add/update the hub catalogue, guide excerpt, probes,
   dataset metadata, category and browser/install classification. Remove a prior
   exclusion when a starter becomes a tool. Review the full repository inventory;
   document non-tool sites, forks, starters or retired projects with a reason/date.
   Private identities stay out of the public report. Do not silently ignore an unknown repo.
   Use the [editorial coverage check](editorial-coverage.md) to find releases missing a
   preview or worked topic example. Choose placements by hand.
4. **Reconcile scheduling.** Retain `workflow_dispatch`; provide reviewed defaults
   for required inputs. Some refresh switches default false and must be sent true.
   Update the separate guard on schedule additions, removals or workflow renames.
   Refresh the operations inventory and review the diff. Static/install-only repos
   remain explicitly recorded with no schedules. Freshness probes need small public
   check metadata; observation dates and retained captures may not mean a new check.
   For project tools with snapshot, mixed or reference data and no scheduled freshness
   probe, record the reason in `unscheduled-sources.json`. Use `live` for on-demand
   lookups with local processing or saved examples, `edition` for intentionally fixed
   historical releases, `curated` for selections that require editorial judgment and
   `unscheduled` for changing published data that still needs a reliable check.
   Remove the review when registering a scheduled freshness probe.
5. **Generate dependent outputs.** Synchronize guides/manifests and README, regenerate
   operations files and audit, then build the site. Review all diffs together.
   Check the new project in [The Feed](site-feed.md). Keep the direct tool useful
   on its own. For a discovery worth sharing, publish a worked question, chart or
   visual with the original record, date, limits and credit in its usual collection.
   The Feed picks it up there. Data Drawer keeps its own chart scroll.
   For search changes, follow `docs/search-discovery.md`: descriptive titles, truthful
   build-time structured data, crawlable guide links, feed and sitemap consistency.
6. **Deploy affected services.** Deploy a changed visitor Worker preserving its existing
   bindings and data; verify `/registry` and record the downloaded-code hash. Grant
   the watchdog's existing GitHub App access to a newly added repo if its installation
   uses selected repositories. A committed target does not grant that permission.
7. **Publish and verify.** Commit the related source and metadata. Verify required CI,
   Pages deployment, the live tool, homepage/search, sitemap, Worker registration and
   watchdog registry. On an installed server, confirm the next report sees the new
   target and its permissions. A successful code push is not necessarily a data refresh.

Typical hub commands, after changing the catalogue:

```sh
python3 scripts/sync_guides.py --with-manifests --tool TOOL_ID
python3 scripts/sync_readme.py
python3 scripts/audit_repositories.py
python3 -m pip install -r scripts/requirements-maintenance.txt
python3 scripts/sync_operations.py --refresh
# If worker.js changed: deploy it and verify the receipt before publishing the hub.
python3 services/cloudflare-visitor/deploy.py
python3 scripts/check_live_registry.py
python3 scripts/check_integration.py --deployment
python3 -m unittest discover -s tests -v
node --test tests/*.test.mjs
python3 scripts/build.py
python3 scripts/check_integration.py --built
```

The catalogue build and its integration checks are offline. The separate network
audit discovers new public repositories, changed schedules/inputs, missing guards
and live Worker drift, including a missing or mismatched deployment receipt. It reports source/network failures without replacing good
data or blocking an otherwise valid offline homepage build. `--refresh --check`
reads current workflow sources but does not write. `--refresh` writes only after
the complete source scan and validation succeed.

The refresh reads paginated public repository metadata and one workflow directory
per external repository. It downloads public YAML without credentials and verifies
each Git blob ID against that directory. A missing or stale raw copy falls back to
the exact API blob. Transient requests get at most two retries, with waits capped
at 60 seconds. If GitHub asks for longer, rerun the failed coverage job after the
reported cooldown or quota reset. The log omits credentials and response bodies.

For an existing app-only change, steps with no impact can be recorded as unchanged;
they must still be considered. Ordinary code changes do not require a Worker redeploy
when the accepted IDs and Worker source are identical. Local semantic/behaviour checks
remain necessary where descriptions or data meanings could have become inaccurate.

## Renames, removals and failures

A rename affects source links, canonical/public URLs, routes, manifest identity,
metrics IDs, storage namespaces, guards, watchdog entries and potentially redirects.
Preserve historical data and deliberately decide what happens to the old route.
For retirement, remove the listing and relevant schedules/guard entries, remove stale
freshness overrides, document the repository's reviewed status, and regenerate the
Worker, watchdog, README and sitemap. Do not delete archives as a registration step.

If a provider is down, keep the last successful publication and its real date. Record
the failure separately from integration status. Never update a timestamp, suppress a
failed check or call an uninstalled service active just to make the checklist green.

Current machine-readable accounting is in [repository-audit.json](../data/repository-audit.json).
The previous standalone watchdog ZIP is superseded by the [GitHub-managed service](../services/refresh-watchdog/README.md).

## Unlisted tools with statistics

An unlisted prototype may use the shared aggregate counter when requested by the owner. Register its ID/title/source in `data/unlisted-tools.json`, instrument its page, regenerate the Worker and verify the admin measurement metadata. Keep the prototype in the repository audit exclusions with an accurate reason. Do not add it to `data/tools.json`, homepage/search/sitemap, featured choices or scheduled watchdog targets merely to collect visit statistics.

## Reader commitments and commit identity

- Keep existing free, public tasks usable without a CoolCode account. Do not add advertisements, paid rankings, signup interruptions or third-party advertising trackers.
- Put the short commitments line near the task heading. Only make claims about local processing or official sources when they match that tool. Before a visitor submits a live lookup, identify its destination and the information sent. Exclude entered data from analytics and leave optional third-party diagnostics off by default.
- For published figures, check the source, date, coverage, units and link. For a formula, show which inputs and assumptions produced the result. Keep basic directions and source links readable without JavaScript. Check the first visit on a phone and keep new requests and page weight proportionate to the task.
- For public-sector or community outreach, describe the actual benefit in plain words. For a local calculator: “Free to use, no account or ads. Your figures stay in this tab.” For a directory: “Free to search, with links to the original records.”
- Before publishing commits by jsdyer, inspect both raw identity fields with `git log --format='%h %ae %ce' origin/main..HEAD`. Use `911357+jsdyer@users.noreply.github.com` for each. Push the verified native Git objects. An API that chooses its own commit email cannot inherit the workstation's Git configuration.

## Moving a tool into a host project

Keep the original repository and its history available. Keep a single public
host card with a use case at `/<host>/<original>/`. Preserve the full suffix
under that prefix, including data files, examples, links into records, and
local browser storage keys. Keep previous change evidence in
`data/merged-tool-changes.json`. Register the original ID with its
`parent` in `data/unlisted-tools.json`. The detail API, share links,
update anchors, Admin, and counters use this mapping. The original and nested
paths share one measurement ID. A host visit keeps the host's own ID.

Publish the nested pages first. Verify the data and any replacement schedules,
move freshness and dispatch checks, then deploy the catalogue and edge labels.
Use the zone's CoolCode tool mergers redirect rules to prepend the host path
without changing the query or supplying a new fragment. Check bookmarks,
deep links and JSON in production before disabling a superseded collector and
its guard. Keep historical data in the private Data Drawer calendar and match
the nested path before the host prefix in Search Console reporting.
