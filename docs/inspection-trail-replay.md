# What a failed Inspection Trail search looks like

On December 4, 2026 we replayed the Nova Scotia **food** search in a local Cloudflare Worker runtime (Miniflare and workerd) with an isolated D1 database. We used the captured provincial results page, a local form fixture and a test identity. The screenshots show how the admin panel rendered the actual reports from that replay. Public searches continued normally.

## When the search failed

We substituted the [previous search parser](https://github.com/jsdyer/jsdyer.github.io/blob/787030715cb092b3514805e48b1d7488a05d5473/services/cloudflare-visitor/inspection-gateway.js) in the monitored Worker. The province listed multiple establishments under some report IDs. The old parser rejected the list. The HTTP request returned **502** and the same message that visitors had seen. Reading the private report showed one failure at 10:21 UTC. Anonymous access returned 401.

![One Inspection Trail failure with no later success](inspection-drill-before.png)

## After restoring the current parser

We kept the same local database and replayed the same response with the deployed Worker code. The request returned **200** with 239 listings and the first 200 displayed. The private report retained the failure and recorded success at 10:22 UTC. We also independently checked the public search and received the same counts.

![The same failure with a later success recorded](inspection-drill-after.png)

[Live errors](https://coolcode.ca/admin/#errors) groups requests by route, status and reason. A later success can come from another search or a cache. Check the original example before closing an investigation. The production log omits search terms. The original local replay was subsequently imported with its original UTC times and a local label.

## Production verification

At 10:49 UTC on December 4, a separate, temporary request to the deployed Worker supplied an incomplete listing to the real provincial parser. It returned HTTP 502 with the original error message. We verified both records in production D1, removed the temporary request path and checked the public search again. It returned 239 listings. The temporary request never changed public search behaviour.

Open **Live errors → Recorded tests** to see both records. Expand **Test Inspection Trail error logging** to repeat the deployed test. Each click runs the parser against a fixed incomplete response and keeps a separate result. The test exercises the parser, error classification and storage. The hourly public search checks connectivity and actual listings. Tests stay visible independently of the ordinary traffic window.

## Repeat the automated check

From the homepage checkout, run `node --test tests/cloudflare-outcomes.test.mjs`. This also runs during Pages validation. The test gives the current parser an incomplete list to exercise the same failure path, then returns a complete list with shared IDs. It checks the HTTP response, private summary and success marker. The [adapter tests](../tests/cloudflare-inspection-gateway.test.mjs) separately cover repeated IDs beyond the display limit.

For a manual historical replay, use a disposable local database and the Worker in `services/cloudflare-visitor/worker.js`. Supply the public province form and search results as local fixtures. Replace only `inspectionParseSearch` in the temporary copy with the linked older version. Request `/api/inspectiontrail/search?q=food&mode=search`, then read `/admin/errors?days=7` with the local test identity. Restore the current parser and repeat in the next UTC minute. Keep the same database so the report shows both observations. Never publish the test build.
