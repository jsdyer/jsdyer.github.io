# Provincial records release — November 29, 2026

Four new tools and three expansions are implemented and pushed to their existing repositories with setup, source, refresh and deployment instructions. Every human-authored outgoing commit uses `911357+jsdyer@users.noreply.github.com` for both author and committer. The existing GitHub authorization was retained. No ZIP or Git bundle is a publication substitute.

## Published coverage

| Tool | Imported or reviewed coverage | Result guides |
| --- | --- | ---: |
| DIN Compare | BC and Ontario formulary records matched to 39,776 real DINs; existing live Health Canada product comparison preserved | 8 |
| Inspection Trail | 20,495 Toronto establishments and 129,845 observation rows; existing NS lookup preserved | 9 |
| Well Layers | 160 sampled Ontario logs from eight townships plus 66 BC/NS logs; on-demand Ontario well ID lookup | 16 |
| Wait Atlas | 210,170 BC/NS published wait-time rows across 215 province/procedure series | 8 |
| Water Notice | 65 Saskatchewan WSA/Environment and 49 Manitoba public-system advisory records in the initial capture | 8 |
| Rebate Routes | Ten manually reviewed program references across seven provinces plus former federal programs | 10 |
| Rental Desk | Deposits, rent-change procedures and official forms for all ten provinces and three territories | 13 |

Counts describe these November 29 captures and reviews. The 72 result guides, seven directories and seven tool roots total 86 project sitemap URLs. Every published URL was retrieved successfully and checked for exactly one H1, its own canonical and absence of noindex. Every collection directory links to every guide in its sitemap. The hub's generated sitemap index registers all seven project sitemaps. Query permutations and personal selections are excluded. The new field note works through actual records and links the tools, result pages and original sources.

## Dates, interpretation and expansion limits

- DIN Compare keeps provincial plan/restriction records separate from personal eligibility, payment amounts and product status. BC's file edition is November 17, 2026; Ontario's search edition is October 30, 2026. After an initial valid Ontario capture, GitHub Actions encountered a source CAPTCHA. Automated Ontario requests were removed. Its original November 29 capture is retained with a visible warning, and fresh BC/DPD collection succeeds without changing the Ontario date. Replacing that snapshot requires a permitted official export or retrieval route. No CAPTCHA was bypassed.
- Toronto publishes observation IDs but no separate visit identifier in this CSV. Date/status groups are not labelled as numbers of inspection visits. Original findings, severity, outcomes and dates remain intact. The source's literal missing-unit `None` placeholder before postal codes is omitted for display; report data retains `source_address` unchanged.
- Ontario well intervals retain raw material codes and original feet/metre bounds. The sample is bounded and cannot support province-wide geology or water-quality claims. Alberta was not imported: its catalogue indicates an open licence while the download page says acquiring-client sole use. Resolve reuse permission before public redistribution.
- Wait Atlas keeps provincial definitions, fiscal/calendar periods, units, consultation/surgery stages and suppression distinct. Nova Scotia's imported open-data history ends in 2025 Q2, with links to its newer public website. CIHI data was not imported because its terms require written permission for incorporation into software.
- Water Notice retains each source scope and advisory wording. Source disappearance is not confirmed lifting, and missing search results are not an all-clear. Saskatchewan content is attributed under its non-commercial reproduction terms; review those terms if the site's use changes. Manitoba's imported layer is limited to public-system boil-water advisories.
- Rental Desk and Rebate Routes use manually reviewed official sources with visible review dates and age notices. They do not calculate eligibility, legal deadlines, combined rebate amounts or individualized conclusions. Yukon transitional tenancy information is explicitly flagged. Closed program intakes remain visible as closed references.

## Verification and publication

Each app's Python/Node tests, build and GitHub Pages workflow pass. The browser workflows include mobile checks. Live interactive checks covered DIN-name selection and restriction display; Toronto street search and history; Ontario well 1904682 with five intervals and source units; switching wait-time provinces; Candle Lake's two system matches; Ontario rental comparison; and Ontario heat-pump preapproval guidance.

| Tool | Verified successful Pages run |
| --- | --- |
| DIN Compare | https://github.com/jsdyer/dincompare/actions/runs/46289130570 |
| Inspection Trail | https://github.com/jsdyer/inspectiontrail/actions/runs/46289455108 |
| Well Layers | https://github.com/jsdyer/welllayers/actions/runs/46288304491 |
| Wait Atlas | https://github.com/jsdyer/waitatlas/actions/runs/46289147507 |
| Water Notice | https://github.com/jsdyer/waternotice/actions/runs/46289161037 |
| Rental Desk | https://github.com/jsdyer/rentaldesk/actions/runs/46289179637 |
| Rebate Routes | https://github.com/jsdyer/rebateroutes/actions/runs/46288377505 |

Hub checks pass: 88 Python tests, 127 Node tests, offline integration, generated README, guide/manifest import and built sitemap/catalogue validation. Watchdog checks pass: 109 tests and 223 validated targets. Complete repository accounting covers 322 public repositories, 316 listed tools and 15 exclusions with no unreviewed repositories. The workflow inventory verifies all 307 source repositories, checking remote workflow blob hashes before parsing; the hub is read from this checkout. Static reference tools are explicitly recorded without schedules.

The live Cloudflare registry accepts all 317 measured IDs (316 public tools and one existing unlisted prototype). No events or issue reports were submitted during verification. The generated Worker diff adds only the four already-live IDs.

## Existing operational exceptions

The live visitor Worker contains earlier manual diagnostic changes that differ from the repository and its November 26 deployment receipt. Automatic approval review previously rejected creating a new diagnostic secret binding. No Worker code, binding or authorization was changed in this release. The existing registry is correct for this batch, but `check_integration.py --deployment` still reports the known source/receipt drift. Preserve the live diagnostic edits until specifically authorized reconciliation can be completed; do not overwrite them just to make the receipt check pass.

The private VPS watchdog downloads the generated target registry each pass. The new targets, source-step names and freshness probes are published through this repository; no runtime installer change is required. Public workflow success and published check timestamps do not prove the private server's installed credentials or dispatch permissions. Its next private report must confirm those separately.

No additional data-provider API keys are required for the implemented coverage. Alberta well redistribution and CIHI software reuse require permission clarification, not an API key. Ontario formulary automatic updating requires a permitted source route.
