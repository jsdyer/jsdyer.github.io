# Homepage counter and Admin totals

The read-only `coolcode-preview-counter` Worker returns three sitewide totals in one anonymous GET to <https://coolcode-preview-counter.jeffdyer.workers.dev/total>. No query string, additional endpoints, user-controlled SQL, writes, per-tool breakdowns or request details are supported.

- The homepage displays only **Filtered opens**. Its Site stats link jumps to this one counter. `opens.views` reads the last checked sitewide total from `counter_snapshot`. It starts with eligible tool and site opens, including visits to the homepage itself, and removes suspicious short bursts and distributed activity. `opens.checked` gives the UTC review time. [Review rules and older dates](../cloudflare-visitor/README.md#reviewed-public-count). Eligible loads have no detected automation and a browser-reported navigation type of `navigate` or `history`. Reloads and unknown navigation types stay out. An absent referrer is independent of the navigation type. A bookmark can count as an open.
- **Filtered pageviews** includes reloads and loads with no navigation information. `filtered.views` sums `traffic_screened_days.total` across the site and tools, excluding detected automation. The shared classifier and its limits are documented in [the visitor service](../cloudflare-visitor/README.md#screening-and-daily-audience-comparisons). Screening began December 24, 2026 at 05:52 UTC. Earlier loads and missed screening writes have no classification. No totals are backfilled.
- **All recorded views** preserves the original top-level `views` value from `counts` with `type='pageview'`, including older records and automation. The original dates and total remain available to earlier clients, the private reconciliation and the Data Drawer history collector. Keep the meaning of `views` stable for those readers.
- Each series has its own `first` and `last` UTC dates. A measured day with zero included loads counts toward coverage. The client treats an absent or inconsistent series as unavailable. Display a dash while opens are unavailable, including during rollout to older clients. Never substitute pageviews or subtract the totals to estimate bots.
- All three series can count someone reopening a page. None counts people. Network type and country do not affect inclusion. In browsers supporting the prerendering API the shared counter waits until activation, then checks privacy settings and eligibility as usual.

The original SQL views combine historical aggregates with the screened fields on new pageview rows. The public reader uses two saved rows, keyed by ID. No request scans either view. Apply the [counter migration](../cloudflare-visitor/counter-2026-12-26.sql) once to the reporting database before deploying this reader. A missing view is a coverage failure. Keep the compatibility views in place across releases.

## Publication and verification

Run `node --test tests/preview-counter.test.mjs tests/count-check.test.mjs tests/cloudflare-growth.test.mjs`, `python3 scripts/build.py` and `python3 tests/browser_smoke.py` from the root. Deploy the compatible visitor Worker first. Verify both the initial public_page_totals and counter_snapshot rows, then deploy `worker.mjs` as a content-only update to the existing counter before deploying Pages. Keep its D1 binding `COUNTS` to coolcode-outage and compatibility date 2026-01-01. Keep workers.dev enabled, preview URLs and observability disabled. No secrets, triggers or custom domain routes are required. Verify the deployed module hash and bindings. Publishing Pages alone cannot update this Worker.

Verify the response fields, CORS and cache headers with `curl -i https://coolcode-preview-counter.jeffdyer.workers.dev/total`. Check the two saved rows first. The scheduled job writes public_page_totals on the existing quarter-hour clock. A cold start reads the original counts and legacy screened rows once. Thereafter the running prefix covers closed days. Each update reads from the previous UTC split forward, including missed days. The split advances on the first tick at least five minutes after midnight. Repeated or out-of-order ticks cannot double-count or regress the snapshot. Public opens keep their separate review timestamp and last successful value under budget pressure. The public Worker only reads, including on a cache miss.

The producer is in services/cloudflare-visitor/public-counter.js and worker.template.js. Regenerate with python3 scripts/sync_operations.py. Deploy the visitor before the reader, use its existing schedule, and check that the stamp advances. Do not add a new trigger. For a historical correction before the prefix, reset split to the empty string and both past and pastIncluded to zero in the projection alone, leaving the source tables intact. Rebuild with pageTotalsRollup and pageTotalsParams. If intentionally lowering a lifetime total, replace the projection in a transaction after private reconciliation. Compare the saved totals first.

```sql
SELECT datetime(p.stamp*60,'unixepoch'),p.views,p.fViews,c.kept,datetime(c.checked*60,'unixepoch')
FROM public_page_totals p LEFT JOIN counter_snapshot c ON c.id=1 WHERE p.id=1;
```

Use the following more expensive checks only when investigating a persistent discrepancy.

```sql
SELECT MIN(day), MAX(day), SUM(total) FROM counts WHERE type='pageview';
SELECT MIN(day), MAX(day), SUM(total) FROM traffic_screened_days;
SELECT first,last,datetime(checked*60,'unixepoch'),eligible,kept,
       eligible-toolShort-toolDistributed-siteShort-siteDistributed AS expected
  FROM counter_snapshot WHERE id=1;
SELECT MIN(day), MAX(day), SUM(eligible), SUM(eligible-toolShort-toolDistributed-siteShort-siteDistributed)
  FROM counter_days;
```

The homepage and Admin use `assets/page-count.mjs` with no credentials or referrer. One shared response is cached for up to a minute. Raw and screened pageview totals refresh every 15 minutes, even during review pauses. The headline opens read uses a single primary key and never scans traffic history. It refreshes independently of the subtotal cache. The VPS normally reviews opens every 15 minutes, even during D1 savings. A deployment using only D1 reviews opens hourly and pauses provisional reviews in low or reserve mode. Visible pages check every 15 minutes and on return. Older responses without a review timestamp leave the new display blank.

In Admin under **Stats & reports → Pageviews**, the original eligible opens and four separate deductions appear alongside the three sitewide totals above the selected period, including when the traffic filter excludes automation or the selected window has no screening coverage. Select **All recorded views** and expand **Check the all-time total** to reconcile the original lifetime count with the independent site and tool totals. The pageview filter reports coverage and exclusions for the same window. The public and private readings may differ briefly due to timing or cache age. If a difference persists check dates, bindings, screening coverage and the saved review and the fixed queries before investigating collection.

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

The original all-time sum includes every accepted `pageview` row, including eligible
unlisted tools and historical IDs. It has no catalogue filter. To reproduce
the breakdown privately, run this read-only query on the VPS in `reports.sqlite`.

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
* `metrics/bridge.mjs` forwards eligible events. It derives the navigation
  type from the top-level document and adds `automated: true` when the browser
  declares WebDriver control. The sitewide source still uses the separate
  `via` field. Privacy signals, disabled JavaScript, blocked requests and
  embedded pages can all reduce coverage.
* On a tool, the bridge can send one additional `engaged` event in the
  30 minutes after a navigation or history pageview. The first
  browser-trusted pointer or key press on a visible page supplies this
  signal. Only the event type, tool ID and navigation type leave the browser.
  A press while the load report is pending waits for a successful response.
  Interaction totals use their own arrival times. Reading without pressing
  and leaving quickly can go unmeasured. This signal never increments any
  of the three public totals.
* The visitor Worker checks registered IDs and rate limits writes. Private owner matches do not alter the public total. Some automation looks like ordinary
  browsing, and a browser-reported press cannot establish human use.
* The daily totals cannot identify a particular record URL, deduplicate
  visitors or recover missed views. If coverage expands, record the effective
  date so future readers can interpret changes in the trend.
