# V2 page view counter

The standalone `coolcode-preview-counter` Worker serves one public aggregate
at <https://coolcode-preview-counter.jeffdyer.workers.dev/total>. It reads existing
pageview counts from the visitor database. The minimum and maximum UTC days are
the first and last days with recorded views. The last day can be incomplete.
Repeat views count. Coverage depends on which pages send events and which
browsers allow counting. The result cannot establish a unique visitor count.

The module accepts GET /total with no query. It returns only the date range and
sum and caches them for up to 15 minutes. It has no write statements. The D1
binding itself has database access, so review any changes to this Worker before
deployment. Keep the SQL fixed. Do not add caller-supplied filters or report data.

Run `node --test tests/preview-counter.test.mjs`. Deploy worker.mjs as the
module entry point with compatibility date 2026-01-01, a D1 binding named
COUNTS to coolcode-reports, workers.dev enabled, preview URLs and observability
disabled. There are no secrets, cron triggers or custom domain routes. Verify
the JSON and CORS header after deploying. Publishing GitHub Pages alone does
not update the Worker.

Only the production-origin V2 preview reads the counter. It omits credentials
and referrer and sends no tracking event. If unavailable, the page retains the
dated snapshot from completed UTC days through 2 December 2026. To refresh the
fallback, sum the same counts for complete days and update both displayed
numbers, the accessible label and the coverage dates in templates/home-v2.html.

## Auditing coverage

The displayed sum includes every accepted `pageview` row, including eligible
unlisted tools and historical IDs. It has no catalogue filter. To reproduce
the breakdown privately, run this read-only query on the reports database.

```sql
SELECT type, tool, MIN(day) AS first_day, MAX(day) AS last_day, SUM(total) AS events
FROM counts
GROUP BY type, tool
ORDER BY type, events DESC;
```

Compare the IDs with `data/tools.json` and `data/unlisted-tools.json`. Sum only
the pageview rows. Homepage featured impressions and clicks are separate
events. Checking a tool's landing page alone cannot establish coverage of its
record pages. Inspect the served HTML for the shared script on each template,
including generated records. A plain HTTP GET avoids creating test events.

* `assets/tool-metrics.js` runs on top-level pages at the production origin.
  On a tool page it sends the first path component once per document load.
  Query changes and in-page interactions do not independently count.
* `metrics/bridge.mjs` forwards eligible events. Privacy signals, disabled
  JavaScript, blocked requests and embedded pages can all reduce coverage.
* The visitor Worker checks registered IDs and rate limits writes. It does
  not distinguish the owner from readers or reliably separate automated
  browsers. A repeat load can count again.
* The daily totals cannot identify a particular record URL, deduplicate
  visitors or recover missed views. If coverage expands, record the effective
  date so future readers can interpret changes in the trend.
