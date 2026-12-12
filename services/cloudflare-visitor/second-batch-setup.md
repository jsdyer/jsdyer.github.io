# Second discovery batch API update

Replace the existing `coolcode-visitor-api` Worker with `worker.js` from this directory.
Keep the current DB binding and Secrets. The update preserves all 271 registered tool
IDs and all existing API handlers, including Screen Places and Plane Here.

No new credential is needed: `TMDB_READ_ACCESS_TOKEN` and `WOLFRAM_APP_ID` are already
configured as Secrets. No separate migration or binding is needed; the new bounded
cache and quota tables are created on first use in the existing D1 database.

| Route | Purpose | Limits |
| --- | --- | --- |
| `GET /api/screenradar/person?wikidata=Q...` | Exact Wikidata-to-TMDb person lookup and notable acting credits | 30 distinct credits; one-day cache; 1,000 lookups/day |
| `GET /api/domain-biography/archive?domain=example.ca&mode=homepage` | Successful HTML homepage capture observations | 2,500 rows, explicit truncation, six-hour cache |
| `GET /api/domain-biography/archive?domain=example.ca&mode=pages` | Archived about/contact URLs | 500 distinct URLs; optional `from`/`to` years on both modes |
| `POST /api/measurebench/answer` | Explicit optional Wolfram Short Answers | 300-character JSON `query`, 50 attempts/day and 1,000/calendar month. No answer caching. |

Wolfram caps are shared across all Worker instances and enforced by one atomic D1
statement. Each request, including a repeat or a failed upstream call, counts.
Wolfram responses bypass the upstream and downstream caches. The adapter never
stores answers, queries or query hashes. Only aggregate usage counters persist.
Measure Bench links the displayed calculation to its specific Wolfram result.
Local calculations stay available when the allowance is exhausted. No provider
call is made if D1 is unavailable. Never submit private inputs.
The shared cache for the other discovery routes retains at most 512 entries.


Wayback counts describe the requested homepage and returned date range, not every
page on the domain or its registration date. Truncated results are lower bounds.
Source outages remain visible and must not be interpreted as zero captures.

Feed Harbour also permits only the reviewed canonical RSS paths under Civic Revision
and Release Receipt. Other CoolCode paths and Worker hosts remain blocked, avoiding
a recursive public proxy. Public GitHub raw RSS mirrors work with the existing
gateway while this deployment is pending.

## Validation

The new gateway has real SQLite tests for quota boundaries, credential isolation,
cache behavior, archive caps/date filtering, safe URLs and actor identity. A workerd
runtime test exercises the real D1 binding with eight simultaneous requests at the
last daily quota slot: exactly one provider request succeeds. Existing gateway tests
and Cloudflare type checks also pass. Verify the generated module against the deployed version and record the receipt.
When upgrading from the previous build, check for and remove only retired rows
where the discovery_cache.id matches the exact prefix `second-batch.v1:wolfram:`.
Preserve other sources and quota counters.
