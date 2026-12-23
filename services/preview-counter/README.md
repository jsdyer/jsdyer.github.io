# Homepage page view counter

The standalone `coolcode-preview-counter` Worker serves one public aggregate
at <https://coolcode-preview-counter.jeffdyer.workers.dev/total>. It reads existing
pageview counts from the visitor database. The minimum and maximum UTC days are
the first and last days with recorded views. The last day can be incomplete.
Repeat views count. Coverage depends on which pages send events and which
browsers allow counting. The result cannot establish a unique visitor count.

The module accepts GET /total with no query. It returns only the date range and
sum and caches them for up to one minute. It has no write statements. Completed UTC days have a separate edge subtotal. The cutoff advances at
00:05 UTC so the minute refresh usually reads only today. Corrections to closed
days may take until the next daily cutoff to appear. The D1
binding itself has database access, so review any changes to this Worker before
deployment. Keep the SQL fixed. Do not add caller-supplied filters or report data.

Run `node --test tests/preview-counter.test.mjs`. Deploy worker.mjs as the
module entry point with compatibility date 2026-01-01, a D1 binding named
COUNTS to coolcode-reports, workers.dev enabled, preview URLs and observability
disabled. There are no secrets, cron triggers or custom domain routes. Verify
the JSON and CORS header after deploying. Publishing GitHub Pages alone does
not update the Worker.

The production homepage reads this aggregate without credentials or a
referrer using `assets/page-count.mjs`. Both counters share the response.
The page checks again after one minute and on returning to a visible tab.
Failures show an unavailable message and a dash. No saved number is substituted.
The displayed read time is when the response arrived. The underlying count can be cached.

In Admin → Stats & reports → Pageviews, the lifetime comparison reads the
same public endpoint. The private side independently sums all daily pageviews
and partitions them between site and tool records in the same D1 batch as the
selected window. Changing the window or filtering the tool list never limits
the lifetime sum. A public snapshot can be behind or ahead of the report if
they were read at different times. If a gap persists, refresh both, check the
first and last UTC dates, verify both bindings point at coolcode-reports and
compare the fixed SQL above with the private lifetime query. Never adjust a
count just to make the displays agree.

## Homepage change on December 6, 2026

Both `/` and the classic directory at `/v1/` count eligible visits under
`site`. Featured card impressions and clicks remain on the classic page.
The redirect at `/v2/` sends no event. Check both homepages with
`python3 tests/browser_smoke.py` after building. The aggregate Worker needs
no deployment when changing the homepage URL.

## Coverage change on December 3, 2026

Existing counts stay intact, including historical prototype views. The homepage
and public information sections now send a single shared `site` ID. Admin shows
this amount separately and includes it in daily totals. Tool rankings keep their
tool-only denominator. Changing a filter or answering a quiz question in the
same document does not generate another view.

The hub build in `scripts/tool_layout.py` supplies the allowed public browser
IDs, minus the privacy exceptions, and an explicit list of public sections.
Admin, private report forms, internal utilities, unlisted tools and the former V2 preview path stay
outside those lists. Both counter bundles also skip pages marked noindex and
redirect documents. Existing historical rows remain in the total. The Worker
still accepts older valid IDs, so cached earlier clients can briefly continue
reporting under their old rules.

For a new public hub section, review its privacy commitments before updating
`COUNT_SECTIONS` and About. Run `python3 scripts/build.py` and
`python3 tests/browser_smoke.py`, then publish through the usual Pages workflow.
This change uses the existing collector and database without a Worker release.
Independently deployed tools still need their own templates to include either
`/assets/tool-metrics.js` (navigation and counts) or `/assets/page-views.js`
(counts only). Use a deferred script with `referrerpolicy="no-referrer"`.
Review each template, including its content policy and privacy promises,
before opting it in. Keep the two isolated tools independent.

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
the pageview rows. Classic homepage featured impressions and clicks are separate
events. Checking a tool's landing page alone cannot establish coverage of its
record pages. Inspect the served HTML for the shared script on each template,
including generated records. A plain HTTP GET avoids creating test events.

* `assets/tool-metrics.js` runs on top-level pages at the production origin.
  On a participating tool page it sends the first path component once per document load.
  On a participating hub information page or the homepage it sends `site`.
  Query changes and in-page interactions do not independently count.
* `metrics/bridge.mjs` forwards eligible events. Privacy signals, disabled
  JavaScript, blocked requests and embedded pages can all reduce coverage.
* The visitor Worker checks registered IDs and rate limits writes. It does
  not distinguish the owner from readers or reliably separate automated
  browsers. A repeat load can count again.
* The daily totals cannot identify a particular record URL, deduplicate
  visitors or recover missed views. If coverage expands, record the effective
  date so future readers can interpret changes in the trend.
