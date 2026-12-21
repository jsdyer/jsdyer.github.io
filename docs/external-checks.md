# Did the lookup return a usable answer?

Open [Admin → Service status](https://coolcode.ca/admin/#services) for the latest scheduled results. Expand the history for recent failures and recoveries. A healthy homepage can coexist with a broken search. The [routing inventory](live-dependency-inventory.md) identifies which requests the shared Worker can see.

[CoolCode service checks](https://github.com/jsdyer/jsdyer.github.io/actions/workflows/service-monitor.yml) requests one public example per check at minute 37 each hour, on relevant changes to main and on manual runs. GitHub can delay or skip a run. Loading Admin reads the saved report. Its separate browser check repeats only the four site checks, so opening the dashboard does not spend third-party lookup quotas.

The monitor staggers the first requests to the same external host by 1.2 seconds. This spaces out the Halifax weather, climate and river requests to api.weather.gc.ca. Elapsed time excludes this initial delay. If two or more checks on a host get no HTTP response during the same run, the dashboard groups them and keeps each result visible. A shared host alone cannot locate the fault.

If a scheduled request fails before receiving an HTTP response, the runner waits two seconds and retries once. The result shows both attempts and uses the final outcome for the streak. HTTP failures, rate limits and invalid data are reported immediately. A connection failure is specific to the runner’s network until independently confirmed.

## What the runner tests

The four site checks look for homepage markup, readable catalogue entries, the sitemap index and a healthy visitor API with D1. The thirteen lookups below also send the production origin and check whether the response permits an anonymous read from `https://coolcode.ca`. A successful HTTP status alone is insufficient.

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

The runner uses fixed GET requests without credentials. It rejects redirects and limits lookup bodies to 5 MB. Site requests have 12 seconds, ordinary lookups 25 seconds, Halifax Next 35 seconds and Inspection Trail 40 seconds. The public report contains sample URLs, timing, status and fixed diagnostic messages. It contains no visitor data, returned records, response headers or exception text. A scheduled request to the Worker can itself contribute to Worker error counts.

These are samples from one network. A provider can block a runner, change a sample record or serve cached data. A passing result cannot guarantee a browser's content policy, preflight, rendering, secondary provider, every query or every minute between checks. Historical examples check continued access to known data. The separate collector report tracks saved dataset refreshes.

## Read the report or connect an outside monitor

The [public JSON report](https://raw.githubusercontent.com/jsdyer/jsdyer.github.io/collector-outcomes-log/service-checks.json) is independent of the Pages deployment. The workflow writes to the same history branch as the collector report, serializes the writers and still runs the collector observation job after a failed sample. A failed sample publishes its result and fails the workflow. A runner or publication failure can leave the previous report in place.

- In a JSON monitor such as Uptime Kuma, require the top-level boolean `ok` to be true. Checking HTTP 200 on the report alone misses failures.
- **Check freshness separately.** Alert when the report cannot be read, or when `checked_at` is missing or over two hours old. A previous green report can remain online indefinitely. Use a timestamp comparison or a separate watchdog if the monitor only supports equality. No new notification destination is configured here.
- Each check records the last success and failure and the observed streak. `since` starts at the first sample in the current passing or failing streak. `consecutive` counts observations, including those separated by a missed run. Neither value measures exact downtime.
- The newest 100 changes include initial failures, changed failure reasons and recoveries. A first successful sample starts a baseline. The run link supplies the full table. The branch history retains earlier snapshots.

If a check fails, try the same example in the deployed tool and compare the provider's public result. A browser access error points to the allowed origin header. A 200 with missing fields can indicate a provider format change. Compare Worker-backed failures with [Live errors](https://coolcode.ca/admin/#errors). After a fix, choose **Run workflow** on main and verify the new timestamp and recovery. If the report itself is late, check Actions and the branch publication step first.

## Add or change a sample

Edit [the check definitions](../admin/service-checks.mjs). Choose a stable public input, a meaningful result condition and a fixed diagnostic. Keep the same ID for continuity or use a new ID for a different operation. Avoid private inputs, arbitrary destinations, expensive requests, writes and providers whose terms or quotas preclude hourly checks. Update this table and the routing inventory when the tool changes providers.

After building the site, run `node --test tests/service-checks.test.mjs` with offline fixtures. Include a valid response and a misleading success. Run `node scripts/check_services.mjs` for a live sample. Add `--report /tmp/coolcode-checks.json` to exercise history locally across runs. The command exits nonzero on any failed sample. Publishing the check definitions to main starts the workflow. Verify the Actions summary and the new report in Admin. No API key or browser telemetry is required.
