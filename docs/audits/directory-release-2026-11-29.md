# Provincial directory release review — November 29, 2026

## Directory implementations

| Tool | Imported records | Coverage | Generated result guides |
| --- | ---: | --- | ---: |
| SchoolCompass | 6,868 | BC and Ontario | 10 |
| CareHomeAtlas | 1,887 | Ontario, Nova Scotia and historical BC assisted living | 12 |
| TradeLicence | 54,610 | Québec active RBQ construction licences | 9 |

Each app has editable examples, arbitrary search within its capture, exact-community and type filters, a private six-record shortlist, comparison, source-preserving CSV exports, direct source links and crawlable community results. Their repositories own the imports, captures, builders, daily Pages workflows and separate schedule guards. No additional data-provider API keys are required.

The BC assisted-living CSV is an August 2022 historical directory, despite a current download succeeding. The UI and guide pages disclose this date. School enrolment is not capacity, care beds are not vacancies, active-licence data does not establish the status of missing entries, and the RBQ annual payment date is not labelled as expiry. Qualification-only codes are separate from work filters. Unnamed RBQ entries retain their searchable licence numbers.

## Verification completed locally

- For each app: 12 Python checks and 6 Node checks pass, including real captures/builds, provenance, complete-source rejection, nullable RBQ fields, exact-community filtering, safe links and CSV formulas.
- Interactive desktop checks cover useful defaults, example switches, shortlist comparisons and numeric licence lookup. Phone-width checks at 390 CSS pixels cover all three apps, no horizontal overflow, Langley early immersion (5 results), Toronto long-term care (35 results) and a single licence-number result.
- Hub: 88 Python checks pass. All 127 Node checks pass after building. Built catalogue and sitemap checks pass for 312 public tools.
- Watchdog: 109 tests and validation of 220 scheduled targets pass.
- Complete public repository inventory: 318 repositories fetched on November 29. The three new repos are the only previously unreviewed entries; the prepared catalogue accounts for them. A complete remote workflow scan covers all 303 source repositories (the hub is parsed from this checkout), with workflow blob hashes verified before parsing. The generated registry includes the three new collectors and the existing hub audit’s missing `search_inventory: false` dispatch default.
- The live Cloudflare `/registry` accepts all 313 measured IDs, including these three tools and the existing unlisted measurement ID. No events or reports were submitted.

## Application publication verified

All three implementations and their instructions were pushed with native Git. GitHub's raw commit objects confirm `911357+jsdyer@users.noreply.github.com` for both author and committer. The separate schedule guards passed, and the Pages workflows completed successful source imports, application/builder tests, Chromium browser checks and production deployments:

| Tool | Published code and instructions | Successful Pages workflow |
| --- | --- | --- |
| SchoolCompass | `77b25cfa846ac3420be77747d9cc24d4a2b3d6eb` | https://github.com/jsdyer/schoolcompass/actions/runs/46276894169 |
| CareHomeAtlas | `1cdc4b148e5143eca0a0662266e1dcfa6b3394a1` | https://github.com/jsdyer/carehomeatlas/actions/runs/46276904384 |
| TradeLicence | `1d1abdfcaf69766de9cef5a2afc520e9a814166e` | https://github.com/jsdyer/tradelicence/actions/runs/46276928073 |

The live tools show working example results: 62 schools for the broad Langley search, 14 care locations for Halifax, and 5,953 licences for the broad Montréal search. Exact-community guide totals are intentionally narrower where the broader text search also matches operators, addresses or similarly named communities. Remote guide/manifest imports report no differences. Setup, refresh and publication instructions are committed in each README; direct publishing with verified noreply identities is required in each AGENTS.md. Public Actions records show the hub's current publication status. The private watchdog's next runtime report still needs to confirm the three new targets; public CI cannot establish the private server's installed permissions.

The live Worker contains earlier manual diagnostic edits in addition to its already-correct registry. Its code hash differs from the old deployment receipt. Automatic approval review rejected a proposed new diagnostic secret binding; no binding or Worker code was changed. Preserve those edits until the owner specifically authorizes reconciliation. This does not prevent the existing live registry accepting the three IDs, but `check_integration.py --deployment` remains blocked by that pre-existing source/receipt drift.
