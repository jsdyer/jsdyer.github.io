# Did the lookup return a usable answer?

Open [Admin → Service status](https://coolcode.ca/admin/#services) for the latest scheduled results. Expand the history for recent failures and recoveries. A healthy homepage can coexist with a broken search. The [routing inventory](live-dependency-inventory.md) identifies which requests the shared Worker can see.

[CoolCode service checks](https://github.com/jsdyer/jsdyer.github.io/actions/workflows/service-monitor.yml) requests one public example per check at minute 37 each hour, on relevant changes to main (including edits to `data/experiences.json`) and on manual runs. GitHub can delay or skip a run. Loading Admin reads the saved report. Its separate browser check repeats only the four site checks, so opening the dashboard does not spend third-party lookup quotas.

The monitor spaces Explore HTML reads 350 milliseconds apart. For example, 95 activities plus the directory start over about 33 seconds. Requests to the same third-party host start 1.2 seconds apart. Shared Worker requests start immediately. This spaces out the Halifax weather, climate and river requests to api.weather.gc.ca. Elapsed time excludes this initial delay. If two or more checks on a host get no HTTP response during the same run, the dashboard groups them and keeps each result visible. A shared host alone cannot locate the fault.

If a scheduled request fails before receiving an HTTP response, the runner waits two seconds and retries once. The result shows both attempts and uses the final outcome for the streak. HTTP failures, rate limits and invalid data are reported immediately. A connection failure is specific to the runner’s network until independently confirmed.

## What the runner tests

The hourly report includes four site services, 13 lookups, every activity in the Explore catalogue and the Explore directory. The total grows with the catalogue. For example, 95 activities yield 113 checks. The 100-event cap limits change history only. The current table and the VPS report include every check. The four site checks look for homepage markup, readable catalogue entries, the sitemap index and a healthy visitor API with D1.

### Explore activities and directory

[Admin → Service status](https://coolcode.ca/admin/#services) lists all the [Explore activities](https://coolcode.ca/explore/) by kind. Search by activity name, check ID, public path, group, parent tool or trail name. Choose a page status to isolate failures, waiting pages or passes. Matching groups open automatically. Clear the filters to return to all groups. Follow a page link, check its parent tool and read its current streak. Failures open their groups automatically. A new or moved page shows as waiting until a matching ID, URL and parent arrive in the saved report. The dashboard reads [the public index](https://coolcode.ca/explore/index.json) once on first opening this panel. The overview reuses the saved report without checking individual pages again.

Use **Trail** to see pages on any trail, pages outside all trails or a specific route. Trails with failed stops come first, followed by trails awaiting a sample. A selected trail shows every stop in order, with a link to the live trail and the check result for each page. Search and page status narrow the detailed results below that route. Each page belongs to at most one trail. A trail passes every stop only when all its pages have matching passing samples. The directory link check is shown separately.

The runner reads [the same catalogue](../data/experiences.json) from the repository. Each activity needs its own canonical URL, both reviewed page markers and closing document tags. A fallback or incomplete page can fail even with HTTP 200. A missing marker number identifies which entry to compare with the published HTML. The check ID tracks page health over time. Historical traffic stays under the existing counters. Old Web Explorer and Canadian Data Quiz Night are topic guides with no parent tool.

The `explore-index` check compares the directory cards with the structured list in the same published response. Each card must launch its own unique destination and link to two distinct other activities on the list. The directory must offer at least one trail. Each trail needs a unique ID, distinct cards and the next stop as the first recommendation on each preceding card. In the trail browser, each title must lead to its own trail and each ordered list must follow the selector’s exact sequence of page links. Cards link back to their own trail. A failure reports the position of the card when possible. The check also requires the correct canonical URL, the `experience-list` element and a complete document.

A monitor run can start before Pages publishes an expansion. The previous directory can pass while new destinations are already receiving their first checks. After publication, verify that the public index matches the edited catalogue. On the first deployment of Explore itself, the push run defers the directory check until an hourly or manual run establishes its baseline. Once that sample appears, relevant pushes check the directory too.

### Project pages with application checks

These activities additionally require the expected application module and four control or result IDs. Same-origin responses need no cross-origin permission header. These requests only read HTML. They do not execute JavaScript, open visitor files, play audio or send pageview events. The browser tests in each project exercise the actual controls.

| Service check ID | Page | Parent tool ID | Required controls or results |
| --- | --- | --- | --- |
| `long-distance` | [Long Distance](https://coolcode.ca/telecompulse/long-distance/) | `telecompulse` | Route, year, minutes and price |
| `bc-hydro-history` | [BC Hydro Bill History](https://coolcode.ca/tariffbench/bc-hydro-history/) | `tariffbench` | From year, to year, chart and unit price |
| `robintrack-replay` | [Robintrack Replay](https://coolcode.ca/marketshadows/robintrack/) | `marketshadows` | Symbols, scrubber, holder bars and plot |
| `hum-hunt` | [Hum Hunt](https://coolcode.ca/blinklog/hum/) | `blinklog` | Rise, band, bursts and level export |
| `yarn-weather` | [Yarn Weather](https://coolcode.ca/weatherarchive/yarn-weather/) | `weatherarchive` | Location, year, fitted pattern and day |
| `same-sky` | [Same Sky](https://coolcode.ca/satpasses/same-sky/) | `satpasses` | Satellite, instant, invitation and calendar |
| `date-the-tape` | [Date the Tape](https://coolcode.ca/decadebox/date-the-tape/) | `decadebox` | Clues, opponent, temperature tolerance and date matrix |
| `dial-a-day` | [Dial a Day](https://coolcode.ca/decadebox/dial-a-day/) | `decadebox` | Digits, dial, call and voice memo |
| `away-watts` | [Away Watts](https://coolcode.ca/tariffbench/away-watts/) | `tariffbench` | Chart, date range and rise threshold |
| `one-more-minute` | [One More Minute](https://coolcode.ca/halifaxnext/one-more-minute/) | `halifaxnext` | Departure, walk, arrival and display |
| `stamp-tray` | [Stamp Tray](https://coolcode.ca/photolab/stamp-tray/) | `photolab` | Sheet, ruler, crop and export |
| `route-fold` | [Route Fold](https://coolcode.ca/trailglass/route-fold/) | `trailglass` | GPX, title, stops and PDF |
| `pocket-freenet` | [Pocket FreeNet](https://coolcode.ca/slowweb/pocket-freenet/) | `slowweb` | City, chart selection, budget and preview |

The two Decade Box pages share a parent tool while retaining separate service histories. After a markup change, check the module path and control IDs in `applications`. Publish the project page first. The [VPS watchdog](../services/refresh-watchdog/README.md#explore-pages-in-the-hourly-report) reads the resulting sample report.

The separate [browser tasks](data-integrity.md) exercise these examples at 360 and 1280 pixels. They compare two audio rhythms, change a blanket pattern from Toronto to Halifax, test shared viewing or a real gap and follow Tape A’s solution to a playable bulletin. The second group prices a recurring load, moves a Halifax commute by one minute, compares two postmarks, trims a walk and sends a page size to a transfer simulation. Repeat them with Playwright Chromium installed from the catalogue browser requirements.

```sh
python3 scripts/replay_litmus.py --tool telecompulse --tool tariffbench --tool marketshadows
python3 scripts/replay_litmus.py --tool blinklog --tool weatherarchive --tool satpasses --tool decadebox
python3 scripts/replay_litmus.py --tool tariffbench --tool halifaxnext --tool photolab --tool trailglass --tool slowweb
```

The [archive trail](https://coolcode.ca/explore/#trail-archive) also checks the cost of a ten-minute call, two identical BC Hydro bills and the day Carnival passed Amazon. The Tesla and Ford preset requires data outside the opening six symbols. The browser report and traffic totals retain the parent IDs. The hourly checks keep separate histories for each page.

### Thirteen public lookups

These requests send the production origin and check whether the response permits an anonymous read from `https://coolcode.ca`. A successful HTTP status alone is insufficient.

| Tool | Sample and required evidence |
| --- | --- |
| Domain Biography via Worker | The CIRA homepage example must return dated, exact-host captures from a recent index lookup and identify any exclusions or row cap. |
| Inspection Trail via Worker | Nova Scotia search for **food**. Dated listings must have IDs, names, address fields and a count consistent with the total and 200-row limit. |
| Halifax Next via Worker | The binary vehicle feed must have a readable GTFS Realtime version and a header timestamp within 30 minutes. An empty overnight service can pass. |
| Label Compare | Open Food Facts must return the requested sample barcode, a name and a numeric nutrition value. |
| Book Graveyard | Open Library must find *Anne of Green Gables* with a work ID. |
| Weather Window | Environment Canada must report a Halifax temperature observed within six hours. |
| Weather Archive and Station Weather | The climate collection must include all 30 dates in November 2024 at station 8202251 and at least one rain value. Zero rainfall counts. |
| River Pulse | A fixed week in the hydrometric archive must contain a dated water measurement at Fraser River at Hope. |
| Night Finder | Open-Meteo must return matching time and cloud arrays with an upcoming cloud percentage. |
| FX Receipt | The Bank of Canada must have a positive USD/CAD observation within ten days, allowing for closed markets. |
| Civic Lookup | Open North must return the fixed Ottawa postal code and a named representative. |
| Research Ledger | Crossref must supply a work title and DOI. |
| Wiki Trails | Wikipedia must return a titled article with coordinates near the public Halifax example. |

The runner uses fixed GET requests without credentials. It rejects redirects and limits project pages and lookup bodies to 5 MB each. Core site requests have 12 seconds, Explore pages and ordinary lookups 25 seconds, Halifax Next 35 seconds and Inspection Trail 40 seconds. The public report contains sample URLs, timing, status and fixed diagnostic messages. It contains no visitor data, returned records, response headers or exception text. A scheduled request to the Worker can itself contribute to Worker error counts.

These are samples from one network. A provider can block a runner, change a sample record or serve cached data. A passing result cannot guarantee a browser's content policy, preflight, rendering, secondary provider, every query or every minute between checks. Historical examples check continued access to known data. The separate collector report tracks saved dataset refreshes.

## Read the report or connect an outside monitor

The [public JSON report](https://raw.githubusercontent.com/jsdyer/jsdyer.github.io/collector-outcomes-log/service-checks.json) is independent of the Pages deployment. The workflow writes to the same history branch as the collector report, serializes the writers and still runs the collector observation job after a failed sample. A failed sample publishes its result and fails the workflow. A runner or publication failure can leave the previous report in place.

- In a JSON monitor such as Uptime Kuma, require the top-level boolean `ok` to be true. Checking HTTP 200 on the report alone misses failures.
- **Check freshness separately.** Alert when the report cannot be read, or when `checked_at` is missing or over two hours old. A previous green report can remain online indefinitely. Use a timestamp comparison or a separate watchdog if the monitor only supports equality. No new notification destination is configured here.
- Each check records the last success and failure and the observed streak. `since` starts at the first sample in the current passing or failing streak. `consecutive` counts observations, including those separated by a missed run. Neither value measures exact downtime.
- The newest 100 changes include initial failures, changed failure reasons and recoveries. A first successful sample starts a baseline. The run link supplies the full table. The branch history retains earlier snapshots.

If a check fails, try the same example in the deployed tool and compare the provider's public result. A browser access error points to the allowed origin header. A 200 with missing fields can indicate a provider format change. Compare Worker-backed failures with [Live errors](https://coolcode.ca/admin/#errors). After a fix, choose **Run workflow** on main and verify the new timestamp and recovery. If the report itself is late, check Actions and the branch publication step first.

## Add or change a sample

For an Explore page, publish the destination first, verify its canonical URL and choose two stable pieces of page-specific HTML. Add the entry to [the activity catalogue](../data/experiences.json) with a unique ID and a relative CoolCode path. Keep the ID when renaming a page. The next scheduled or manual run picks up catalogue edits automatically. Layout changes to the ten projects above may also require updating the module or control IDs in the [check definitions](../admin/service-checks.mjs).

For a lookup, edit [the check definitions](../admin/service-checks.mjs). Choose a stable public input, a meaningful result condition and a fixed diagnostic. Keep the same ID for continuity or use a new ID for a different operation. Avoid private inputs, arbitrary destinations, expensive requests, writes and providers whose terms or quotas preclude hourly checks. Update this table and the routing inventory when the tool changes providers.

After building the site, run `node --test tests/service-checks.test.mjs` with offline fixtures. Include a valid response and a misleading success. Run `node scripts/check_services.mjs` for a live sample. Add `--report /tmp/coolcode-checks.json` to exercise history locally across runs. The command exits nonzero on any failed sample. Publishing the check definitions to main starts the workflow. Verify the Actions summary and the new report in Admin. No API key or browser telemetry is required.
