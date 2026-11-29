# Care Compass: PEI and Saskatchewan — November 29, 2026

User request: add the remaining two provinces. This follows the
[territorial expansion](geographic-coverage-territories-2026-11-29.md).

## Data and user-facing coverage

- Saskatchewan: 408 centre listings, derived from 1,414 finder entries. The adapter
  excludes 933 home/group-home entries and 72 unclassified entries, and consolidates
  one reviewed same-name/address duplicate with both published phone numbers.
  It verifies source totals, markup and non-commercial reuse terms on daily checks.
- PEI: 114 centre profiles from a browser review of all 13 public registry pages
  (130 entries, with 16 family-home entries excluded). Its review completed
  November 29 at 12:36:19 UTC. This is an index of elementary public business facts,
  without provider narratives, photos, staff contacts, private records or an
  asserted open-data licence. Three malformed phones are omitted from call links.
- Searchable coverage now reaches all ten provinces and three territories, with
  22,968 listings in the reviewed capture. Provider categories vary by jurisdiction.
  Family-home searches in PEI and Saskatchewan remain linked to official finders.
- Fifty new static community guides (20 PEI, 30 Saskatchewan) bring the directory
  to 263 guides / 264 child-sitemap URLs. These are generated from the search data.
- The new field note uses actual Charlottetown, Summerside, Saskatoon and Regina
  counts, explains age/date meanings and links the guides, Move Bench, the moving
  topic and earlier child-care field notes. Homepage, RSS and field-note index
  link it. The root sitemap continues to reference the Care Compass child sitemap.

The exact source review and refresh procedure live in
[the application repository](https://github.com/jsdyer/carecompass/blob/main/docs/pei-saskatchewan-source-notes.md).
The tool README guide and manifest are imported into the hub; names and route stay
`carecompass` / `https://coolcode.ca/carecompass/`.

## Refresh operations

PEI's public search opens normally in the browser, but automated HTTP downloads
returned 403. PEI is explicitly a **manual browser-reviewed capture**, not a daily
feed. `data/pei-reviewed.json` retains its actual review time across every build.
The collector cannot refresh it by simply re-reading the checked-in file.

The small operational status file adds `automated_checked_at` (oldest successful
check among automated sources) and `reviewed_sources.pe` (actual browser review).
The existing overall `checked_at` stays the oldest of all source checks.
The watchdog target now has two explicit checks: 36 hours for automated sources,
14 days for the PEI review. A stale PEI review is an actionable alert; the watchdog
does not conduct a browser review. Retained Yukon/Nunavut dates still participate
in the automated-source probe and are not hidden by this change.

The source schedule remains daily at 09:17 UTC, with manual dispatch and the same
collection step. `pages.yml` and `schedule-guard.yml` remain allowlisted. The source
operations inventory was inspected; no schedule, input, repo or App permission
changed. `sync_operations.py` regenerated the existing watchdog target. Its server
already downloads the maintained target file on each pass; no server installation
or new target is claimed here.

## Lifecycle checks

- Complete public repository audit: 315 public repos, 309 catalogue tools,
  15 documented exclusions and no unreviewed repos. No new repo was created.
- The live Worker accepts all 310 measured IDs. Worker source, bindings, IDs and
  deployment are unchanged. The pre-existing deployment-receipt drift documented
  in the territorial audit remains separate from this app/catalogue change.
- App checks: 94 Python tests, 14 Node tests and offline build passed locally.
  New cases cover excluded home records, changed source layout/totals/categories,
  duplicates, preserved manual dates, unknown service flags, phone anomalies and
  accurate structured-data licensing. CI also runs Chromium task/mobile checks.
- Hub checks: 88 Python tests, 127 Node tests, generated README, ordinary integration
  and built-site integration passed. No worker redeploy, API key or new service.

## Publication evidence

Application source commit: `9626d9260a32600d8bc897d98dadecd57332dcaf`;
browser-test follow-up: `9a64fb189f8f5b64ff23dcf398bf8bbfe8c2921b`.
The first run stopped before deployment because the no-JavaScript guide test
looked for a visible profile link inside a collapsed letter group. The follow-up
opens that group before checking the link. The complete source refresh, 94 Python
tests, 14 Node tests, offline build, Chromium checks and Pages deployment passed in
[46264812525](https://github.com/jsdyer/carecompass/actions/runs/46264812525).
The validated data capture was committed by the existing GitHub Actions bot.

Live verification on November 29 confirmed 13 sources and 22,968 listings in
`carecompass/data/status.json`, with PEI's original review time preserved. The
child sitemap contains 264 URLs, including all 50 new PEI/Saskatchewan guides.
Charlottetown's guide exposes official profile links when a letter group opens;
its shortlist link prefills PEI/Charlottetown. Changing to Saskatchewan/Saskatoon
returns 87 matching facilities with the source-coverage notice visible.
The catalogue probe was then refreshed from the deployed status file.

The hub's local build includes the new field note in its page sitemap, retains
the Care Compass child-sitemap reference and generates the new watchdog probes.
The existing territorial captures are retained with their original dates when
their sources fail a check; they are not presented as newly verified.
