# Checking downloads and historical comparisons

## What needs review now

Open [Admin → Data integrity](https://coolcode.ca/admin/#integrity). The overview highlights tools that need review, even when a fetch or build passed. Select **All tools** and search by title, field or unit to see what each check covers. A tool can appear in several filters. **Directory only** means that this panel verifies the published listing. It cannot validate an individual live lookup, local input or installed program. Use **Live errors** for request failures and **Tool outcomes** for stale data, failed workflows and retained copies.

The [hourly service monitor](https://github.com/jsdyer/jsdyer.github.io/actions/workflows/service-monitor.yml) writes the integrity section of the existing public collector report, even when no one has Admin open. It uses the existing report branch and permissions. Deploy the main branch with the normal Pages build and run **CoolCode service checks** on main after changing a rule. **Tool outcomes → Check GitHub now** also requests a new observation. The check does not start individual collectors or replace their data. No VPS install or update is involved.

Admin automatically rereads the saved report about every five minutes while visible. Allow **Alert me in this tab** for desktop notifications of new findings while the tab stays unlocked. Locking Admin ends notifications. A closed or suspended tab cannot deliver them. The dashboard also warns when a report is missing, unreadable, more than two hours old or more than five minutes in the future. Scheduling, publication and browser delays apply.

## Automatic checks and download volume

An automatic recovery by the `jsdyer-coolcode-watchdog[bot]` GitHub App uses the same dispatch endpoint as **Check GitHub now**. The observer recognizes the App on this repository and treats its dispatch as a regular hourly run. Previously every such recovery forced a full sweep, even when the last pass was only an hour old. Human dispatches still force a fresh observation. Pushes affecting monitoring still rerun the browser, delivery and source edition checks.

Each hourly observation still tests the service examples, fetches the files required for integrity, and rotates tools through two viewport sizes. A successful HTML check or scripted visitor suite can keep its actual timestamp for up to 24 hours. A failure brings that check forward to four hours. A changed task list runs on the next observation. Source edition comparisons use their existing six-hour or one-hour retry intervals. The workflow reports missing or failed samples as before. No server-side watchdog update is needed.

The metadata, delivery and link checks request gzip compression. Metadata and sitemap checks still require a complete response, validate any declared length against the transferred body, and enforce size limits before and after decompression. The checks do not save response bodies across runs. An unchanged date or HTTP validator alone cannot establish that the contents passed the current integrity checks.

In the **CoolCode service checks** Actions summary, look for **CoolCode metadata downloads**. The [collector report](https://raw.githubusercontent.com/jsdyer/jsdyer.github.io/collector-outcomes-log/collector-outcomes.json) and its recent `history` entries include `read_transfer`. Compare `body_bytes` with `decoded_bytes` across the same `files` successfully fetched and parsed from CoolCode in the workflow and integrity passes. A response shared by both is counted once. This excludes HTTP headers, failed or redirected reads, third-party sources, browser tests, HTML and other jobs. Cloudflare's sampled totals cover different traffic. Older entries without this field have no measurement.

## What is checked

- Compare each tool ID, destination, repository, access type and title with the deployed directory. A deployment in progress can temporarily show a mismatch.
- Read each configured public file, using any fresh response from this same workflow. Previous HTTP cache entries do not count. A time limit or unreadable response leaves a check unavailable. There is no automatic rollback.
- Read dates and counts from the catalogue definitions. Check selected import summaries and records in `scripts/import_checks.py`, `scripts/history_imports.py`, `scripts/large_imports.py` and `scripts/data_integrity.py`. Examples include duplicate IDs, missing regions, counts by file, contract history arithmetic and the Border Pulse report hash. Fixed editions without trustworthy capture dates have separate tests in `scripts/static_checks.py`. For a new edition, review and update its documented inventory and tests together.
- Compare against the last passing observation of that field. The initial comparison uses the existing catalogue reading where available. A suspicious reading stays out of the baseline. The first flagged time and number of consecutive checks apply to that measurement even if the error changes. Up to 60 later successful readings of previously flagged measurements appear under **Recently cleared flags**. Directory differences and definition changes are separate.
- The Community Directory’s [Doctor Compass guide](https://coolcode.ca/directory/doctorcompass/) keeps its review date and region count in [config.json](https://coolcode.ca/directory/doctorcompass/config.json). The hourly report reads it through `SECTION_PROBES` in `scripts/integrity_monitor.py`. It checks all 13 distinct jurisdictions and the presence of care and registration resources. Moving the unchanged guide preserved its earlier baseline. After a guide revision, confirm the published review date, region count and checks in Admin.
- The [Meadow Trove listing](https://coolcode.ca/directory/#meadow-trove) links to two daily imports. [Recreation prices](https://coolcode.ca/recreationatlas/prices/) checks six table totals, source URLs, dates and latest editions against the archive index. The ice history file spans multiple fee years. Keep proposed rates distinct and do not treat a snapshot date as the date a rate took effect. [Vendor booth fees](https://coolcode.ca/marketweekend/vendor-fees/) checks the event categories and compares the current rows, dates, province count and fingerprint with the published status. Historical examples supplied separately stay outside the observed editions. The download date can advance while the operator check dates stay the same. After a source change, review the affected collector and its rule in `scripts/community_imports.py` together.
- Tool ID, source URL, selectors, date precision and count definition identify a series. Renaming a label or reordering fields keeps the baseline. If the source changes meaning without changing any of those fields, verify the replacement edition, update the catalogue value and document a new `integrity_revision` on the probe. A removed or redefined measurement is flagged at the transition and never counted as a recovery.

To verify a release, inspect the workflow summary and its report on the `collector-outcomes-log` branch. Check the report time, unexpected scope changes, flagged measurements and coverage counts. The public report includes summary evidence only. Keep raw records, request errors and credentials out of integrity findings. Importers remain responsible for source-level parsing, identity and pre-publication safeguards.

A companion index on CoolCode may get one more download after a timeout, connection reset or HTTP 502, 503 or 504 if enough time remains. The reading notes a successful second download. Both attempts require the same data checks. An invalid file, access refusal, rate limit or explicit waiting period stops the check. A failed check preserves the previous baseline and known identifiers.

Power Return can publish between the status and index downloads. When two valid edition IDs differ, the monitor requests both files once more if time permits. The second pair must match, be at least as recent as either original edition and pass all outage checks. A successful recheck updates the observed date and count together and records a note. A bad count within one edition still fails immediately.

## Checking the answer a visitor sees

In [Admin → Data integrity](https://coolcode.ca/admin/#integrity), select **Visitor checks** to see the last run, task and separate phone and desktop results. **Needs review** includes a tool if its task fails on either screen. The [second review of popular tools](audits/visitor-paths-2026-12-17.md) explains what we verified manually and what repeats.

The hourly service observer runs the [selected tasks](../scripts/replay_litmus.py) in a fresh browser on GitHub about once a day. It keeps the original run time between checks. A failed page load or timeout gets one immediate retry. A failure or an unavailable browser makes the suite due again after four hours. A manual **CoolCode service checks** run requests a fresh observation. The VPS watchdog and data collection schedules are unchanged.

The [six checks for new tools and connected labels](audits/plan-repair-and-explore-2026-12-18.md) follow a highway project, reverse a repair decision, carry two energy ratings into a quote, match a vintage video cable, plan a photograph and compare a ghost story with historical evidence.

The [Well Layers checks](audits/well-layers-2026-12-18.md) compare two Alberta reports at 5 m and 10 m, check the regional median and reopen a comparison without sharing the search coordinates.

The [amateur radio checks](audits/radio-2026-12-18.md) cover the 20 m allocation boundary, VE7SAR playback, a UTC logbook entry during the October storm and the predicted Doppler shifts during an ISS pass over Surrey.

The [field tool checks](audits/field-tools-2026-12-18.md) test a gap in two glacier records, a Langley survey marker, a Vancouver clock download and the UTC date of a Manitoba sky example.

The [five interactive tool checks](audits/interactive-tools-2026-12-18.md) cover archival comparisons, a loaded voltage divider, a water park visit, a printable puzzle and a change in credit card costs after the first year.

The [six everyday tool checks](audits/everyday-tools-2026-12-18.md) cover tape playback, a missed fee waiver, a 13-inning game, instant film costs, a sports subscription and public observatory access.

The [four experiments](audits/four-experiments-2026-12-18.md) compare two rain barrels, two stellar velocities, a drifting buoy’s path and displacement, and two arcade cabinets.

The [four comparisons](audits/four-comparisons-2026-12-18.md) test a week in 1995, measured power and job times, two Canadian drive-ins and the last cent a fictional budget can cover.

The [December 18 review](audits/road-and-records-2026-12-18.md) adds the DriveBC annual comparison, municipal request exports, a project shortlist, a provincial CPI round trip and a tide challenge. It also records checks on the coverage of four child-care directories, three port sources, bus observations and two spectrum editions.

The [Camp Calendar review](audits/camp-calendar-2026-12-18.md) reconciles the Nova Scotia export against the grouped results and follows the booking example through to a park guide and back.

The [calendar and hardware checks](audits/calendar-and-hardware.md) use local examples. They verify the calendar file handoff, a clock with a known rate and both weather display downloads. The checks read downloaded files without executing any downloaded code.

- **Passed on retry** means the first attempt failed to load or timed out. Check for a slow file or host if it repeats.
- **Unexpected result** means the expected interaction or assertion failed. Repeat it at the same width, then check the source, published data, wording and destination before updating the test.
- **Browser unavailable**, an incomplete report or an overdue sample means the browser evidence is uncertain. Review the service run. A browser outage alone does not implicate every tool.
- The report stores the task description, result codes and check time. The browser starts signed out, uses public CoolCode GET requests and blocks outside origins, websocket connections and submissions. It does not test third-party services, private accounts, every device or every route.

To repeat one task, install the versions in `tests/browser-requirements.txt` and the Playwright Chromium browser. Use `python scripts/replay_litmus.py --tool priceatlas --width 360` or repeat at 1280. Use `--report results.json` without a width to check both sizes. Add a focused case to `CASES` when a user-visible problem could recur. Keep the description short and use stable historical dates or relative checks. Avoid assertions tied to a moving current count.

## When an everyday task exposes a missing dataset

Reproduce the task on the published tool and keep a focused regression test with the fix. Rerun the [browser cases](audits/litmus-2026-12-17.md) after related changes. Add an hourly rule where a fresh publication could silently lose the same coverage.

- Langley Changes checks the West Kelowna permit archive alongside its summary. A file can have several features and some features lack an identifier. Check the grouped row counts, the unidentified count and each file's last status against the archive. Retain fingerprints of earlier transitions so an equal-size replacement cannot silently rewrite history.
- Price Atlas checks the average and median wage series for Canada and each province separately from grocery prices. A series from the wrong province can have the right number of months. GroceryPulse baskets must account for 50 items and the Vynn index must have unique publication dates. Each feed has its own reading. Setting `review` to true in a probe's `notice_if` keeps a failed refresh in **Needs review** until that feed recovers. Ordinary informational notices remain visible without creating incidents.
- Spectrum Atlas requires all seven source families and a distinct file entry for each of 13 regions per source. The manifest must balance mapped, omitted and source records. The hourly check requires positive counts for fixed and terrestrial records in every region, while specialised datasets can include empty regions. These checks read the manifest without downloading 91 map files.
- Spectrum Explorer checks its six additional authorisation reports against the band counts and each matching Atlas edition. The terrestrial comparison remains separate. At 600 kHz and 100 MHz the corresponding allocation bands must include broadcasting records. This does not imply a station transmits at either exact frequency.
- Recall Radar reports extra US headlines separately from recalls and warnings in the bulk files. An existing row with a new link still counts once. A later notice date must be supported by a dated addition. The four counts must sum to the published total.
- Breach Ledger checks two figures from the CybersecurityNews.ca breach tracker against its CSV import. The total counts published records. The second figure counts records without an estimate of how many people were affected. Admin compares both with the searchable file, verifies the record fingerprint, identifiers and dates, and flags a retained or unavailable Privacy Commissioner news feed separately. A browser task finds PowerSchool, compares the Toronto and Cape Breton notices, then checks the offline backup and payment sections of the protection checklist.

After deploying either collector, verify its current public file. Run the service checks on main, then inspect the resulting Admin readings and their timestamps. Keep the last accepted baseline until the totals agree.

## Past observations

Open [Admin → Update log](https://coolcode.ca/admin/#activity), select **Catalogue refresh journal** and choose **Data changes to review**. Select a tool to see its earlier and later readings. The [catalogue refresh workflow](https://github.com/jsdyer/jsdyer.github.io/actions/workflows/catalogue-freshness.yml) runs four times a day. Its step summary and GitHub annotations highlight new review items. The journal retains 120 runs and rechecks the saved differences when it receives a new run. A flag describes a past observation, even if a later refresh recovered.

A configured count that disappears, becomes negative or changes type makes that check unavailable. The catalogue keeps the prior date and count together. It also checks the published import totals for Spectrum Explorer, Spectrum Atlas, Surplus Crown and Government Dataset Explorer. Where both maps report the same ISED edition, the terrestrial file hash, record count, transmitter count, receive-only rows, exclusions and repair totals must agree. Different editions can coexist during a release. The four checks use files the journal already reads.

An earlier date at the same precision, a positive count falling to zero, or a loss of at least 20% from at least ten records prompts review. Routine swings in buses on the road and current outages are excluded from the percentage rule. An empty bus feed still prompts review. Zero active outages can be normal. These thresholds are for triage. Small losses and same-size substitutions can escape a count check. The journal observes released metadata and cannot stop or undo a separate tool's publication. Check **Tool outcomes** for failed collectors or sources retained at different dates.

### Large downloads and historical records

Choose **Import checks** in the Show filter. Search for a tool or a check such as “grant sources”, then expand a reading to see what was checked and open the file.

The hourly report reconciles fields within published files. Select **With import checks** for the current total. **Without import checks** counts tools with at least one monitored reading but no deeper rule. **Of those, scheduled** narrows that group to tools with workflows in the same report. The subset is already part of the total. A directory-only entry is a separate category. A local calculator or a live lookup may have no saved import.

**Some files checked** lists tools with deeper rules covering only part of their monitored files. Multiple readings of the same file count once. A covered file has at least one rule. This does not guarantee that all its rows or the underlying supplier files have been independently verified.

The catalogue reader and hourly report reject partial HTTP responses, conflicting transfer lengths, duplicate JSON keys and non-finite numbers. A failed read cannot replace an accepted comparison value. Rules in `scripts/import_checks.py` inspect the files the monitor already reads. When a status file has too little information, `scripts/index_checks.py` pairs it with a reviewed file on CoolCode. Admin links both. The reader uses a fixed list of addresses and downloads a related file once per run, even if multiple readings need it. An unavailable file or a disagreement leaves the previous accepted comparison in place.

- Licence Streets verifies Vancouver’s source order, street file assignments and annual counts. Harvest Compare checks Canadian and global crop IDs within their own source. Expense Receipt checks disclosure resources and annual counts. A drop in previously accepted years, crop IDs, immigration round numbers or saved CRTC editions prompts review even when the total grows.
- Petition Pulse checks the signature history and the listed regional subtotal. The House may report a higher national figure. Merger Diary reconstructs review identifiers using the original date precision. Award counts in Prize Paths can exceed the number of distinct laureates. Winter Road Calendar checks each season against the reported dates and duration, including records flagged for conflicting dates.
- Winter Road Calendar also compares the latest winter with the GNWT workbook’s year range, release date and archive filename. The tool checks the workbook hash on collection. Admin checks the receipt and still recognizes older PDF editions.
- Order in Council Diary checks the latest four regular Canada Gazette indexes per part separately from extra editions. When an extra links directly to instruments, the extracted links must match the issue’s listed links. Comment deadlines apply only to proposed regulations.
- Transit Receipt checks the oldest timetable date across agencies, city check times and the counts of successive vehicle filtering steps. For the Uppsala and Stockholm one-hour samples, weekday and weekend service vary. Validate both feed times, the forecast hour, the matched totals and displayed rows. Check the Uppsala delays and cancellation counts and the Stockholm 100-row display limit. An empty sample still needs review. The number of reports is not a count of arrivals. Weather Archive checks station and month coverage and recalculates forecast validity times from run time and lead hours.
- Related files and selected comparisons provide evidence for the checks listed in Admin. A successful reading cannot certify every upstream value. To investigate a warning, compare the published source edition and original export before replacing records. A rejected comparison in Admin does not roll back an independent tool’s Pages deployment.

- For Orbital Census, Charge Gaps, Status Ledger, Filing Delta, Malware Lineage, Launch Ledger and the Canadian Road Pulse archives, the monitor keeps the time and a short fingerprint of each accepted capture reference. The oldest records can leave a rolling window. A missing or changed capture inside the overlapping dates flags the archive. The report retains the last accepted references until the reading passes again. A complete rollover leaves no common dates to compare.
- Canada Board recalculates annual inflation from matching calendar months. Fuel Window and Wage Window check vector identities. Town Heritage reconciles collection membership while allowing the same record to belong to different searches. Notice Garage checks the make and filename for each campaign list.
- ATIP Decisions distinguishes the source listing total from distinct published decision IDs. Repeated listings across pages can explain the difference. An item with a missing report link can still have a valid ID. Strike Watch flags a changed or inaccessible direct source for review. These flags say nothing about whether a strike will happen.
- The metadata and import checks run in GitHub Actions. Review the current release in Admin and the service monitor run after a change. Use **Check GitHub now** in **Tool outcomes** to refresh all readings. These checks require no local keys or VPS installation.

- The Bike Counts rules compare hourly subtotals with the trip archive. Charity Flows and Sunshine Ledger check their reporting periods and component counts. Export Neighbours keeps suppressed cells distinct from observed trade and checks the territorial change in 1999. Housing Pulse requires all contributing months for annual averages.
- Transit Receipt compares Winnipeg’s monthly totals with two breakdowns, by day type and by timing category. GridPulse reconciles the regional and national series for each month. A correct grand total can still conceal a misplaced month.
- Device Ledger verifies every lookup file in its own collector. Admin requires a receipt for all 256 files. It reconciles downloaded, blank, unmatched, repeated and unique associations separately for active and archived identifiers. The licence and its identifier can have different statuses.
- Data Drawer records the first and last period, number of periods, row count and last successful check for each collection ID. A newly blank historical reading can indicate a publisher withdrawal or an import error. Compare the two editions at the same period and series ID. A lost collection, shorter history or older check triggers review even when the total grows. A failed or partial run keeps the last accepted comparison. Investigate the named collections in the status file, then check their indexes and versioned files. The full checksum verification runs in Data Drawer before publication.

To review a deliberate change in coverage, confirm the old and new definitions against the source. If they differ, document the break and increment the affected probe’s `integrity_revision`. A changed definition starts a fresh baseline and appears in the report. Keep the existing definition for a temporary outage.

### Six examples of source checks

The hourly monitor reads published files. Keep these checks separate from the more detailed comparisons inside each tool.

| Tool | What Admin can detect | Where to investigate |
| --- | --- | --- |
| Data Drawer | Invalid collection periods, record totals and inconsistent refresh dates | Check the individual collection and the chart file against the index. |
| Care Compass | Inconsistent regional totals, retained source dates or Ontario phone status | Check the affected province and the date on each vacancy report. A successful fetch cannot confirm space today. |
| Business Bench | Disagreement between the Canada industry count and the regional breakdown | Compare matching NAICS and area codes across ISED files. |
| Import Trail | Missing trade years or product totals that disagree with the year lists | Reconcile each workbook separately. A firm may be listed in several countries. |
| Rail Crossings | Inventory year, date order, provincial filenames or mapped totals disagree | Compare the edition with the CSV filename. A later check of the same URL and checksum keeps the original retrieval date. A check before retrieval still needs review. |
| IRCC Processing Time History | Program totals that disagree with published durations plus unavailable responses | Check country and program together. Preserve an explicit unavailable response separately from a missing row. |
| Canadian Grocery Price Comparison | Repeated vectors, inconsistent months or observations that disagree with geographic coverage | Compare each product, area, vector and month in the Statistics Canada table, including withheld observations. |

When Care Compass rejects a short Manitoba list or detects a replacement Saskatchewan registry, the published facility total can stay unchanged. **Data integrity** identifies the reason, the number of listings kept and their last verified date. Check **Tool outcomes** for all retained directories, including network failures. These alerts do not indicate that providers closed.

Earlier summaries without regional or program breakdowns receive the checks supported by their fields.

## Investigating a flag

1. Open the run and find the source, edition and times of the two observations. Compare the same publication period and geography. Check rolling windows, data retention and scope changes before attributing an error.
2. Repeat the import into a temporary folder using the original bytes where available. Check transfer length, ZIP or gzip integrity, expected headers, column widths, pagination, missing regions and the publisher's own totals or independently listed IDs. A second read of the same output cannot prove the publisher supplied everything.
3. Account for every input row. Separate accepted records, explicit exclusions and failures. Count repairs once inside the accepted total. Keep source rows distinct from grouped entities. For example, a transmitter record is a frequency assignment, and several assignments can share one site.
4. For history, compare stable IDs in their proper scope. Test uniqueness, missing keys and reassigned IDs. A download row number can move to another asset. Track additions, absences and revisions separately. Compare only shared source fields. Explain changes to the schema or derived statistics separately. Preserve original snapshots and checksums when rebuilding a comparison.
5. Simulate a missing complete last row, duplicated page, equal-count substitution, reordered records, changed field and older edition. Valid reordered input should preserve the result. A failed refresh must leave the last good publication and date intact. Keep the tests in the importing tool and run them on future changes.
6. After release, open the actual page and a downloadable result. Verify an example by stable ID and compare the published checks against the staged totals. Follow up on missing source areas even when the workflow succeeded.

## When the source and the download disagree

- ATIP Decision Lens checks IDs in both listing directions and consults the official final reports index for exact links when pagination repeats a result. Inspect prior IDs and the replacement records even when the headline total matches. An incomplete new edition is blocked before publication, so check Tool outcomes for failed runs too.
- Care Compass retains the previous Manitoba list if the finder falls below its publication threshold. The missing count uses the intersection of open facility IDs with the previous list. It cannot establish closures. Harbour Now uses Port Window’s cruise schedule, so a failed port check can appear under both tools.
- The scheduled monitor compares public summaries to reviewed related files using the same bounded collection window. Examples include the title positions in Headline Vault, Dawn Chorus audio IDs and content hash, Radar Scope’s hourly values, and Flight Weather’s cumulative counts in its airport picker. Domain Sales combines complementary periods for normalized keys before reconciling retail and wholesale sales.
- Contaminated Places checks the full inventory at build time. Admin compares the two edition hashes and independently totals the compact regional, mapping and fiscal-year breakdowns. Signal Walk runs the parser on synthetic CSVs in its project tests. Admin compares that public summary to the declared formats. Personal recordings never enter Admin.
- In Admin, **Partial import checks** includes tools with two independent imports sharing a single file when just one is checked. Coverage describes the published fields named in each rule. A passing check cannot prove that the original provider returned every record or that all its values are correct.

## Maintaining the checks

The catalogue uses the existing count and date definitions in data/tools.json. Keep a count's unit, source and meaning stable. Record changes of scope in the tool README and review historical comparisons across that boundary. New checks of public import summaries go in scripts/data_integrity.py with fixtures in tests/test_integrity.py. Keep source-specific release conditions in the individual importers. Avoid uploading raw records or contact details to the central journal.

Run `python3 -m unittest discover -s tests` and `node --test tests/admin-activity.test.mjs`. To exercise the live checks without writing the catalogue, run the following from the repository root.

```sh
work=$(mktemp -d)
cp data/tools.json "$work/tools.json"
GITHUB_STEP_SUMMARY="$work/summary.md" python3 scripts/refresh_dates.py --catalogue "$work/tools.json" --strict
cat "$work/summary.md"
```

## Rechecking the three December 19 examples

- Meal Receipt uses the existing Price Atlas collector. Check the current source in Price Atlas and separately check the fixed fallback against the Statistics Canada CSV before changing `MEAL_BACKUP`. In the October 2026 Canadian example, increasing the vegetable stock from 149.99 to 150 grams removes one bag from the six-bowl bill. The food used stays at $11.94.
- Card Chronicle uses a dated MTGJSON release. Compare set codes, sizes, types and release dates with the corresponding SetList file and review future releases before changing `CARD_EDITION`. The Arabian Nights example distinguishes 78 base cards from 92 total.
- The two fixed-file checks in `scripts/verification_imports.py` use `fingerprint(json.load(...))` on the reviewed JSON. The monitor flags changed fields even when record counts stay the same. The Price Atlas source can advance independently of the backup.
- Brick Timeline runs locally. Check the 2007 and 2017 examples against the linked instruction pages. The browser task then loads two synthetic CSV rows, checks the new piece difference and restores the examples. It never needs a visitor’s file.

## Verification map and incident history

Open [Admin → Verification map](https://coolcode.ca/admin/#verification). Search for a tool, publisher or finding such as Curaçao. The selected tool has a bookmarkable address like [Gambling Regulator Watch](https://coolcode.ca/admin/?tool=gamblingregulatorwatch#verification). Each stage opens its evidence. Filter the queue by issue type or age, including checks unresolved for at least 24 hours, 72 hours or seven days. An observation counts a saved reading of an issue. Rechecking a workflow result can observe the same failed run several times. Cached edition, page and visitor samples retain their original times.

- **Publisher** compares named official releases to the dates and periods actually available from CoolCode. Twelve comparisons initially cover nine tools. The fixed URLs and strict readers in `scripts/source_editions.py` cover the two CGA PDFs, Alberta care archive, SSC incidents and eight StatCan series. The Statistics Canada check uses the active table inventory and its reference periods. If the inventory or a row is unavailable, the checker requests that table’s metadata CSV. Conflicting identity or frequency triggers review. The observer also joins public lookup samples by tool. A newer publisher edition can precede the next scheduled collection. Matching dates cannot detect same-edition revisions. Other publishers need manual review until a comparison is added.
- **Collection** shows every associated workflow, retained regions and individual exceptions. The current job, last actual collection and deploy result can differ. A successful step can still report a retained source. The two Curaçao certificates are independent of the licence and enforcement files. The authority’s dates do not reset when only an individual certificate is checked.
- **Import** shows independent comparison rules at file level. A count without a reconciliation rule has limited coverage. New checks compare the camp equipment subtotals with individual park tables, Alberta materials and Ontario township counts with well manifests, city networks and GPS windows with transit summaries, and Nova Scotia ferry comparison rows with the reviewed release. Recheck the pinned material dictionary and ferry evidence against the source before changing the digests in `scripts/verification_imports.py`. A revised Data Drawer camping archive must be reviewed again before a gap notice replaces an alert. DigitalNZ now uses its published decade groupings.
- **Publication** checks the public listing and applicable published receipts. An overdue receipt is a data issue even after a successful deployment. The directory alone cannot certify a tool deployment. Date-only comparisons do not prove which run produced an edition.
- **Page load** reads up to 128 KiB of HTML and checks the route identity and structure. The observer rejects redirects. It never installs software or runs downloaded code. Unfinished pages go first next time. Interactive tests are separate.
- **Rendering** rotates through the 449 first-party browser tools in batches of up to 24 per observation. A failed page load or timeout gets one retry. A success on that retry is partial evidence. Up to four places in the next batch prioritise interrupted loads and retries. The remaining places go to the oldest or unsampled pages. At 360 and 1280 pixels, Chromium checks visible content, startup exceptions and horizontal overflow. It blocks third-party requests, heavy media, form submissions and service workers. A blocked dependency may need a manual check. Each sample keeps its own time and expires after 30 hours. No screen check verifies a calculation.
- **Visitor task** displays both phone and desktop results and the task. Earlier hand reviews are dated context only. Interrupted browser runs keep completed screens and prioritise missing ones next time. The suite has 75 recurring scenarios. One task cannot verify all jurisdictions or responses.

The existing read-only service monitor saves the map in the same report as Tool outcomes. The new probes run concurrently on GitHub, without changing the VPS runtime, credentials or deployment permissions. Standard edition checks run approximately every six hours, page samples daily, failed pages after four hours and unfinished pages on the next report. A manual observation or a push that triggers the monitor repeats the edition, page and visitor checks and advances the render batch. The edition reader retries transient transport failures once within its time budget. It does not retry a refusal or a rate limit. Use **Check GitHub now** after publication and inspect the resulting timestamp. Existing reports without maps show an explicit gap. A missing report, unknown result or changed check cannot establish recovery. Compare renamed checks manually. Recovery requires a later matching success. For tools with no individual download result, a later successful scheduled or manual run can resolve the workflow error. Collection coverage remains partial. A new dated receipt must be later than the last observation of a failure to resolve it on date evidence alone. The latest 100 cleared findings are kept. GitHub warnings mark new findings and age thresholds.

At rollout, `data/operations/verification-history.json` seeds continuing findings from 384 public outcomes reports. It stores the source commit, first and last observation and counts. The earlier of two dates is not necessarily when the problem began. The seed is valid for the initial 48 hours and only when no map exists. Reproduce the backfill with the fetched report branch history and `python3 scripts/replay_verification.py REVISION`. The saved file is a historical baseline. Do not regenerate it as part of routine checks. New tools enter automatically through the catalogue. Add real source comparisons and visitor scenarios separately.

Test with the normal hub checks, `python3 -m unittest discover -s services/refresh-watchdog` after installing that folder’s requirements, and the browser smoke suite. The Admin preview test uses an isolated fixture. Production reads the shared hourly report with the existing session. No new Worker or VPS installation is required.

### Browser rechecks

The scheduled render batch covers up to 24 pages. Once every eligible page has a sample, up to four retry slots prioritise transport failures and then layout findings at least an hour old. At least 20 slots remain for the normal rotation. Findings keep their original timestamp until a browser returns new evidence. Same Flight's task opens Find a flight from the quiz before checking the three AC186 spellings. To verify a change, run the render and visitor test suites, then inspect the service monitor's new per-tool timestamps.
