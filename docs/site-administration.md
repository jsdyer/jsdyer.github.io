# Site administration

Open [the owner dashboard](https://coolcode.ca/admin/) and enter the owner’s GitHub token once. The collector verifies the owner with GitHub before the dashboard opens. Reports load automatically. By default the token stays in tab memory until you lock the dashboard, reload or leave the page.

The [Visitor API](../services/cloudflare-visitor/README.md#visitor-api-hostnames) now uses `api.coolcode.ca`. Saved sessions use a host-specific cookie. If a previous session used `workers.dev`, sign in again through the owner dashboard. Never copy a cookie between hosts.

On a private computer, tick **Keep me signed in for 30 days** when unlocking. Returning to Admin restores access across reloads, tabs and browser restarts. The 30 days run from sign-in. The browser must keep site data and allow partitioned cookies. A GitHub token that expires or is revoked stops working sooner. Use **Lock admin** to revoke this browser’s session and lock its other open dashboard tabs. If offline, reconnect and finish signing out. Revoke the token on GitHub if you lose the device.

Local storage holds only a preference. A secure, HttpOnly, partitioned cookie holds a random key. D1 holds its digest and the encrypted authorization, authenticated with the expiry time. Each private request checks the GitHub owner ID again. Sign-out deletes the row. Expired rows cannot authenticate and are removed on access or the next saved sign-in. Dashboard operations use fixed destinations and the browser never receives the saved token back.

## Start with the overview

**What needs attention?** shows seven areas on sign-in. Items that need investigation appear first. Expand a row to see its evidence or follow its link to open the full report. Search by name or keyword above the shortcuts, press Enter for the first match or Escape to clear. **All reports** shows the full menu. The traffic strip follows the period and filter in **Stats & reports** and reuses its loaded counts. Tool totals include child sections once. Site pages appear separately. Missing coverage and inconsistent totals are flagged.

The verification map and visitor checks reconcile historical section IDs when tools merge. Unmapped results remain visible as coverage gaps. The GitHub comparison includes child traffic for grouped tools. Shared IP estimates stay at the measured section level. An unavailable feedback inbox leaves the other reports usable. A private inventory 403 does not identify a broken provider key. Check Contents read access on jsdyer/coolcode-admin and lock and reopen Admin after changing credentials. Manual inventory refresh and local import remain available.

**Refresh overview** rereads saved results without starting a workflow, running a test or changing the homepage.

- **API keys** separates access to the private inventory from the results of provider checks.
- **Verification map** links findings to the collection, import, publication and visitor checks for each tool.
- **[Data integrity](https://coolcode.ca/admin/#integrity)** groups discrepancies by tool. **Review data** shows the latest observation, the comparison when different and the first time a problem appeared. Look under **Recently cleared flags** for later successful readings. Select **Alert me in this tab** to enable desktop alerts for new findings during this unlocked session. See [coverage and investigation steps](data-integrity.md).
- **Hourly lookups** tests fixed examples on the site, the Worker and selected external services. A failed example is different from a missing or overdue report. Expand recent changes in Live errors for recoveries.
- **Worker requests** flags failure groups without a later successful response in the selected period. **Inspect log** opens Live errors, including separately retained test records. A test stays visible even when there are no visitor failures.
- **Tool updates** flags failed or overdue collectors. Limited verification means evidence is incomplete. Use **Review updates** to see the latest run beside the publication status. Expand **Run details** or **Dates, counts and evidence** for the supporting records.
- **Visitor reports** counts open submissions in the loaded inbox. **Read inbox** opens the reports in Stats & reports.

The overview counts sections that need review. Each badge keeps the count from its own last report. The Worker badge counts distinct routes with at least one failure lacking a confirmed later success. Hourly failures count sample lookups. The Tool updates badge prioritizes issues beyond a late run. The full review list also includes timing delays with recent data and incomplete verification. Select a count to filter, or search a tool, failed step, region or reported HTTP code. A checked date describes published evidence. It cannot prove that every underlying record changed. Visitor reports count open submissions. Recorded tests stay separate.

An overdue warning describes the age of the saved evidence. It leaves the last count visible even when that count was zero. Hourly samples, integrity checks and tool outcomes come from the same GitHub workflow. Use **Check GitHub now** under Tool outcomes to request a fresh run. When the new inspection arrives in the open panel, the dashboard also reloads the sample and Worker reports. **Refresh overview** only reads saved results. One failed lookup can appear in multiple areas. Unknown or late evidence needs checking even if the last available example passed. The summary uses the same results as the detail panels. Refresh when returning to a long-running tab. The browser only runs regional checks or requests Cloudflare usage when you use those controls.

A build key keeps the dashboard styles and modules together. When the dashboard detects a newer edition, save unfinished work and follow its reload link. On older tabs without this hint, reload the page and sign in again.

The [optional VPS source checks](../services/source-recovery/README.md) can collect selected public evidence independently when GitHub cannot. The existing scheduler keeps its own timer and credentials.

## API keys

Use **Oldest GitHub keys** below **Provider checks** to jump to the inventory ordered by GitHub creation date. A save date records an update and can be much later. Keys without a direct provider test still appear in the inventory. An HTTP 403 reading the inventory describes the dashboard token’s access to the private repository and says nothing about whether those API keys work. A local import stays in the current unlocked tab.

[Open API keys](https://coolcode.ca/admin/#api-keys) to search the private inventory by tool, service or credential name. Choose GitHub, Cloudflare or VPS. The location buttons count all references including unconfirmed ones. The header counts confirmed locations separately. The same name in two repositories counts twice. A provider status applies only to its exact service, scope and name.

- **Private inventory** reads the [daily snapshot](https://github.com/jsdyer/coolcode-admin/blob/main/reports/inventory.json) from main. Automatic loading needs Contents read access to the private admin repository. A saved sign-in uses the original token permissions. The panel shows the HTTP result separately from provider errors. **Refresh overview** keeps a locally loaded snapshot in the tab. **Refresh inventory** tries GitHub again. Select **Provider unavailable** to isolate upstream failures. HTTP 5xx alone does not establish a credential problem. This also works with a saved session. If the token lacks access, open **Access and coverage** and load a downloaded inventory.json locally. Closing the session clears the inventory. Never load a file containing credentials.
- **Cloudflare** groups Workers and Pages. Each Pages project lists production and preview bindings separately. **With provider checks** includes production lookups tested by the private daily workflow. After changing a Pages secret, redeploy the affected environment, run [Credential watch](https://github.com/jsdyer/coolcode-admin/actions/workflows/credential-watch.yml) and choose **Refresh inventory**. Preview requires its own verification.
- **Needs attention** shows checks requiring follow-up, provider dates, pending reviews and unconfirmed locations. The names check date records the last reconciliation. The daily renewal check recalculates deadlines and flags service evidence. A report over 48 hours old needs investigation. After changing credentials, update the private register and compare the next report with the settings.
- **Inventory only** means the binding has no matching provider check. A VPS health observation describes configuration or feed freshness. A provider shutdown is a service deadline and can require a migration even with valid credentials. A quiet feed does not establish an authentication failure. **Review by** is a reminder to verify the issuer’s policy. Expirations, bounds, estimates, advisory windows and scheduled regenerations are labelled separately in the [private report](https://github.com/jsdyer/coolcode-admin/blob/main/reports/latest.md).
- **Provider checks** reads saved results or public receipts. Reading receipts uses no provider quota. A credential pair authenticating a single request is grouped here. Run the listed collector after replacing a GitHub secret, then check its published receipt. NSW FuelCheck checks two fields together. Transit Receipt checks four forecast products separately. Portland arrivals and Helsinki departures are due within four hours. Runs less than 45 minutes apart can reuse a check. The dashboard keeps the original time and still reports access errors. The Stockholm timetable and trip updates each use their own GTFS Sweden 3 key and a 42-hour check window. A failed product remains flagged even when the other three pass. The separate Uppsala check uses GTFS Regional keys, and the historical Gotland sample uses KoDa. Older data may still be available during a failure.

### Bank of Thailand, IATI and Solar System OpenData

Each row uses a separate GitHub Actions repository secret. Choose **Secret settings** in the API keys panel to update the affected repository. Save only the token or subscription key. The collector supplies the authentication headers.

| Repository | Actions secret | Required product | Check overdue after |
|---|---|---|---|
| [bankrates](https://github.com/jsdyer/bankrates/actions/workflows/pages.yml) | `BOT_RATES_TOKEN` | Bank of Thailand Interest Rates Plan | 96 hours |
| [bankrates](https://github.com/jsdyer/bankrates/actions/workflows/pages.yml) | `BCCH_API_TOKEN` | Banco Central de Chile BDE API Key Token | 96 hours |
| [bankrates](https://github.com/jsdyer/bankrates/actions/workflows/pages.yml) | `TCMB_EVDS_API_KEY` | Türkiye EVDS3 API key | 96 hours |
| [fxreceipt](https://github.com/jsdyer/fxreceipt/actions/workflows/pages.yml) | `BOT_FX_TOKEN` | Bank of Thailand Exchange Rates Plan | 42 hours |
| [aidatlas](https://github.com/jsdyer/aidatlas/actions/workflows/pages.yml) | `IATI_API_KEY` | IATI Datastore subscription | 192 hours |
| [sciencearcade](https://github.com/jsdyer/sciencearcade/actions/workflows/pages.yml) | `SOLAR_SYSTEM_API_KEY` | Solar System OpenData | 216 hours |

After a change, choose **Collector runs**, run the workflow on main and wait for publication. Use **Status file** to verify the new check timestamp and result. The windows above measure time since a provider check. The source edition and any credential expiry can have different dates. A failed check stays visible until a newer successful check for that product arrives.

### Hourly transit forecasts

Portland and Helsinki each sample the next hour. The number of matched trips varies with the timetable. Admin checks the city, time window and published rows against that sample's total, up to the 100-row display limit. A smaller positive count alone is expected. Missing counts, a fall to zero and dates going backwards still trigger review. A quiet hour or a failed check can leave an older sample in place. Check its timestamp and the separate provider status before interpreting it.

### Vehicle position reports

[Transit Receipt](https://github.com/jsdyer/transitreceipt/actions/workflows/pages.yml) checks six feeds hourly. The [position report comparison](https://coolcode.ca/transitreceipt/signals/) and the API keys panel show failed checks separately from earlier samples. Four hours without a fresh result triggers a warning.

| GitHub Actions secret | Source | What to verify |
|---|---|---|
| `SPTRANS_API_TOKEN` | SPTrans Olho Vivo | The raw application token for the HTTPS login |
| `MONTEVIDEO_TRANSPORT_CLIENT_ID` and `MONTEVIDEO_TRANSPORT_CLIENT_SECRET` | Montevideo Transporte Público | Use the two fields from the transport application in Transit Receipt. The pair shares one status. |
| `AT_NZ_API_KEY` | Auckland Transport | One active Realtime subscription key |
| `GOLEMIO_API_TOKEN` | Prague PID | The raw Golemio token. This endpoint also supports public reads, so a good response alone cannot verify token validity. |
| `WMATA_API_KEY` | Washington Metrobus | One Default key with GTFS Realtime access |
| `TFNSW_API_KEY` | Transport for NSW | Bus vehicle position access. The collector sets the authorization header. |

After replacing a secret, run **Receipts** on main and select only the six position feeds. Confirm each date on the comparison and in [API keys](https://coolcode.ca/admin/#api-keys). Use the provider's portal to confirm product access if a public response is ambiguous.

### BarentsWatch polar lows

[Warning Replay](https://github.com/jsdyer/warningreplay/actions/workflows/pages.yml) uses `BARENTSWATCH_CLIENT_ID` and `BARENTSWATCH_CLIENT_SECRET` from the same general API application. Use the `api` scope. Keep the AIS client separate. Both fields must succeed in the same request. The [polar low check](https://coolcode.ca/warningreplay/data/polar.json) becomes overdue after five hours. A successful response with zero alerts is valid. Check the time and status before interpreting a saved result.

### Montevideo lifeguard stations

Use the Playas application pair `MONTEVIDEO_BEACHES_CLIENT_ID` and `MONTEVIDEO_BEACHES_CLIENT_SECRET` in Beach Sheet. Run [Montevideo beach flags](https://github.com/jsdyer/beachsheet/actions/workflows/montevideo.yml) after a change. Both names must report success on the same check. The daily check becomes overdue after 42 hours. The [published status](https://coolcode.ca/beachsheet/montevideo/status.json) separates the latest attempt from the last verified snapshot. Flag validity is independent of collection time. The weekly Canadian sampling workflow has its own checks.

### Station departures and Swiss trip updates

The [departure comparison](https://coolcode.ca/transitreceipt/boards/) checks Paris PRIM and Gothenburg hourly. Keep `IDFM_PRIM_API_KEY` (dynamic API) and `TRAFIKLAB_REALTIME_API_KEY` (Realtime APIs product) in Transit Receipt. Select the departure check on main to retest. A failure preserves each earlier sample with its original time. Both checks become overdue after four hours.

The [Swiss feed check](https://coolcode.ca/transitreceipt/swiss/) uses `SWISS_GTFS_RT_TOKEN` on the mobility Worker. Store the raw trip update token. A fresh lookup or the six-hour probe updates its health. Cache hits do not validate a new credential. The check becomes overdue after 14 hours.

### Repair guides, air quality, open data and research

| Repository | Actions secret | Check overdue after | What to verify |
|---|---|---|---|
| [repairreceipt](https://github.com/jsdyer/repairreceipt/actions/workflows/pages.yml) | `IFIXIT_API_KEY` | 42 hours | Check appliance links using the iFixit API. Public reads may still succeed anonymously before 1 January 2027. Only the check results are saved. |
| [airpair](https://github.com/jsdyer/airpair/actions/workflows/pages.yml) | `AIRNOW_API_KEY` | 42 hours | Washington coverage and a sample AirNow request. Taiwan MOENV has a separate check in the same status file. |
| [datasetexplorer](https://github.com/jsdyer/datasetexplorer/actions/workflows/pages.yml) | `DATA_GOV_SG_API_KEY` | 42 hours | The selected Singapore records must validate. Anonymous access is also possible. Check the tier and expiry in the [provider dashboard](https://guide.data.gov.sg/developer-guide/api-overview/deleting-and-expiring-api-keys). |
| [researchledger](https://github.com/jsdyer/researchledger/actions/workflows/pages.yml) | `CINII_APP_ID` | 216 hours | Check the two CiNii Research title queries independently of the existing research sources. |

Use the raw provider value in the named repository. A pass records a successful request and response validation. It does not establish the expiry date. A missing or rejected credential, a quota response, a provider outage and an unexpected payload have separate messages. Dates on retained results can be older than the most recent check.

## Homepage and polls

Open [Homepage & polls](https://coolcode.ca/admin/#homepage) after signing in. The existing owner check authorizes these controls, including when the GitHub token has read-only repository access. Changes are saved in the visitor service. The homepage and V1 share a [public snapshot](../services/reporting-vps/OPERATIONS.md#homepage-poll) for up to five minutes, or up to 30 minutes if refresh fails. **Refresh results** requests live data directly. No Git commit, deployment or VPS change is needed for each edit. The separate four-card lineup still uses GitHub.

- **Current poll** shows online votes, responses entered by hand and the combined distribution. Use **Refresh results and settings** for the latest counts. Expand **Results to copy** for a plain-text summary of the saved totals.
- **Save hand-entered counts** records responses you collected elsewhere. Enter cumulative totals for each answer. For example, change 3 to 5 after two more responses. Set a field to zero to correct a mistaken count. Online votes are counted independently.
- **Start a new poll** takes a question and 2 to 8 answers, one per line. Publishing closes the previous question and starts a fresh count. **Close voting** ends a poll without starting another. **Past polls** keeps the dates, question, answers and results. You can correct hand-entered counts there too.
- **Announcement and pinned links** publishes a plain-text message and up to three links in display order. Use CoolCode paths or HTTPS links to CoolCode or FunApps. Clear the message or both fields of a link and publish to remove it.

If another tab saves first, copy any drafts before refreshing. If a save times out, check the current state before repeating it. Locking the dashboard discards unsaved edits.

## Main homepage

Open [Main homepage](https://coolcode.ca/admin/#main-home) with the same owner sign-in used for polls. Choose the opening interactive visual, up to four visual shortcuts and up to four browser tools. The numbered positions set display order. Blank positions are skipped. Leave an entire group blank to hide it. Open the links beside your choices to inspect the destinations.

**Publish homepage settings** saves the selections in the visitor service. Allow five minutes for the shared snapshot to refresh, then reload [the homepage](https://coolcode.ca/) to see them. No GitHub write permission or site build is needed. Direct exhibit links still open the requested visual. **Load original defaults** prepares the initial selections as a draft. Publish to apply them. **Reload saved homepage settings** discards only the homepage draft after confirmation. Shared announcements, links, polls and V1 cards have separate controls.

## V1 homepage and traffic

Open [V1 featured tools](https://coolcode.ca/admin/#featured) to set four featured tools in display order on the [original homepage](https://coolcode.ca/v1/). Fixed mode always serves lineup A. A/B mode splits new browser tabs approximately evenly between A and B and keeps a tab’s choice for the experiment. Visitors with disabled JavaScript see the server-rendered A lineup. An active-lineup change in the dashboard generates a new experiment identifier.

A read-only token covers statistics and the issue inbox. To publish V1 lineups from the same session, sign in with a fine-grained token limited to this repository with Contents read/write. To use **Check GitHub now**, that same admin token also needs **Actions: read and write** with `jsdyer/jsdyer.github.io` included in its repository access. This is separate from the Linux watchdog’s GitHub App. The collector receives that token for owner verification, and the dashboard sends it to GitHub (through the collector for saved sessions) to read saved tool outcomes on sign-in, publish edits or explicitly request a check. The dashboard checks for overlapping changes. You can also copy the configuration into GitHub’s editor. A commit triggers the existing Pages build. If the branch uses required reviews, use the GitHub editor to open a pull request. Manual edits to data/featured.json should give a changed test a fresh experiment ID.

The statistics panel distinguishes tool page opens, featured-card impressions and clicks, and Google organic clicks. Reloads can add a pageview. They never add a filtered open. A card impression is counted when it enters the viewport and a click is counted once per card per page load. Browsers that disable JavaScript, opt out, or block the counter can be absent from these totals. The shared measurement bridge uses the tool ID, reduced source, navigation category and an optional automation flag. It sends a separate first interaction signal on eligible tools. A tool visit can originate anywhere.

Visitors can use Report an issue inside a tool even when that tool’s JavaScript has failed. The reporting page labels the available submission method and which reports are public. Avoid requesting credentials, files or precise locations. The admin page itself is excluded from the sitemap and marked noindex. Write permission and private data access are enforced by the services receiving the requests.

In **Stats & reports**, the reporting period starts at seven days. Choose today or a longer daily range up to 365 days. All include the current UTC day so far. Three months follows calendar lengths, so the displayed dates can differ from 90 days. Daily history is preserved.

Choose the last **1, 2, 4, 8, 12, 24 or 48 hours** for a rolling report. For another length, choose **Custom hours or days**, enter a whole number and select **Apply and refresh**. Hours can range from 1 to 48 and end at the last completed UTC minute. Days can range from 1 to 365 and include today so far. Refresh to advance the window.

Expand the pageview trend to see five-minute intervals for one or two hours, fifteen-minute intervals through twelve hours and hourly counts for longer rolling windows. Each interval starts at the time shown. A dash marks time before the first available count. For partial windows, the caption shows how much time is covered and the notice gives the first available minute and when the window fills. **Show today (UTC)** includes any earlier counts since midnight. Older daily totals cannot be split into hours.

### Read the traffic report

The links at the top of **Stats & reports** open [Referrers](https://coolcode.ca/admin/#referrers), [Country map](https://coolcode.ca/admin/#country-map), [Networks](https://coolcode.ca/admin/#networks), [User agents](https://coolcode.ca/admin/#user-agents), [Incident archive](https://coolcode.ca/admin/#incidents), [Tool rankings](https://coolcode.ca/admin/#tool-rankings), [Spikes](https://coolcode.ca/admin/#spikes) and [What we keep](https://coolcode.ca/admin/#counting). **Overview** returns to the combined report. Links also work after signing in. Data Drawer links to these reports.

In [Overview](https://coolcode.ca/admin/#statistics), **Traffic at a glance** puts five measures side by side. Read the UTC times above them. The comparison uses the period both sources can cover, ending just before the displayed end time. Cloudflare can lag behind the browser counter or supply only complete hours. If the common period is shorter, the filtered charts below still use the full selection. A dash means no comparable HTTP reading, and ≈ marks a sampled count. The traffic filter changes the report below the comparison.

| Measure | What counts |
| --- | --- |
| HTTP requests | Requests reaching Cloudflare, including HTML, images, data files and errors. A single page may make many requests. |
| All recorded views | All accepted browser pageview reports, including detected automation, refreshes and older views from before screening. |
| Filtered pageviews | Screened reports with no detected automation. Includes refreshes and unknown navigation. Choose **Exclude detected automation** to explore these. |
| Filtered opens | Filtered pageviews with a reported navigation or back/forward load. The homepage applies additional burst and crawl checks to these eligible opens. |
| First interactions | The first qualifying press on an eligible tool after a filtered open, counted at the time of the press. |

These measures overlap. A crawler can download thousands of files without running the counter script. A browser can reuse cached files. Subtracting pageviews from HTTP requests cannot measure bots. To see what reached Cloudflare, open [HTTP requests](https://coolcode.ca/admin/#edge-requests). To check Worker requests and D1 rows written, open **Infrastructure and history**. Each measures a different kind of activity.

The **Traffic filter** menu also lets you isolate two groups.

- **Automation only** includes every browser report flagged as automated, including flagged refreshes and reports with unknown navigation. Older unscreened views stay out.
- **Refreshes only** includes reloads that passed automation screening. A flagged refresh belongs to **Automation only**. A load with unknown navigation cannot be classified as a refresh.

For example, following a link and refreshing twice can give 3 recorded views, 3 filtered pageviews, 1 filtered open, 0 flagged views and 2 refreshes. This assumes all reports arrived with known navigation and passed screening. The counter saves each accepted pageview once in the original total. Choosing a different filter leaves that history unchanged.

Under [User agents](https://coolcode.ca/admin/#user-agents), **Crawler network checks** compares each declared crawler with its operator’s published ranges. It always covers all recorded claims in the chosen period. The user agent ranking below follows the traffic filter. Download the checks as CSV or open [Incident archive](https://coolcode.ca/admin/#incidents) to compare results by minute. A successful comparison can support a name even without a Cloudflare bot verdict. A failed or unsupported check leaves the original automation classification intact. Expand **How detection changes** to see the current list coverage, fetch times and failures. Known names generally carry across version updates. Check trends in **Other crawler** and official announcements when reviewing the name rules. Some new versioned products ending in Bot, Crawler or Spider go into the general bucket until explicitly supported. Disguised software and clients that skip the counter may remain invisible. Earlier names cannot be recovered from that bucket. See the [source list and refresh procedure](../services/cloudflare-visitor/README.md#crawler-network-checks).

Daily measurements save automatically. Opening Admin has no effect on retention. Ordinary minute totals age out of a rolling 48-hour buffer. Day-level records for views, opens, refreshes, automation, first interactions, first meaningful actions and covered opens remain, with separate country, software, network and referring site totals.

**User agents** shows recognised software names and major versions for the selected dates and traffic filter. Choose **Automation only** to isolate flagged software or **All recorded views** to see it alongside other traffic. Expand the explanation for the distinction between a software declaration, WebDriver control and Cloudflare verification. A program can claim someone else’s name. The counter checks the header in memory and discards the full value.

**Incident archive** keeps the selected minutes permanently, even when the owner is away. The scan runs every 15 minutes with a two-minute delay. A five-minute window qualifies with 10 views on one tool or the combined site pages, 20 views across five or more tools, or 10 recorded visitor API errors. Opening an incident shows all recorded views in that burst, regardless of the live traffic filter. Use the chart to choose a minute, compare software and network totals, or download a private CSV. Bursts may appear both under individual tools and across tools. Records split at UTC hour boundaries after detection. Avoid adding overlapping totals or adding IP estimates across minutes. A shared link can also qualify. Service impact and the identity behind a software label can remain unknown.

New incident records keep first interaction totals by minute when available. The time is the minute the counter receives the first press report. The browser watches the first trusted pointer-down or key-down anywhere on a visible eligible tool page for up to 30 minutes. Pressing Tab, right-clicking and beginning a swipe count. Mouse movement and wheel scrolling alone do not. An open could have happened earlier. Even matching totals cannot identify a person or rule out automation. The archive can recover only measures present in the buffer. Before per-tool screening began, the independent sitewide counts can provide indirect evidence. Before software measurement began, a bot flag can survive without the name. A missing Cloudflare verdict supplies no evidence for or against automation. [Robot Watch](https://coolcode.ca/robotwatch/) preserves delayed summaries of larger bursts and can show publishable software families. The private archive stays outside that feed.

To decide where to work next, start in [Tool rankings](https://coolcode.ca/admin/#tool-rankings) with **Filtered opens**. Select **Rank outside peak**. On a multi-day report, this subtracts each tool’s single busiest UTC day. On an hourly report, it subtracts the busiest five consecutive minutes for that tool, even across chart boundaries. For example, six opens with five in one short burst leave one outside. Three opens spaced an hour apart leave two. A tied peak is removed only once. Today is still in progress. The comparison uses the measured portion of the selection. Missing or inconsistent detail gets a dash and a blank CSV cell.

**Show → Active outside peak** keeps only tools with a positive remainder. Ranking, search and this choice work on the loaded report. They preserve the original totals and share denominator. The CSV follows the displayed selection and order. Compare **Most first interactions**, reach and active minutes too. A shared link can produce a real spike. A reader may leave satisfied without pressing anything. Automated browsers can imitate a press. No column proves human use.

The seven-day report defaults to **Filtered opens** once navigation coverage starts. Before that, a compatible Worker offers **Exclude detected automation**. The choice is shared with the Website panel in Data Drawer for the current signed-in tab. It applies to live pageview trends, page and tool rankings, genre comparisons, reach, country map, network rankings and exported view counts. Original saved milestones and historical totals keep their recorded definitions. Eligible opens have been recorded since December 24, 2026 at 23:05 UTC. There is no timed reset or per-person cooldown. Following a link can count again in the same tab or a new tab. A page restored from the back-forward cache usually sends nothing. Never infer the effect of refreshes from the difference between two lifetime totals with different start dates.

An unavailable breakdown can coexist with a valid view count. Earlier refreshes can lack separate country, network or software counts. When the archive cannot account for all matching refreshes, the corresponding daily breakdown is unavailable. New filters can also have less IP coverage than the original totals. Check the number of covered views before comparing estimates.

For recent missing pages and files, open **HTTP requests**, choose a UTC date and rank hours, tools or crawler names by **404s**. Cloudflare groups proxied 404 responses regardless of JavaScript. Hourly totals and daily groups may be sampled. Requests that bypass Cloudflare and local cache hits are outside this measure.

For a jump, select a reporting period in hours, pick a bar in **Site and tool views** and expand **Investigate a spike**. Compare the interval’s reach with its covered tool views, then review the busiest minutes. The interval combines counter positions before estimating reach so one address active in several minutes counts once. Inspect the selected interval or the whole period. Compare included and excluded loads by network, tool, browser family, minute, navigation or signal. Excluding an ASN here is a local comparison and leaves the saved numbers intact. Network ownership, location and a browser label alone cannot identify a person or bot. Visitor API errors count separately. Older incidents can also include missing pages reported by browsers. New HTTP 404s do not trigger the five-minute incident scanner.

In **Overview**, expand **API errors and archived browser 404s**. The old script reported the category of an eligible top-level missing page that executed JavaScript. Collection ended on December 25, 2026. The two sources overlap that day. Never add these browser reports to HTTP totals. A missing category here says nothing about current HTTP traffic. Use an hourly report for recent visitor API errors or a period in days for saved category totals. The pageview filter leaves these counts unchanged.

The country map and ASN chart each state coverage for the chosen filter. The map stays visible in grey when no country can be named. ASN is the identifying number for a network, such as an internet provider. Small countries with fewer than five qualifying views in the selected part of one UTC date are pooled for that date. Country is kept separate from tool and network. The network chart shows leading ASNs, with Canadian registrations linked where available. [Collection, retention and verification](../services/cloudflare-visitor/README.md#filtered-opens-and-spike-investigation).

The first-interaction column uses the same independent series under **Filtered opens**, **Exclude detected automation** and **All recorded views**. It stays out of the **Automation only** and **Refreshes only** rankings and their CSV files because those loads do not qualify for interaction reports. The overall comparison still shows interactions. A visible tool page can report one trusted tap, mouse press or key press within 30 minutes of a filtered open. The totals use the time of the press. They cannot be matched back to particular views and can exceed opens in a short interval. Selecting this sort changes the order in the table and CSV.

In [Tool rankings](https://coolcode.ca/admin/#tool-rankings), choose **Last 48 hours → Filtered opens → Rank by → Most IPs with a meaningful action**. Hourly periods up to 48 hours, Today and up to seven UTC dates support the estimate. Daily windows include the current partial date. The seven-day counters began separately. Compare the action count with the number of actions covered by the IP estimate. In [Data Drawer → Tool Activity](https://coolcode.ca/admin/#dd-tool-activity) use the 48-hour shortcut, or select a 24-hour, 48-hour or seven-day ranking under Website. These selections also work with the broader view filters. The meaningful action measure always uses eligible filtered opens and stays out of the automation and refresh breakdowns.

For example, if one address opens a tool three times and changes a filter on two of those pages, the report can show three covered opens, two action signals and approximately one address. Actions are counted when they arrive. Opening a page just before the period starts and using it just after can produce a positive estimate even with zero opens in view. The CSV separates all three figures. A measured zero means no qualifying action was observed. A dash can mean that a page used an older counter, the estimate was unavailable or the tool lacked coverage. Previously measured first actions still in the minute buffer are included in the daily totals. There is no way to recover IP counts for dates before the weekly counters started. Earlier taps cannot substitute for actions.

**What survives a change of period**

| Report | Available evidence |
| --- | --- |
| Filtered opens, all views, unflagged views, automation or reloads | Independent daily counts persist. The selector shows up to 365 days. |
| First presses, first meaningful actions and covered opens | Separate daily series. A dash means unknown. A measured zero stays zero. No actions appear under automation or reloads. |
| Unique IPs by tool, views per IP and unique IPs taking a meaningful action | Rolling windows through 48 hours and calendar windows through seven UTC dates. A single counter generation spans all dates in the estimate. |
| Overlap, active minutes and burst review | Minute detail rolls off after 48 hours. The private incident archive keeps selected aggregate bursts. |
| Related questions | Data Drawer → Tool Activity → Related questions counts daily displays and clicks per pair. Clicks and impressions add no pageview. |

For a cautious comparison choose **Filtered opens → Last 48 hours → Compare IPs outside bursts**. Each tool is checked independently for eight or more opens within three minutes from one browser family where the number of first presses is either zero or equal to opens. The alternate ranking recomputes IP estimates outside the matching minutes. From the Dec 30 UTC rollout, the rule also catches a single exception (one first press, or all but one open with a first press) when at least 16 opens span at least four known networks and share one identified browser family within three minutes. Earlier sealed dates retain their original classifications. The rule can catch a shared link or miss slower bots. Action times can fall outside a burst even for pages opened during it. No original total changes. Review is unavailable with truncated minute data.

Use **Refreshes only** to distinguish repeated checks and retry loops from new navigations. Only unflagged reloads appear there. Flagged refreshes stay in **Automation only**.

Read this alongside the time distribution and the [control coverage](../services/cloudflare-visitor/README.md#meaningful-actions-by-tool). Custom interfaces can undercount, readers can find answers without using a control and an automated browser can use a real control. Avoid summing addresses across tools or days and avoid interpreting a ratio to opens as a completion rate.

Choose **Traffic filter → Exclude detected automation** for the pageviews, charts, tool rankings, estimated reach, overlap, genre counts and CSV that remain after screening. The report lists how many loads were screened, excluded or unavailable. It omits earlier loads and gaps. A shared address with both automated and ordinary views can count once in the remaining audience. Screening started on December 24, 2026 at 05:52 UTC. Navigation coverage started separately. A pageview can have no recognised signal even when a script made the request. Use **All recorded views** to return to the original report and inspect the separate comparisons.

**Bot names and tool audience** uses UTC dates. Under **Which bots opened tools?** each classified tool load contributes to one fixed label, such as Googlebot, Bingbot, ChatGPT-User, GPTBot, OAI-SearchBot, or a headless browser. The chart distinguishes software declarations from Cloudflare’s optional verification of bot status. The latter cannot authenticate a specific declared name. Older categories have no recoverable bot label. [OpenAI’s crawler guide](https://developers.openai.com/api/docs/bots) distinguishes user-triggered fetches from automatic searches and other crawling.

Choose **Today** for reach among tool views without recognised automation. Compare the entire covered audience with Canadian connections, selected broadband or mobile networks, and connections meeting both conditions. The groups overlap. They are separate daily totals across all tools. Each of the three narrower groups requires five estimated distinct addresses per UTC date. A total across dates is a lower bound if some dates were withheld. No score is attached to any person. Location and provider type are useful for understanding audience fit and cannot prove human activity.

### Mark your own visits and filter the view

In [My traffic](https://coolcode.ca/admin/#my-traffic), check **Mark this browser as mine** on each device and browser profile you use for testing. The preference follows the browser between networks and remains after locking Admin. Clearing site storage removes it. Reload older tabs once. Global Privacy Control and Do Not Track still take precedence. The earlier browser preference and IP rules now mark traffic for reporting. The earlier opt-out release could omit visits at collection time, which cannot be recovered.

Alternatively, expand **Optional · Mark an exact IP address**. Use **This connection** or enter one public IPv4 or IPv6 address. Choose 24 hours, seven days, 30 days or until removed. The list shows the IP version, dates and current connection matches. Rules can take 30 seconds to propagate. An address can be reassigned or shared. Use the browser setting for travel. Using both marks a visit only once. Removing a rule stops future marking and leaves the earlier counts in place.

In [Tool growth](https://coolcode.ca/admin/#growth) or [Data Drawer → Growth](https://coolcode.ca/admin/#dd-growth) switch on **Hide my traffic**. Both views remember this display preference on the device. The chart and tool comparison show how many opens and first actions remain after suspicious bursts and marked activity. Select **With hidden traffic** in the tool list or expand daily figures to inspect the difference. Clear the checkbox for original totals. The controls do not change the general rankings, source reports, HTTP analytics, Search Console, reach or other counters.

For a retrospective estimate, refresh signed-in Admin on each connection while the corresponding address rule is active and matching counters remain. Only the last seven UTC dates can have coverage. A typed address alone cannot retrieve earlier traffic. We keep the separate estimate after those temporary counters expire. Repeated visits can be estimated more closely while recent minute totals remain. Uncertain repeats stay visible. Shared IPs and collisions can affect the result. A missing check is reported as unchecked. No one is excluded based on their internet provider.

### Tool growth and search referrals

[Tool growth](https://coolcode.ca/admin/#growth) and [Data Drawer → Growth](https://coolcode.ca/admin/#dd-growth) use UTC dates. Switch between tool opens, estimated distinct daily IPs with a meaningful action and tools or sections with a meaningful action. Each measure sets aside suspicious minutes. An action uses the minute of the action, which can differ from the arrival minute. Static pages do not always support an action. Check coverage before comparing dates. Compare the same weekdays once there is enough history. Never add the daily IP estimates to get a weekly audience.

**Growth by tool** compares two consecutive, equal periods of completed UTC dates. Use the automatic comparison or choose 1–365 days per period and the last day of the later period. Choose **How widely did traffic spread?** to see how much came from tools active in both periods, only earlier or only later. Search and sort the breakdown for gains, losses or first meaningful actions. Expand a tool to see daily figures and any merged sections. An action is counted once per eligible load. It is possible to see several actions from one network. Missing days stay missing, incomplete tracking dates cannot supply a period action total and a change in the burst rule is flagged. Saved counts stay under the rule that produced them.

[Google & search referrals](https://coolcode.ca/admin/#search-referrals) and [Data Drawer → Search referrals](https://coolcode.ca/admin/#dd-search-referrals) follow Pacific calendar dates, including daylight saving. They compare final Google Web property clicks and impressions with sitewide reported arrivals, filtered opens and first meaningful tool actions. Only compare finalized, complete dates. Latest dates can be pending. Google covers the entire property and can assign a click to a canonical URL. A referring site is a browser signal. Automation, redirected links, hidden referrers, timeouts, caching and privacy preferences can affect coverage. A filtered open does not certify a human visitor.

Google includes bare and www hosts under google.com and google.ca. Other Google is separate and can include mail and documents. Bing covers bing.com and www. DuckDuckGo covers duckduckgo.com, www, html and lite. The totals exclude known reloads and history visits. Only normal navigations without detected automation qualify as opens. The stricter burst rule is separate from these referral counts. Only the first eligible action on the original landing tool within 30 minutes can contribute to its arrival date. A visitor following a link from the homepage to a tool does not carry attribution to that second page. Source coverage begins with the first classified report from the updated bridge. The starting date is partial. The previous Pacific date remains provisional during the midnight grace period.

Earlier daily domain totals remain under their UTC dates. They include all traffic filters and retain the three-reports-per-domain threshold. A missing or suppressed domain is unknown. There is no historical record connecting these totals to a control, a search result, a visitor or a specific time. No older Google-domain reports are relabelled as confirmed search traffic.

[AI referrals](https://coolcode.ca/admin/#dd-ai-referrals) also appears in Referrers. Use either panel’s date, service and AI traffic selectors. The default is filtered opens. Choose detected automation or all arrivals to compare. The combined total adds the three columns once each. UTM only measures extra arrivals with a recognised tag and an empty referrer. A shared link can keep its tag. Conflicting signals stay outside the totals. This counts eligible page loads, so a person opening two links can count twice. No tag history can be reconstructed for the old counter. A missing date has no measurement. Partial UTC days are marked. Changing filters stores nothing on the device.

**Referrers** uses browser pageviews with source data, including bots and refreshes, under every filter. The coverage line separates reports without a source measurement from those with an explicit unknown source. Neither count identifies direct visits. Cloudflare HTTP totals do not supply these fields. Firewall referrers refer only to the security events collected, with a separate minimum of three observations in one collection batch to name a domain. It opens with the seven-day all-traffic snapshot used for sign-in. Choose a separate daily period, optionally narrow to one UTC date and use **Refresh referrers** for a new reading. This leaves the main report and Data Drawer unchanged. A source has no hourly or screened breakdown. Each source is the previous site exposed by the browser, with subdomains and URL details removed. No manual domain list is required. Reloads, history navigation, CoolCode links and absent referrers have their own totals. Unmeasured views predate the feature or lacked a usable measurement. They stay outside the percentages. The named sites are a share of identifiable external traffic including the grouped remainder. A site needs at least three loads on a UTC day to appear by name. A selected period adds those daily totals without exposing the smaller groups.

#### AI discovery

Open [AI assistants](https://coolcode.ca/admin/#sharing-ai) and expand a domain. Choose 30 days to include the December 25, 2026 backfill. Search for a country, tool or record. The filter selects matching assistants, so the expanded rows and totals still cover their other destinations. Assistant names are fixed categories. A tag can identify a service even when no referring domain was supplied. A tagged link may have been copied.

The main measure starts with the first eligible arrival after the January 2, 2027 release. It excludes detected automation, marked browsers, browsers used for verified Admin sign-in and active owner address matches. Signing in saves a local opt-out even after sign-out. Clearing site storage, using a new browser or browsing privately can let your visits through until you sign in again. The Growth checkbox remains independent.

**First actions / eligible** counts one qualifying control use per opening page within 30 minutes. Pages without measurable controls stay out of the denominator. An answer can be useful without a click. A zero action count can also reflect a delivery failure. Days use UTC, including the opening day for actions after midnight.

**Cloudflare sample** groups estimated browser loads by country and public landing path. Only a recognized referrer can qualify. Sampled visits and the separate original AI totals can include your traffic. They cover different signals and can overlap. Neither identifies a conversation or proves how a link was presented. A gap in coverage remains unknown.

#### Where are we being shared?

Open [Referrers](https://coolcode.ca/admin/#sharing) and expand a domain. Keep the original counter and the Cloudflare estimate separate. They have different coverage, sampling and thresholds. One URL and destination on a row were supplied together in a Cloudflare browser group. A route with only a domain has no referring page to recover. Source links use the reported scheme, hostname and approved path. Query strings, fragments, login pages and unknown routes are omitted. An approved link can still be a feed or a redirect. A domain alone cannot identify the group or post.

The sample starts on December 25, 2026, a partial UTC date. Select a longer period for the backfill. A date with a browser sample but no measured external loads is zero. A missing or partially observed date cannot serve as a complete baseline. A named site usually requires three estimated loads on a UTC day. Approved public GitHub project home links under jsdyer can appear below that minimum in this series only. The original domain counter is unchanged.

**New** means no named load from that site in the preceding three to seven consecutive full UTC dates. **Spike** requires at least six estimated loads and at least three times that baseline’s daily average. A first surge can have both flags. The count so far can qualify on a partial day. The report never extrapolates it. Suppressed small domains contribute zero named loads. A missing day interrupts the baseline. Filtering the period does not discard the preceding history used for comparisons.

**Record opens** counts qualifying external arrivals to a Postmark Places office separately. URL fragments do not reach the web server. The browser reports only the original public office number and referring domain, starting with the January 2 release. Each pair needs three eligible opens in one UTC day. Never infer earlier office numbers or add these to Cloudflare estimates. A normal public record path can appear directly in the Cloudflare sample.

See [collection and recovery](../services/cloudflare-edge/README.md#private-sharing-archive) and [owner API](../services/cloudflare-visitor/README.md#shared-links-and-office-records).

Use the [GitHub referral experiment](referrer-test.md) to see your browser's actual result on a single click. No campaign parameters are required. Apps, email, privacy settings and links with a no-referrer policy can hide the source. A chain through GitHub can credit GitHub even if the original discovery was a search. These figures are page loads. They cannot identify people or attribute a domain to a tool.

**How much tool traffic showed signs of automation?** compares the share of tool pageviews with a signal and the share of estimated unique IPs with at least one such view. For the IP comparison, choose **Today** or a period in hours. An address that made both ordinary and flagged requests counts once in the flagged estimate. For example, if one IP generates 90 scripted loads and nine others generate one ordinary view each, about 10% of addresses account for 91% of loads. Shared connections, VPNs, software pretending to be a browser and counter collisions can change those estimates. There is no confirmed-human category.

The daily chart covers tool pageviews only. A crawler that skips the page script may never appear. Cloudflare verification takes priority when available, then a declared crawler or preview agent, then an identifiable automated client. A zero on a measured date means no signal was recognised. Striped gaps have no usable measurements. Older traffic cannot be classified retrospectively. To examine a burst, compare the hourly tool ranking, five-minute peak and repeat loads. These figures cannot identify which program caused the burst.

**Countries and networks across all pages** appears on Today and longer daily reports. Each independent breakdown covers site and tool pageviews. Select a UTC day to compare the mix. A country needs at least five views on the same day to appear by name. A VPN may change the country of the connection. Selected autonomous system numbers (ASNs) identify broadband or mobile providers and cloud or hosting networks. Other networks remain unclassified. These groups cannot establish household use or identify a bot. The legacy daily breakdowns do not match them to referrers, tools or each other. [Measurement and retention details](../services/cloudflare-visitor/README.md#private-traffic-signals).

### Google Search Console dashboard

[Search dashboard](https://coolcode.ca/admin/#search-console) loads when you open it after signing in. The owner credential needs Contents read access to the private `jsdyer/coolcode-admin` repository. Both sign-in methods read only the generated `reports/search-console.json` for this report. A remembered sign-in uses the visitor Worker's fixed `GET /admin/saved/search-console` route. The public site contains only the display code. Keep the report, archive and Google credentials in the private repository or its job. Never paste private terms into public tests or logs.

The [private daily collection](https://github.com/jsdyer/coolcode-admin/actions/workflows/search-history.yml) is scheduled for 15:17 UTC. It uses the existing read-only Search Console identity. Each run checks 100 Pacific dates for missing or revised property totals, refreshes the latest three finalized dates and saves compressed daily records under `search-store/`. Use **Run workflow** on main to recover after a failure or request more history. **Refresh report** rereads the last successful snapshot. A visible, open panel also checks for updates every six hours.

- Compare the latest 7, 14 or 28 complete days with the preceding period. Choose **Through** to review a past window. Missing dates prevent comparisons across a gap.
- Choose **Before and after V2+** to compare equal windows around December 26, 2026, leaving out the mixed launch day. The first full day after launch is December 27. As Google finalizes those days, the comparison expands to the chosen length. The report cannot isolate the effect of the homepage from other changes.
- Select a metric to update both rankings and the chart. Select a tool to narrow the search terms, then a term to plot its daily history. Moving the date slider reads individual days. A rise in average position number indicates a fall in rank. CTR differences use percentage points.
- **Biggest drops** and **Biggest gains** compare rows Google supplied in both periods. **No longer reported** and **Newly reported** keep one-sided rows separate. Privacy filtering and row limits can hide phrases. Tool totals group pages and can exceed property totals.

Test with `node --test tests/search-history.test.mjs tests/owner-session.test.mjs` and the built-site browser smoke suite. Publish the Admin assets through the main Pages workflow. If changing the remembered route, use the [visitor deployment procedure](../services/cloudflare-visitor/README.md#remembered-owner-access) and verify the signed-out rejection before checking both owner modes. No VPS job is required.

### URL inspection

Open [URL inspection](https://coolcode.ca/admin/#url-inspection) with the same private Search Console access. The dashboard downloads the compressed report only when opened. Paste a CoolCode URL or search by tool path to see the last confirmed verdict, crawl time, coverage and canonical match. Use the change filters to compare successive inspections. Only previously confirmed pages can register a gain or loss. A missed inspection preserves the last known verdict. A page leaving the inventory keeps its history.

The private [inspection workflow](https://github.com/jsdyer/coolcode-admin/actions/workflows/inspect-search.yml) runs daily at 13:37 UTC. It refreshes the sitemap inventory and supplementary HTML directories, checks a short watch list and a sample of waiting pages, then rotates through remaining pages. Use **Run workflow** with specific public paths to refresh selected pages within the day's remaining allowance. Reported changes are bounded by two checks. The last crawl is a separate timestamp. An indexed page can still receive few impressions.

Keep all observations and private search data in the administration repository. The saved-session endpoint serves only the fixed compressed report for the verified owner. Test both access modes with `node --test tests/url-inspection.test.mjs tests/owner-session.test.mjs` and the built-site browser checks. Follow the [Worker deployment procedure](../services/cloudflare-visitor/README.md) for endpoint changes and publish the UI with the main Pages workflow.

### Googlebot and search crawlers

Open [Googlebot & search crawlers](https://coolcode.ca/admin/#search-crawl) after signing in. Choose a crawler and **Today**, **Last 7 days** or **Last 30 days**. The private Cloudflare collector runs automatically and typically trails live requests by at least eight minutes. **Refresh** rereads the archive. Check **Daily requests and coverage** before comparing dates. A partial or sampled day can miss visits.

With **Googlebot** selected, open **Indexing progress**. This reads the saved Search Console report even if the HTTP archive is unavailable. Its date controls are independent of the HTTP window. Choose a tool or click its name in **Compare tools**. The cards show observed page counts and median elapsed time. Select a card to inspect the individual paths. **Latest backlog** shows active waiting pages even when the date range is historical.

- **Daily progress** uses UTC to align with HTTP traffic. Each completed step counts each path once per destination day. Rechecks count pages that had a successful inspection on a previous UTC date. A confirmed first inspection creates a baseline, so an initial indexed page counts only toward coverage.
- **All 3 stages** is the subset of discovery-to-index completions with a recorded crawl in between. A page initially observed crawled can still contribute to crawl-to-index. A page going from discovered to indexed without a usable crawl observation contributes only an end-to-end time.
- Use the date Google reports for a qualifying crawl after discovery. A later inspection can fill in an earlier day. Without a usable crawl timestamp the first “Crawled – currently not indexed” observation supplies the time. Discovery and indexing are first observed times. The actual changes can occur between checks, and reported crawls may be repeats. Stage counts overlap.
- Under **Indexing progress → How daily rechecks are chosen**, inspect the latest automatic selection and its matched paths. After the short watch list, up to 100 scheduled checks revisit pending pages. Up to 80 slots go to the newest matching web Googlebot visits in the previous 72 hours, following the last conclusive inspection. Only later minutes on that exact path with a 2xx or 304 qualify. A 304 can trigger a recheck. It never establishes an indexing change. Up to 40 slots rotate through the oldest remaining checks and the others sample a mix of tools. With no eligible visits or an unavailable feed, a full batch uses 60 tool sample and 40 oldest. The rest of the inventory rotates in queue order. Automatic runs reserve 100 of 2,000 daily calls for manual use and avoid same-day repeats on the Pacific quota clock. The private archive includes earlier observations and retains interrupted, completed and open sequences. See the [private setup and recovery notes](https://github.com/jsdyer/coolcode-admin#daily-indexing-progress). A 304 response or any other HTTP visit alone never advances these stages.
- Run `node --test tests/index-progress-model.test.mjs tests/search-crawl-model.test.mjs` and the built-site browser suite before deploying the UI through Pages. Keep all real observations in the private repository.

Cloudflare must classify a request as **Search Engine Crawler**. The reported software name identifies the family within that category. This does not independently verify a Google IP. **Googlebot** covers web requests. **Googlebot media** groups image, video and news variants. Older Googlebot name totals can include media and unverified traffic. Keep them separate from the new series.

- Search for a tool by name or directory. Front and deeper page fetches count GETs returning 2xx or 304 on matching address patterns. A 304 lets the crawler reuse a cached copy. **Days** counts UTC dates with a successful front page fetch. Repeat requests can raise totals without reaching additional pages.
- Use **HTTP 4xx or 5xx** to look for recurring failures. Check the response mix for rate limits and server errors. These totals cannot identify a specific failing URL or explain a ranking change.
- Choose **Compare with URL inspection** to read the latest saved verdicts for tool homepages. This comparison and the crawler monitor use no Google inspection quota. **Fetched since inspection** can highlight a homepage worth checking again. A fetch does not confirm indexing. Use [URL inspection](#url-inspection) to check an individual deeper URL.
- Choose **Most discovered pages awaiting crawl** to rank tools by how many inspected URLs Google has discovered and has yet to crawl. The checked and total counts give the size of the sample for each tool. The first inspections prioritize particular URLs, so avoid extrapolating those proportions to uninspected pages.

For collector updates, follow the [edge deployment and coverage checks](../services/cloudflare-edge/README.md#search-crawler-activity) before publishing the Admin assets through the main Pages workflow.

### Manual search exports

In **Google Search performance**, import Chart.csv from the Search Console performance export to compare two complete seven-day periods. The comparison recalculates CTR and weights average positions by impressions. Daily Search Console dates follow Pacific time. The site counter uses UTC. All CSV processing stays inside the browser.

Turn on **Update pageviews every minute** to refresh the pageview section after a completed minute. The tab pauses while hidden or while you inspect a detail. The issue inbox and provider monitors have their own refresh controls. The homepage displays one counter, **Filtered opens**. A visible tab checks for a new review every 15 minutes and when you return to the tab. Each check uses one anonymous request. The homepage shows the review time in UTC. The VPS normally reviews opens every 15 minutes. If a check is incomplete, the last successful review stays visible.

In **Overview**, after the tool report, **Sitewide pageview totals** shows the homepage total alongside the original eligible opens. Compare the same review time. Subtract short bursts and distributed crawls on both tools and site pages from the original eligible count to get the adjusted total. Site pages include the homepage. Older opens stay in the total wherever there is too little evidence to apply a check. A wave can qualify later, so the next review can reduce the total. A dash means a reviewed count is unavailable.

The period, traffic filter and **Hide my traffic** preference leave these cumulative figures unchanged. **Filtered opens** in the period report still counts eligible opens before burst and crawl checks. Filtered pageviews and all recorded views remain separate. Select **All recorded views** and expand **Check the all-time total** to compare the original counter with the independent report. That series includes loads from before screening began and still supplies historical milestones. To measure excluded traffic, compare the screened and included numbers in the same filtered report. Never subtract the headline counts. See [counter setup and checks](../services/preview-counter/README.md).

**How many IPs opened more than one tool?** counts an estimated network address once across the whole measured window. If 12 fully covered tools have one IP each, a group estimate of two suggests the same few addresses used most of them. In the ranking, **only here** means that tool alone in the measured period. **Also elsewhere** counts addresses that opened at least one other tool. The split always uses all measured tools, even while filtering the table or downloading a filtered CSV. These estimates can differ slightly from the individual tool counters. Overlap counting began on December 23, 2026 at 09:00 UTC and earlier tool totals cannot establish overlap.

**What made up the covered views?** splits measured tool pageviews into one first view per estimated IP in the window, one view for each additional tool that address opened, and repeat loads of the same tool. For example, one address opening Tool A three times and Tool B once contributes one first view, one additional tool and two repeats. The dashboard derives this from counts of distinct IPs and IP/tool combinations. It does not store visit order, determine which tool came first, or measure new visitors. The estimates and averages cover only views measured for overlap.

In hourly rankings, **Active minutes** shows the number of covered minutes with at least one view of that tool. Read the strip left to right in 12 equal intervals. Each tool uses its own height scale. Stripes indicate uncovered intervals. Rank by active minutes for steady use or by the busiest five consecutive minutes for sudden interest. **Busiest hour** also shows the exact five-minute window and its share, even when it falls outside the busiest hour. A minute with activity tells you when a page loaded, not how long anyone spent on it. The CSV includes these aggregate measures when available.

In **Infrastructure and history**, the Worker and D1 charts cover the last 24 hours. Partial UTC hours are striped and excluded from peaks. Select requests, execution outcomes, subrequests, read or write queries and rows. When a grouping is unavailable the total can still be useful. The usage card divides total subrequests by Worker requests and total rows read or written by the corresponding queries. It also identifies the complete UTC hour with the most rows read, its share of the full 24 hours and its rows per read query. Checks and admin activity contribute to the totals. A dash indicates a missing denominator. The catalogue chart uses the current filtered page of up to 20 attempts in chronological order. Select a run to inspect its counts and workflow outcome separately.

In [Stats & reports](https://coolcode.ca/admin/#statistics), choose **Show 48-hour IP estimates**, a custom rolling period or **Today (UTC)**. Recording started on 23 December 2026 at 06:55 UTC. The ranking shows approximate distinct IPs within each tool and the mean **Views / IP**. For example, 240 covered views and about 60 IPs gives 4.0 views per IP. If an older row also has another 200 uncovered views, the ratio still uses 240. A dash means no estimate. **Limit reached** means too many counter positions are occupied. A shared address can represent several people, one device can change addresses, and automated requests can count. Never add estimates across tools, hours or days.

**Rank by** switches between traffic, estimated reach, repeat loads, gains, drops, peak volume and tool name where available. The change columns compare the second half of a full rolling period with its first half, or yesterday with the previous UTC day for a range containing both dates and today. Partial comparisons are omitted. Peak minute or peak day shows the largest number of views in a single such interval. In an hourly report, select **Busiest hour** under any active tool. It finds the 60 consecutive minutes with the most views, even across a clock hour, then plots each minute. It selects the earliest tied window and shows the share of all that tool’s views in the selected period. With less than an hour of coverage it shows just the available minutes. The top-five share excludes general site pages and stays fixed when filtering.

Click or drag across the chart or use the arrow keys to inspect a combined site and tool interval. **Peak** jumps to the latest tied high. A zero means no views matched the filter in that complete interval. Check **All recorded views** and **Service status** before interpreting a quiet ending as an outage. The detailed trend table remains available.

Expand **Inside this interval** on a rolling report and choose **Peak**. Move along the chart to compare the five leading tools, remaining tools and general pages in each interval. The time labels show the same start in UTC, Halifax and Vancouver. The breakdown appears only when the minute totals reconcile with the report. A spike alone cannot establish who or what generated it.

On daily reports, **Daily patterns** compares the latest seven completed UTC dates with the preceding seven when available. With less history it uses shorter equal periods, leaving today out. Choose the weekday mean or median to see how much an unusually busy date skews the average. A zero is a recorded date with no views. Check the sample sizes and remember that counting coverage has changed over time.

**Traffic concentration** shows how many active tools account for a chosen share of tool views. Exclude top tools to explore the rest of the catalogue. In recent reports, **Reach and repeat loads** plots each tool’s covered pageviews and estimated unique IPs. The filters inside this chart leave the ranking unchanged.

Filter and sort the ranking, then use **Download filtered CSV** for an aggregate snapshot in the same order. Shares use all tool views within the selected traffic filter. The screened export names the filter and includes excluded and unmeasured counts. The file includes reporting dates and coverage where available. It is created locally on request and contains no addresses, minute maps or sign-in details. Treat saved copies as private reports.

The period applies to CoolCode opens and featured cards. The issue inbox, live errors, GitHub traffic and imported Search Console reports have their own coverage.

To check a suspected missing count, install the same browser dependencies as the Pages workflow
(`python -m pip install -r tests/browser-requirements.txt` and `python -m playwright install chromium`).
Run `python scripts/audit_pageviews.py inspectiontrail businessbench` with any participating catalogue IDs.
It opens and reloads each live page, intercepts outgoing reports locally and checks the destination,
tool ID and event shape. This leaves traffic totals unchanged. It cannot confirm delivery to D1.
Other network requests are restricted during this check, so use normal browser tests for tool behaviour.


**Pageviews** ranks tools within the selected filter and shows each tool’s share of included tool views in that period. Searching narrows the rows while keeping the full-period denominator. Choose **Every tool** to include browser tools with zero opens. Expand **Daily pageviews** for the combined UTC trend. Expand **Site pages** for homepage, V1, Field Notes, Facts, Questions, Connections, Topics, Site News and other public page counts. Select a section to see its total and ranked links. The period applies to both rankings. Each site page’s percentage uses the whole site-page total, including unattributed views. Tool shares exclude that total. Older reports grouped these pages together starting December 3, 2026. The December 7 rollout added individual labels and coverage of Connections, Updates and Site News. Earlier views, older browser code and unmatched labels stay under **Page unknown**. These counts cannot be split retroactively. Under **Featured lineup performance**, expand **See individual featured cards** to compare each tool’s clicks and impressions within its own experiment and lineup. A rate shown as a dash has no denominator.

When adding a catalogue ID, follow [Enable usage counts and private issue reports](adding-tools.md#enable-usage-counts-and-private-issue-reports) to register it with the collector.

Open the existing coolcode.ca property in [Google Search Console](https://search.google.com/search-console?resource_id=sc-domain%3Acoolcode.ca). In Sitemaps, submit https://coolcode.ca/sitemap.xml once. GitHub Pages regenerates the file on future catalogue builds. For organic search performance, choose the date range, open Performance → Search results, export CSV, and import the Pages.csv file into the dashboard. Import Queries.csv to search phrases and sort by clicks or impressions. To investigate one tool, filter its page in Search Console before exporting. Both files stay in your browser tab.

## Update log

After signing in, open **Update log**. The **Catalogue refresh journal** records each six-hour check of the metadata published by the tools. The newest attempts appear first. Use **Needs attention** for an unavailable source or unsuccessful workflow. Filter by project to see which checks for that tool changed. Open an entry for the before-and-after values or the failure reason. A check can recover while the date and record count stay the same. A successful workflow can also have unavailable sources.

Each attempt with a completed metadata step saves its UTC time, per-tool coverage and check results on the `catalogue-refresh-log` branch. The latest 120 saved attempts are available from the dashboard. The accompanying GitHub workflow lookup covers up to 100 recent runs. If an attempt stopped before it could record its checks or predates the journal, open its workflow link to investigate. The journal covers catalogue metadata. Independent tool collectors and deployments have their own histories.

Switch **History** to **Workflow runs** to read a project's public GitHub Actions history, filter failed or cancelled runs, or switch to its source commits. Open a run to inspect its steps. Projects in the main repository share workflow history, while their source history follows their own directory.

In [Update log](https://coolcode.ca/admin/#activity), choose **Watchdog dispatches** and a project to see runs requested by the watchdog GitHub App. GitHub’s ordinary scheduler runs each collector. A weekly schedule guard requests enablement for explicitly managed workflows and preserves manual disablement. The VPS watchdog checks whether work ran and can start a missed refresh after the grace period. Its dispatches still run on GitHub. Select **Workflow runs** to see the other triggers alongside them. Several local projects share a repository and its history. A successful dispatch does not prove that fresh data was published. Compare [Tool outcomes](https://coolcode.ca/admin/#outcomes) and the private service heartbeat.

For direct collection, choose **History → VPS source checks**. The last VPS report shows which of eleven projects were selected, waiting for a retry or submitted. Each row separates the last pass from the latest GitHub receiver result, which may be older. When the latest report shows a cooldown or a skipped project, **Last attempt** links to its most recent recorded attempt within the available history. Expand **Earlier VPS reports** to compare the tools attempted in each pass. A submission still needs validation and publication. Confirm it in **Tool outcomes**.

**Refresh history** reads up to 14 public summaries and the latest public receiver run per project from the watchdog App on main. These requests use no owner token. The [secondary collector](../services/source-recovery/README.md) needs a one-time upgrade for public summaries. Missing reports, old reports over 14 hours and unavailable history warrant a local check with `sudo python3 -I /opt/coolcode-source-checks/status.py`. A pass can finish without any receiver run when no source was due, sources were blocked or retry times have yet to arrive.

**Catalogue changes → Show what changed** compares the recorded tool entries before and after a commit. It includes reported dates, counts, unavailable or recovered checks, additions, removals and listing edits. **Featured lineup changes** links to each committed configuration change. These public histories come directly from GitHub and include existing records. The log loads on demand in pages of 20 and offers links to GitHub when its public API is rate-limited.

The six-hour catalogue workflow checks metadata published by the tools. Each independent tool has its own update process. The catalogue can retain an earlier reading when a probe fails. Expand **Unavailable catalogue checks** for the flags in the latest published snapshot. Catalogue refreshes running the updated script also write changed, unchanged and unavailable probe totals to the GitHub run summary. A source commit records a repository change. The Pages deployment result records whether a release succeeded. Private inbox actions and manual Cloudflare edits are outside this GitHub history.

## Tool outcomes

Open **Tool outcomes → Compare workflow results with published data** for two
separate results per scheduled workflow: GitHub execution and the evidence the
tool has actually published. The report defaults to **Needs review** and can
be filtered by tool, all workflows, running jobs, limited verification or passed
checks. Each row links to the latest run, the latest scheduled/manual run and the
published metadata that was read.

Expand **Refresh calendar** to group the next scheduled occurrence of each workflow by UTC hour at the time of the saved report. Choose a date, filter by published check status or select an hour to inspect individual jobs. The chart counts one next occurrence per workflow. It cannot predict repeated runs, retries or actual start times. Check **Update log → Watchdog dispatches** for observed requests from the VPS.

Validated metadata readings reuse the watchdog's bounded cache (at most six hours
for slower sources), with a fresh read after a changed run or due occurrence.
Cached evidence and record counts retain their actual read time in the report.
Unresolved failures or limited evidence are re-read on each observation, so an
independent publication cannot stay hidden behind the metadata cache.
**Check GitHub now** rereads the workflows, run lists and published files and repeats the browser tasks.
For an identical completed attempt, Admin can reuse its recorded step results if the reviewed
steps and save step still match. A rerun, new attempt or incomplete evidence triggers a new job
lookup. This saves GitHub reads while keeping published data checks current. Changes to the
shared toolbar or layout stylesheets invalidate the visitor results on the next observation.

The report uses the same generated watchdog registry, reviewed timestamps and age limits
as the independent watchdog. It also reads record counts where the catalogue has
a reviewed count definition on the checked document. Zero or unchanged counts
are allowed; an old observation year is not substituted for a retrieval/check
date. A failed workflow and a recent retained snapshot remain visible together.
If a precise timestamp predates a successful refresh run, that run's output is
marked unconfirmed. Date-only evidence is explicitly identified as unable to
prove which individual run produced it. Missing or unreadable evidence is never
called verified.

A failed collection remains **Needs attention** after a successful build that
skipped collection. For reviewed workflows, exact GitHub step results distinguish
collection from publishing retained data. The observer searches the latest 20
runs so a build-only push cannot obscure a failed collector push between builds.
A successful collection step on a push
can confirm recovery; a green push by itself cannot. Missing step evidence stays
unconfirmed. Both run results remain visible.

Expand **Run details** to distinguish a skipped step from a missing one. A
partial run shows which steps passed, which were skipped and, when known,
the date of the earlier run that passed all reviewed collection steps.
The report normally keeps partial runs under **Limited verification**.
Air Pair, FX Receipt and Headline Vault intentionally skip specific work
on a push. To recognize that pattern the monitor requires the expected
job or steps, a successful full scheduled or manual run since the due time,
and current published evidence. A scheduled UK Weather Archive run can
reuse a midnight grid only when a full run saved that UTC day's grid, the
grid check passed and both latest model timestamps align with the later run.
The earlier full run and the latest skipped work remain visible separately.
For a missing step, compare the workflow revision
used by that run with the current step names before retrying.

When GitHub records a scheduled or manual run after the due time but the run
lacks a current step name, the report shows **Limited verification** and links
to that run. This also works when a later push only rebuilt the site. A run that
explicitly skipped all collection steps still needs attention. A later deployment
retry cannot change the date of an earlier collection.

Burst Board keeps the first check time for a CHIME release on each UTC day.
The report accepts that earlier time only after a successful collection, save
and workflow, with a fresh published status that matches the repository copy.

BankRate Lab runs on weekdays. The published snapshot has a 74-hour limit
to cover Friday through Monday's two-hour grace period. The separate missed-run
check still follows every weekday deadline. An older snapshot after a successful
run can still trigger a verification warning.

**Dates, counts and evidence** identifies earlier readings that meet a
collector's reuse rules. BankRate Lab can reuse a successful Thai reading
on pushes after a successful weekday check. Bid Window checks Chile and
Nigeria every seven UTC dates. Gov Grade's performance captures follow
the Sunday 07:43 UTC interval. Both Grid Pulse AESO tables must match the
run's date in UTC and Alberta. Headline Vault verifies the expected 12
complete weeks. Only scheduled NSW FuelCheck runs reuse readings less
than 12 hours old. The separate Canadian fuel price workflow reports
each province marked as retained, even if the overall build passed.
Grid Pulse reuses a two-table AESO capture only within the same UTC and Alberta calendar dates.
Beach Sheet compares its Metro Vancouver check date to the archived series
and reports a retained copy even when the other cities refresh.
Bike Counts reports which municipal counts came from an earlier check, separately from the Burrard weather comparison and bike-share archive. School Compass shows the last verified Alberta directory date when the publisher returns HTTP 503 and other regions update. The monitor checks the published record total and oldest retrieval time before displaying that result. In both cases, a retained copy needs attention even if GitHub passed and the overall timestamp is recent.
These rules keep the original check dates and published age limits.

Gambling Regulator Watch lists the registers that kept earlier records and
their last successful dates. Missing register dates, incomplete notice indexes
and failed warning lists remain visible even if the site build succeeded.

For Port Window the timestamp belongs to the oldest available schedule.
**Dates, counts and evidence** groups the ports by status. An earlier
schedule retained after a failed collection needs attention. A schedule
the collector cannot read limits coverage. A port awaiting publication
alone does not trigger a failure.

For retained Care Compass directories, the result shows the last full
check for each affected region when available. An independent direct check
can verify the same records while the scheduled collector still has trouble
reaching the source. A manual review of indexed copies has a separate date
and cannot advance the full check date. The report keeps retention and
overdue warnings until their underlying conditions clear.

AbusePulse checks the CRTC report index on the 11th. GitHub runners can receive
HTTP 403. An independent check on the 12th can recover a missed check by running
the same source reader outside GitHub. Compare the published
[source status](https://coolcode.ca/abusepulse/data/source-status.json) with the
[reviewed periods](https://coolcode.ca/abusepulse/data/snapshots.json).
Only advance the source date after a successful read. Check new figures and
definitions against the original report before extending the comparison.
A recovered source date can coexist with a failed GitHub run.

Border Pulse and Status Ledger have reviewed collection steps too. When only a
failed deployment is retried, the observer compares published evidence with the
original collection step's start, not the later deployment retry. Reusing that
build does not count as another scheduled collection.

Satellite Pass deliberately permits a snapshot cached for up to two hours during
a build. That reviewed allowance is labelled as cache reuse, not a fresh download;
its ordinary published-age limit still applies. NASA Overhead exposes individual
source failures (including Sun subfeeds) even when enough feeds succeeded to
publish a useful capture. The six reviewed jobs that do not publish datasets are explicitly
labelled workflow-only checks. They are not missing dataset-monitoring coverage.

These checks do not certify the accuracy of every record or exercise every tool's
interactive features. Source validation and browser checks remain in each tool's
workflow. Tools without scheduled workflows are outside the Tool outcomes table. They still appear under Data integrity. An expected
unpublished archive, such as Air Check Diary's next month, can be a successful
source check with unchanged retained data.

The existing hourly `service-monitor.yml` workflow has a separate read-only
observation job. It reads workflow state and the latest 20 runs per registered
workflow, then reads public output metadata. It never dispatches, enables or
retries collectors. The integrity check writes review annotations and a run summary. The browser can display optional alerts. The Linux watchdog
continues to own recovery and Healthchecks signalling. Its Healthchecks heartbeat
monitors the watchdog service executing and saving its results. Collector download
failures, old datasets, unreadable published timestamps and handled per-target
GitHub read/dispatch errors remain findings; they do not fail that heartbeat.
Rate-limit backoff and refusal to dispatch with incomplete history are safe,
reported decisions. A green watchdog check can therefore coexist with **Needs
review** in this report. Missing/rejected shared credentials, invalid local
configuration/state, disk-write failures and unexpected runtime errors still fail
the service heartbeat; a stopped watchdog leaves missing pings.
If a source can be downloaded in your browser but rejects the collector, follow
[Manual data import](manual-data-import.md). It documents the verified Census Lens
and Lobby Trail inputs, local validation, committed files and publication steps,
plus the limits of applying the same procedure to other tools.
With the updated watchdog runtime, unresolved refreshes are retried six hours apart
by default, without a three-attempt cutoff. The [shorter retry intervals](../services/refresh-watchdog/README.md#continuing-recovery-attempts)
are one hour for Border Pulse, Fleet Sheet, Transit Receipt, Grid Pulse’s Nova Scotia and
Newfoundland demand check and the service monitor, and two hours for Data Drawer.
A new cron occurrence does not shorten
that retry window, and an observed successful refresh resets it. A recent retained
snapshot can remain available during failed attempts; overdue or unreadable output
still raises a collector error in reports while recovery continues. The server's private report records
its own `recovery_attempts` and `retry_after`; this public observer does not read those
fields or know the server's next retry time. In the private report, `watchdog_health`
and `watchdog_errors` control the heartbeat, while the existing overall `health` and
`errors` still include data findings. Per-target `error_scope`, `collector_errors` and `target_errors`
make the distinction explicit. The installed `runtime_version` must be
`2026-11-26-service-health-v2` or newer for the narrower service-only policy. The revised policy requires the installed runtime
update; changing the target list alone does not install it. See the watchdog's
[runtime update instructions](../services/refresh-watchdog/README.md#install-this-runtime-update).

The job saves `collector-outcomes.json` on the `collector-outcomes-log` branch,
including the latest results and 24 recent observations. **Recent outcome
observations** shows problems, recoveries, changed counts and new workflow attempts.
A second failed attempt is recorded even when the tool remains in Needs attention. The branch's Git
history retains earlier reports. A report older than three hours is visibly
stale. The normal schedule is **hourly at :37 UTC**, subject to GitHub delays.
**Load saved report** reads that snapshot from GitHub’s Contents API with
cache disabled and a distinct request URL. It does not use the raw branch URL, which
can keep serving an older file after an observer finishes. The download link saves
the exact report currently displayed. Its timestamp, age in minutes,
and each workflow's observation time explain why later runs may be missing.

**Check GitHub now** explicitly dispatches `service-monitor.yml` on `main` using
the current admin credential. It requires **Actions: read and write** for
`jsdyer/jsdyer.github.io`; reading the saved report needs no extra permission.
If GitHub returns 403, open [Fine-grained personal access tokens](https://github.com/settings/personal-access-tokens), edit the token used to unlock this admin, ensure its repository access includes `jsdyer/jsdyer.github.io`, and set repository **Actions → Read and write**. Save the change, lock the admin and sign in again with the token. There is no need to grant Actions write to every tool repository or change the watchdog App. You can alternatively use **Run workflow** on the linked Observation runs page.
The dispatch request uses GitHub API version `2026-03-10` and accepts its HTTP 200 run receipt as well as the legacy 204 response. Acceptance still means queued, not completed.
The button starts the observer, not the data collectors. The observer reads fresh
workflow results and published metadata, then publishes a new saved report.
The admin checks for it every 20 seconds while the panel remains open, for up to
15 minutes. An accepted dispatch is shown as waiting, never as a completed check.
A delayed/failed observer leaves the old report clearly labelled and links to its
GitHub runs. Closing the page does not cancel GitHub's work.

A successful observation job means it produced a report, even when that report
contains individual tool failures.

Only public repository identities, run links and summarized public metadata are
saved. The dashboard reads the report from a fixed GitHub API endpoint. Saved
sessions make that request through the collector. Neither path sends the
credential to the raw-content host.
A failed API read is shown explicitly, without silently using an older copy. No
new account, secret, server timer, Cloudflare deployment or duplicate tool list
is required. The existing registry automatically includes newly registered
scheduled workflows. Maintain that registry and reviewed evidence definitions
through the [tool lifecycle](tool-lifecycle.md).

## Service status

Open **Service status** to check the production homepage, tool catalogue, search sitemap and visitor API from your browser. Each GET validates expected response content. The visitor API health endpoint also executes a read-only schema query against D1. These checks make no pageview submissions, private report requests or database writes. Response times include network travel and reading the response. A timeout can originate between the observer and the service.

The [external monitor](https://github.com/jsdyer/jsdyer.github.io/actions/workflows/service-monitor.yml) runs at minute 37 each hour and supports manual runs. [Service status](https://coolcode.ca/admin/#services) shows the [scheduled examples](external-checks.md), including third-party lookups, failures and recoveries. Check the observation time. A gap over two hours merits investigating the workflow itself. GitHub keeps the run history accessible if Pages is unavailable.

[Live errors](https://coolcode.ca/admin/#errors) requires owner sign-in. It shows the latest scheduled failures and recent changes, including selected direct sources. Below that, the private Worker report covers today, seven or thirty UTC days. Recorded tests stay in a separate history across all Worker time ranges. Use **Test Inspection Trail error logging** to exercise the failure path and record the expected test without interrupting public searches. See the [Inspection Trail replay](inspection-trail-replay.md) for before and after screenshots. Look for repeated failures, the route and reason, and whether the route answered successfully later. Times are rounded down to the minute. A cached success or a different query can succeed while the original problem persists. Reproduce with a public example, compare the official source, then rerun the scheduled check after a fix. Keep a regression fixture when a source format changes.

The [VPS watchdog update](../services/refresh-watchdog/README.md#install-this-runtime-update) reads the same public report on each pass. It records stale or failed samples separately from its execution heartbeat. Install the updated runtime on the VPS to enable this detail.

The private log begins with the December 4 rollout. It covers [selected API responses](../services/cloudflare-visitor/README.md#private-api-error-log), including automated traffic. Storage or Worker outages can leave gaps. The [routing inventory](live-dependency-inventory.md) identifies tools that contact providers directly. Add a fixed example for important browser lookups. Neither log records what a visitor typed.

Live errors groups failures by route. A later success can be a different search or cached result. Expand the reason for the code, dates and suggested response. A success in the same minute leaves the order unknown.

Measured requests use the new daily totals for both numerator and denominator. The first measured day can be partial. Older failures remain in the rolling log without invented success counts. The service monitor marks its own Worker lookups. Unmarked requests can include automation. A retry counts as another request. The timing ends when the Worker prepares the response. Missing days have no rate.

Tool outcomes links to failed jobs and separates source trouble, retained copies, checks requiring inspection, late runs and incomplete verification. Every flagged workflow stays in the full list. A reviewed explanation in `report_outcomes.py` applies only to its repository, run, attempt and job. Review the public evidence before adding a note. Other failures show the reported step and any HTTP codes found in failure messages among the first 30 annotations per inspected job. The dashboard also links a recognized successful deploy job when another job failed. Check the published dates separately. The report never copies arbitrary annotation messages or raw logs.

For independent alerts, run an uptime monitor such as Uptime Kuma outside GitHub and Cloudflare. Watch the homepage and API health directly. Also watch the [public report](https://raw.githubusercontent.com/jsdyer/jsdyer.github.io/collector-outcomes-log/service-checks.json). Alert on repeated failed observations or a missing or stale checked_at (over two hours). A monitor that checks only HTTP 200 will miss both problems. Configure notification delivery separately.

Choose **Check from across Canada** for fresh results from public Globalping probes in Vancouver, Toronto and Halifax. The browser requests only DNS A records and HTTPS for the homepage and the visitor API health path. Each row gives the requested city, actual probe network, response and total time. “No probe returned” means the service supplied no matching measurement for that city. The [daily 15:23 UTC workflow](https://github.com/jsdyer/jsdyer.github.io/actions/workflows/canada-probes.yml) runs the same checks, writes the table to its run summary and retains a JSON artifact for 30 days. Both entry points work without registering with Globalping. Each complete run uses up to 12 public probe tests.

**Provider incidents** shows the component status for GitHub Pages, Actions and API Requests, and for Cloudflare Workers and D1. Active incidents link to the provider’s report. Use the browser and external service checks above to see whether the reported incident affected a specific CoolCode endpoint.

## Search engagement and repeat visits

Open [Search referrals](https://coolcode.ca/admin/#search-referrals) or [Data Drawer → Search referrals](https://coolcode.ca/admin/#dd-search-referrals). The search comparison uses common complete Pacific dates where possible. Each engine's rate divides first meaningful actions by filtered arrivals, including landings with an answer that can be read without touching a control. The existing referral series includes owner visits and can include automation. Compare counts before interpreting a percentage.

Expand **Returning browsers and second tools** for a separate UTC report. A browser that opens two tools today and another tomorrow can count once on each date. Only tomorrow would count as a return if there was no saved date before today. Returning counts measure browsers per day. Adding dates cannot produce unique people. A second tool can open after midnight and counts on its actual UTC day. A new search visit starts another 30-minute window. A different tab or blocked storage can break the connection. These estimates begin at rollout and have no historical backfill.

The bridge uses one local date and a temporary session record. No identifier or prior date leaves the browser. The second open reports its earlier source group without the earlier tool. The private endpoint reads up to 30 UTC dates of aggregates. Known automation, marked owner visits, history navigation, reloads and reduced daily modes are excluded. A failed delivery, coincident tabs and device changes can affect the totals. The original counter remains independent.

## Cloudflare usage

Use **D1 safeguard** here or in [Data Drawer](https://coolcode.ca/admin/#dd-budget) for the latest saved checks. A scheduled Worker reads Cloudflare Analytics SQL every 15 minutes, even while Admin is closed. Refreshing this card reads the saved values. The live Cloudflare panel below can be newer. The safeguard uses the higher readings seen for the UTC day. If a check fails, the last mode stays in place. A missing or outdated reading is flagged.

| Condition | What changes |
| --- | --- |
| At least 12 earlier non-opens in the same UTC minute for one tool or site page | Later non-opens keep the normal view totals, minute evidence and crawler tallies. Extra reach, geography, audience, agent and referral detail can be incomplete. Search source counts continue. |
| Either daily estimate reaches 75%, or a burst is active | A page report can trigger another check after two minutes. The first burst can trigger an immediate check. |
| Either estimate reaches 90% with at least 60 minutes until UTC midnight | Live minute updates pause. Manual refresh is available. Filtered opens keep action, reach and burst-review coverage. Secondary breakdowns and browser-day counts are reduced. |
| Either estimate reaches 97% at any time | Reserve also skips incoming pageview reports outside filtered opens. Treat all-view and automation totals as incomplete. |

Daily restrictions end at 00:00 UTC. They cannot prevent every cutoff. Provider analytics can arrive late and other databases share the allowance. No rule purges historical totals, disables lookup tools, blocks crawler access or changes the plan. The [visitor service guide](../services/cloudflare-visitor/README.md) covers the release and verification steps.

Open [Cloudflare usage](https://coolcode.ca/admin/#cloudflare) and choose **Refresh Cloudflare usage**. The first three meters estimate usage across all sites in the account from 00:00 UTC. Analytics can lag or be sampled. Confirm the quota in Cloudflare before changing plans.

**Workers · 60 complete minutes** shows the recent pace across this account, how much of it came from the visitor API and how many of those calls Cloudflare handled in Singapore (SIN). Each refresh makes one additional fixed Analytics SQL query. The latest two minutes are set aside for reporting delays. The same chart compares the minute peaks across all Workers, the visitor API and the Singapore portion of that API. Select a measure, then **Peak minute**. Missing or capped responses stay unavailable. Sampling and late reporting can still affect these estimates.

The last hour multiplied by 24 is a scenario. For example, 500 invocations in an hour would mean 12,000 over a day at the same pace. Our operating target is under 10,000 across the account. Set `target` in [worker-pressure.mjs](../admin/worker-pressure.mjs) to adjust that goal. It has no effect on actual traffic or Cloudflare's allowance.

**What called the visitor API?** requests a private aggregate from `/admin/vps?routes=1h` or `?routes=24h`. Changing the window loads a fresh sample. Changing the comparison uses the same sample. This includes the current partial minute. The VPS stores one row per minute, route group, HTTP method and response status in `worker_route_minutes`. The panel shows up to the 512 busiest groups. It never receives individual addresses, delivery IDs, raw URLs, headers or event bodies. The visitor Worker updates a single private rolling snapshot in D1 on its existing quarter-hour check. There is no D1 write per diagnostic sample.

- Compare `/event` with `/event-backup` to distinguish requests to the older Worker endpoint from calls to the emergency route. A repeat means the VPS recognized an existing delivery ID. A lost response can lead to a perfectly legitimate retry. Pageview reports count planned pageview writes before deduplication or filtering. A caller can also contact either public endpoint directly.
- Compare `/poll` reads with writes. A browser may send an OPTIONS permission check before using a route. Requests that receive a 403 still consume an invocation if the Worker produced the rejection.
- **Singapore data centre** counts requests processed at SIN. **Singapore source country** counts requests whose connecting network Cloudflare located in Singapore. The same call may be in both counts. The source country alone cannot establish where an operator lives or whether a caller is automated. A CoolCode Origin header alone cannot authenticate a client.

These samples miss opt-outs (DNT and GPC), scheduled work, requests without location metadata and some traffic during overloads or VPS outages. They are a separate observation from the delayed Cloudflare estimates. The delayed chart and the route sample cover different windows. Use the dashboard for account usage. Opening the panel also makes private requests of its own.

Deploy the visitor API with the route sample first, then the companion Worker and the admin site. No binding or secret changes are needed. After refreshing the panel check both windows and the peak selector. Run `node --test tests/cloudflare-admin.test.mjs tests/worker-pressure.test.mjs tests/admin-infrastructure.test.mjs` and the admin checks in `tests/report_browser.py` against a local build.

To spot concentrated writes, look below the meters for the busiest full hour in the selected D1 database. Compare its share of the rolling 24 hours with the other 23 hours combined. The latest full hour wins ties. Partial hours count towards the total and cannot win the peak. If hourly counts are incomplete, inconsistent or zero across complete hours, the comparison stays hidden. It uses the existing response without extra requests or database operations.

* [Workers Free](https://developers.cloudflare.com/workers/platform/limits/#daily-requests) allows 100,000 requests each UTC day. The first meter estimates activity from the number of Worker invocations across the account. Use [Requests Today in the Workers dashboard](https://dash.cloudflare.com/?to=/:account/workers-and-pages) for Cloudflare’s quota reading.
* [D1 Free](https://developers.cloudflare.com/d1/platform/pricing/) separately allows 100,000 rows written and 5 million rows read per UTC day across every D1 database. One request can update a daily count, a minute count and other summaries, or skip the database entirely. Index updates and row deletions can count towards writes. [Cloudflare resets the allowance at midnight UTC](https://developers.cloudflare.com/changelog/post/2026-09-01-d1-free-tier-limit-enforcement/).

**CoolCode · Last 24 hours** covers a separate rolling window. It shows requests, outcomes and outbound subrequests for the visitor API, plus queries and rows read or written for the emergency database alone. Before the January 2 switch this panel measured the original reporting database. Use **VPS overview** for live SQLite storage and reporting activity. Health checks and administrative requests can contribute. Use **Stats & reports** for per-tool opens. The account and rolling figures overlap, so never add them together. Missing measurements stay unavailable. The other summaries can still load.

The metrics Worker `coolcode-admin-metrics` runs on the same Cloudflare account. Its [entry module](../services/cloudflare-admin/entry.mjs) delegates HTTP requests to [worker.mjs](../services/cloudflare-admin/worker.mjs). Its `COLLECTOR` service binding checks the owner's credentials with `GET /admin/verify-owner` on `coolcode-visitor-api`. This keeps a usage refresh from loading seven days of private statistics. Its `ANALYTICS_SQL` Analytics SQL binding queries fixed aggregate statements. The daily queries count `events.workersInvocations` and sum the row totals in `events.d1BackendRequest` across the account without retrieving Worker names or database identifiers. Only the rolling database query filters by `REPORTS_DATABASE_ID`, now the UUID of `coolcode-outage`. The Free plan baselines live in `admin/cloudflare-usage.mjs`. Update the baselines and review the explanation in `admin/index.html` if the plan changes. Opening or refreshing this panel requests metrics. Tab-only sessions call the companion directly. Saved sessions use the collector’s ADMIN_METRICS service binding to the same companion. Locking the admin clears the session. Deploy changes to this companion separately from GitHub Pages.

The visitor Worker can also call `ADMIN_METRICS.d1Usage()` over its [service binding](https://developers.cloudflare.com/workers/runtime-apis/bindings/service-bindings/rpc/). A single Analytics SQL query returns the account-wide `rowsRead` and `rowsWritten` estimates from 00:00 UTC through the current time, with ISO `start` and `end` timestamps. The call never reads the reporting database, accepts no query arguments and has no public HTTP route. It rejects missing or invalid results, so missing usage cannot appear as an unused allowance.

For an upgrade, deploy the visitor API with `/admin/verify-owner` first. Upload both companion modules together with `entry.mjs` as the main module using a content-only update to retain existing bindings. Verify that the private usage panel loads, that `/d1Usage` returns HTTP 404 and that the visitor Worker receives a current reading. The companion tests run with `node --test tests/cloudflare-admin.test.mjs` and `python3 -m unittest discover -s tests -p test_metrics_deployment.py`.

### Fix a 503 after deploying the metrics Worker

If private reports load but the usage panel says the companion could not verify your sign-in, open **Workers & Pages → coolcode-admin-metrics → Edit code**. Inside `verifyOwner`, use `redirect: 'manual'` in the request to `COLLECTOR`. Earlier editions used `'error'`, which Cloudflare's runtime rejects before it contacts the visitor API. Click **Deploy** and refresh **Cloudflare usage**. Check that the visitor API has the new owner verification route and that both companion modules are deployed together. Existing bindings survive a code-only update. [Cloudflare Request reference](https://developers.cloudflare.com/workers/runtime-apis/request/)

To test the verification step from Linux, use this literal placeholder:

```bash
curl -i -H 'Origin: https://coolcode.ca' -H 'Authorization: Bearer diagnostic-placeholder' https://coolcode-admin-metrics.jeffdyer.workers.dev/admin/cloudflare
```

The repaired Worker returns **401** for that placeholder. Use your existing sign-in in the admin to verify that the real 24-hour counts load. If the panel instead says **Sign-in succeeded**, use the Worker and D1 messages to identify which analytics query or binding needs attention.

### Register a new tool with the visitor API

The accepted IDs are generated from `data/tools.json`. Follow [the visitor Worker deployment](../services/cloudflare-visitor/README.md), preserving its existing settings and D1 binding. Verify with `python3 scripts/check_live_registry.py` and commit the verified deployment receipt. The [tool lifecycle](tool-lifecycle.md) also covers the watchdog, catalogue, README, sitemap and repository audit.

### Activate the metrics Worker on Linux

This one-time deployment enables **Cloudflare usage** in the admin. The companion runs at `coolcode-admin-metrics.jeffdyer.workers.dev`, an address issued by Cloudflare in the account that already runs the visitor API.

1. Select that account in the Cloudflare dashboard. Copy its **Account ID**. Open **Storage & databases → D1 → coolcode-outage** and copy **Database ID** (the UUID).
2. Open [My Profile → API Tokens](https://dash.cloudflare.com/profile/api-tokens), click **Create Token**, name it `coolcode-metrics-deploy` and start from scratch. If the form currently says **Edit Zone policy** and **Choose a zone resource**, click the **red trash can** on that policy card. Add an **Account** policy. The **+ Add more** inside the zone card adds another zone rule.
3. In the Account policy choose **Include → Specific account** and select the account from step 1. Search the permission groups for **Workers Scripts** and select **Edit** (API name **Workers Scripts Write**). Set a short expiration, choose **Continue to summary**, confirm that only the intended account and permission appear, then click **Create Token** and copy the secret. This permission can deploy scripts across that account while the token is valid. [Cloudflare token instructions](https://developers.cloudflare.com/fundamentals/api/get-started/create-token/)
4. In a Linux shell, use the following commands for a fresh checkout. If you already have a current checkout, run just the last command from its root.

   ```bash
   git clone https://github.com/jsdyer/jsdyer.github.io.git
   cd jsdyer.github.io
   python3 services/cloudflare-admin/deploy.py
   ```

5. Enter the Account ID, Database ID and Cloudflare token when prompted. The script makes two Cloudflare API requests. The first uploads [entry.mjs](../services/cloudflare-admin/entry.mjs) and [worker.mjs](../services/cloudflare-admin/worker.mjs) and configures the bindings. The second enables the public workers.dev address with preview URLs disabled. The token stays in the local process. Your DNS, domain records, and D1 tables are outside these requests. [Deployment script](../services/cloudflare-admin/deploy.py)
6. Open [CoolCode admin → Cloudflare usage](https://coolcode.ca/admin/#cloudflare), use your ordinary GitHub owner sign-in and click **Refresh Cloudflare usage**. Verify the account totals start at 00:00 UTC and the emergency database covers the last 24 hours. After verification, revoke the temporary Cloudflare token.

To check the companion's address before signing in, run this in Linux:

```bash
curl -i -H 'Origin: https://coolcode.ca' https://coolcode-admin-metrics.jeffdyer.workers.dev/admin/cloudflare
```

HTTP 401 with `Owner sign-in required.` is the expected response without the admin credential. A 404 means the address or route is unavailable. A 503 after sign-in calls for checking the bindings and provider analytics.

### Activate the metrics Worker on Windows

The same steps work with `py services/cloudflare-admin/deploy.py` in a current checkout or the extracted [main ZIP](https://github.com/jsdyer/jsdyer.github.io/archive/refs/heads/main.zip). Use `curl.exe` for the endpoint check.

**Dashboard editing.** To do the deployment by hand, open or create a separate Worker named **coolcode-admin-metrics** and deploy [entry.mjs](../services/cloudflare-admin/entry.mjs) as the main module with [worker.mjs](../services/cloudflare-admin/worker.mjs) beside it. Enable its workers.dev address. Add a **Service binding** named `COLLECTOR` targeting `coolcode-visitor-api` (checks the usual owner sign-in), an **Analytics SQL** binding named `ANALYTICS_SQL` (reads Cloudflare's metrics) and a **Text** variable `REPORTS_DATABASE_ID` containing the UUID (selects the reporting database). If the dashboard does not offer the Analytics SQL binding, the Linux script sets all three in the upload.

## Data Drawer owner preview

The **Website** charts follow the traffic filter shared with Stats & reports. **Tool use and crawler visits** keeps all the comparison columns for those dates. Each of the five traffic filters sets the initial ranking. **Exclude detected automation** ranks by screened views minus flagged views, including unflagged refreshes and unknown navigation. Unscreened views stay out of that difference. **Automation only** ranks by flagged views. **Refreshes only** ranks by unflagged refreshes. **Rank tools by** changes only this list. A dash marks missing coverage.

In [Data Drawer](https://coolcode.ca/admin/#data-drawer), **Tool use and crawler visits** compares the same dates across tools. Sort by days with filtered opens and first interactions to find steady interest. For a multi-day report choose **Opens outside busiest day**. This removes one highest UTC day for each tool, including only one date if several tied. A tool with 100 opens on one date and 2 on each of five more dates has 10 outside its busiest day. Its original total stays at 110. Compare all recorded views, flagged loads, reloads and individual crawler names. A new tab usually reports a regular navigation. A reload reports a different navigation type. The counter never identifies a tab. An interaction is a separate signal, and someone can read a tool without interacting.

Daily tool counts include single crawler reports. Filter by the name and export the detailed outcomes to see how many days had matches, outside results or missing checks. Days for different outcomes can overlap. The public [Everyday crawlers](https://coolcode.ca/robotwatch/#crawlers) section delays publication, hides small counts and lists eligible tools only for automatic crawlers on matching networks. Compare only periods with the same measurement coverage.

Open [Data Drawer in Admin](https://coolcode.ca/admin/#data-drawer) after the usual owner check. The dashboard opens directly to the preview when you sign in using that link. Choose a chart, select a bar or move the slider. **Pin date** keeps a reference for comparison. **Shuffle** chooses another chart in that group. **Show the figures** gives the exact counts.

- **Website** starts with the seven-day report used by sign-in. Choose 7, 30, 90 or 365 UTC dates, or press **Refresh** to reread that window. The last day is still in progress. Running totals start in the selected period. The separate lifetime counter and milestones appear only if the daily, tool and lifetime totals reconcile. To find a milestone date, add the previous balance to each running total. The halfway curve covers the current browser tools with recorded loads, ranked by views. The source note explains how the covered total differs from the whole site.
- **Catalogue** groups the current published tool directory by subject, access and shared source repository. Reload Admin to fetch a fresh catalogue.
- **GitHub** reads the public jsdyer repository list on demand without authorization headers or cookies. It matches the current catalogue and counts a shared repository once. Refresh this group explicitly to reload the public pages. On a rate limit, use the other groups and retry later. The creation timeline follows repositories still in the catalogue. A last push can be automated. For per-project traffic use the separate GitHub interest report.
- **History** reads the latest saved report from the private `jsdyer/coolcode-admin` repository. **Refresh** rereads the report. To take a new measurement, run the private workflow below.

### Reading the history

- **Catalogue growth** follows the last first-parent revision of `data/tools.json` on each UTC day it changed. The count carries forward on unchanged days. Dates before the first record are unknown, and a catalogue change can precede deployment.
- **Daily commits** use UTC committer dates for all commits reachable from the default branches of today's public catalogue repositories, including merges. Each shared repository counts once. Adding or removing a repository can change past totals. GitHub’s `[bot]` marker identifies only some automation.
- **Lines of code** measure source size. `cloc` counts physical lines by language, excluding blanks and comments. Each file contributes to one group among application code, tests, markup and styles. Filters skip datasets, documentation, third-party code, generated files, minified bundles and oversized files. The rules can miss some copies. Identical files at different tracked paths count separately.
- **Saved readings** begin with the first complete scan. A later complete scan replaces that UTC day's point. Earlier code size is unknown. Changes in the set of repositories can affect the total. Optional live Facts and Feed counts can lag the catalogue. The public page counter is cumulative at scan time. Use **Website** for daily pageviews.

### Access and refresh

Give the owner token **Contents** read access to the private admin repository. A tab-only sign-in reads `reports/drawer-history.json` from `main` through GitHub. A remembered sign-in uses the [visitor Worker's fixed read route](../services/cloudflare-visitor/README.md#remembered-owner-access) with the same token permissions. If History is unavailable, check the token's repository selection, the latest workflow run and the report on `main`.

Keep GitHub Actions enabled in the private repository and allow the workflow to write contents there. [Private Data Drawer history](https://github.com/jsdyer/coolcode-admin/actions/workflows/drawer-history.yml) runs daily at 06:26 UTC and after changes to `stats/` or the workflow on `main`. For an extra reading, choose **Run workflow** on `main`. Select the rescan option to revisit every repository, as the Sunday run does. Other runs can reuse unchanged source counts. After the save finishes, refresh History.

The job saves per-repository aggregates under `drawer-store/repos/`. If coverage is incomplete, inspect `drawer-store/status.json` and retry. A partial scan preserves any previous complete report and adds no point to the size series. See the [private collector instructions](https://github.com/jsdyer/coolcode-admin/blob/main/stats/README.md) for local tests and counting rules.

### Keeping the preview private

Locking Admin clears the charts from the browser. The Admin shell, rendering code and tests are public. Keep the measured history, cache and traffic snapshots out of the public repository and Pages build. The preview has no public feed or share URL. Exclude visitor estimates, identifiers, issue reports, searches, repository traffic and unrelated projects. Any public release needs an explicit choice of aggregates and a separate public data source. Never expose the Admin endpoints or credentials to a public Data Drawer.

To maintain the preview, edit the Admin template, `admin/data-drawer.*` and `admin/drawer-*.mjs`. Run `node --test tests/drawer*.test.mjs` and the standard catalogue build and browser checks. Use synthetic counts in tests. Deploy Admin through the existing main Pages workflow. Verify the signed-out link shows the gate, check both owner sign-in modes and lock the dashboard after each check.

## Genre usage and GitHub interest

Under **Stats & reports → Genre usage**, active tools have at least one recorded open in the selected period. The leading tool’s share uses all opens in that genre. The table indicates ties and displays a dash if there is no denominator. Install-only projects are excluded.

Open [GitHub traffic](https://coolcode.ca/admin/#github-traffic) and select **Load GitHub traffic**. The shared CoolCode repository is selected initially. Choose another tool or narrow the list by genre. A fine-grained GitHub token needs **Administration read** access on the selected repository. The button reads only that repository through the signed-in tab or the saved session. An **Insights → Traffic** link opens GitHub’s own report.

GitHub supplies views, unique visitors, full clones and unique cloners for its own 14-day period. The daily graph marks partial days and shows the full-day peak. Expand **Daily GitHub traffic** for UTC figures. A dash means no reading. Use GitHub’s period uniques directly because daily counts may overlap. A clone creates a local Git copy. Fetching updates to a copy is excluded. Unique cloners are GitHub’s estimate of distinct sources making clones. Automated builds can contribute clones. Projects that share a repository have the same GitHub totals. These counts cannot be added to CoolCode views or matched to individual visitors.

**Load GitHub referrers** reads GitHub’s top ten sources of repository views on demand. Admin groups unknown labels and sources with fewer than three views in the GitHub reporting period. These are inbound links to GitHub. For arrivals from GitHub on CoolCode, see the separate daily source chart. [GitHub’s traffic guide](https://docs.github.com/en/repositories/viewing-activity-and-data-for-your-repository/viewing-traffic-to-a-repository) describes the hourly update for views and clones and the daily update for sources.

## Collector alerts, visual checks and dataset releases

### Forecast Receipt and Healthchecks.io

GitHub Actions already runs `python3 scripts/collect.py` at 00:17, 06:17, 12:17 and 18:17 UTC. Its verification step checks that the expected forecasts for both stations reached the repository. Its final monitoring step sends Healthchecks.io a success or failure signal. Your Linux crontab needs no entry. [Actual GitHub workflow and commands](https://github.com/jsdyer/forecastreceipt/blob/main/.github/workflows/pages.yml)

1. Open your project in [Healthchecks.io](https://healthchecks.io/projects/), add a check named **Forecast Receipt**, and edit its schedule. Select **Cron**. In **Cron Expression** enter exactly `17 */6 * * *`. Select **UTC** under **Server's Time Zone** and **90 minutes** under **Grace Time**. The expression is the entire field. It tells Healthchecks when to expect GitHub's signal.
2. Enable an email notification integration for that check. Copy the complete **Ping URL** from the check, including its private identifier.
3. Open [Forecast Receipt’s Actions secrets](https://github.com/jsdyer/forecastreceipt/settings/secrets/actions) → **New repository secret**. Enter **Name** `HEALTHCHECKS_PING_URL` and paste the URL under **Secret**. Click **Add secret**.
4. Open [Browser tool · Check and publish](https://github.com/jsdyer/forecastreceipt/actions/workflows/pages.yml) → **Run workflow** → branch **main** → **Run workflow**. In Healthchecks open the check's log and look for the first successful ping. A run that never starts will leave a missing ping and trigger an alert after the grace period. [Healthchecks schedule fields](https://healthchecks.io/docs/configuring_checks/)

### Percy screenshot comparisons

1. In Percy’s **Setup a new project** form, select **Web App**, enter **welllayers** for Project name, select **Percy** under **Run visual tests on**, leave Labels empty and select **Git** under **Baseline management**. Click **Create Project**.
2. Open that project's **Settings**, copy its **Project token** and add it as a **New repository secret** named `PERCY_TOKEN` in [Well Layers’ Actions secrets](https://github.com/jsdyer/welllayers/settings/secrets/actions).
3. Repeat those two steps for **halifaxtimelens**, placing the second project's token in [Halifax Time Lens’s Actions secrets](https://github.com/jsdyer/halifaxtimelens/settings/secrets/actions).
4. To display Percy results on pull requests, enable the Percy GitHub integration and link each Percy project to its matching `jsdyer` repository. [Percy’s GitHub integration](https://www.browserstack.com/docs/percy/integrations/github)
5. Open [Well Layers’ workflow](https://github.com/jsdyer/welllayers/actions/workflows/pages.yml) and [Halifax Time Lens’s workflow](https://github.com/jsdyer/halifaxtimelens/actions/workflows/pages.yml) in turn. Click **Run workflow**, choose **main**, then **Run workflow**. Each Percy project should show its first baseline with a phone and desktop snapshot. Future same-repository pull requests compare the same wells and Halifax waterfront view.

### Zenodo dataset archive (optional)

Zenodo keeps a fixed copy of a published dataset and gives it a permanent identifier called a DOI that readers can cite. The [first Release Receipt dataset](https://github.com/jsdyer/releasereceipt/releases/tag/dataset-2026.11.22) is already downloadable from GitHub. To archive the next edition on Zenodo:

1. Sign in to [Zenodo’s GitHub settings](https://zenodo.org/account/settings/github/) with the GitHub account that owns the repository. Authorize access, sync the repository list and enable **jsdyer/releasereceipt**.
2. Open [Publish dataset release](https://github.com/jsdyer/releasereceipt/actions/workflows/dataset-release.yml). Click **Run workflow**, choose **main**, and enter a new version such as `2026.11.22.1` if that version is unused. Click **Run workflow** to publish.
3. In Zenodo, open the resulting record, verify its data files and copy its DOI. Each later release can receive its own version DOI. [Zenodo instructions](https://help.zenodo.org/docs/github/enable-repository/)

### Google Dataset Search

Google reads the dataset descriptions and download links on each linked [CoolCode dataset page](https://coolcode.ca/datasets/) when it crawls the website. Publishing a copy to Google is unnecessary. In [Search Console](https://search.google.com/search-console), select the **coolcode.ca** property and open **Sitemaps**. If it already shows the site sitemap as **Success**, setup is complete. Otherwise enter `https://coolcode.ca/sitemap.xml` in **Add a new sitemap** and submit. Google's later inclusion of any individual dataset is a separate decision. [Google’s dataset documentation](https://developers.google.com/search/docs/appearance/structured-data/dataset)

### Browser errors on the VPS

Open [Admin → VPS → Browser errors](https://coolcode.ca/admin/#vps). Choose today, seven or 30 UTC days. The totals cover the whole period. The search field filters the 100 most frequent issues. Check the last occurrence, tool, error type, script label, line and column. A label of `other-module` can group different scripts. Compare the line against the deployed build. A report can come from automation or a fabricated request. A quiet list does not prove that a tool works.

On [About → Browser errors](https://coolcode.ca/about/#browser-errors), enable reporting and open the tool in the same tab. New reporting needs its own consent. The previous Sentry choice is ignored. Only pages that load the shared script and permit measurement can report. The catalogue and registered tool routes, including merged tools, can report up to three different uncaught errors or rejected promises per load. Browser privacy signals and consent withdrawal stop new sends. Handled failures, browser extensions, arbitrary URLs, error messages, stacks and input values are excluded. Earlier failures before the shared script loaded may be missed.

The old seven-tool list constrained Sentry to known scripts. The shared code now uses a fixed vocabulary and the existing first-party delivery route. New builds send no Sentry envelopes. Previously cached code and Sentry history are separate. For HTTP, scheduled or API failures, check the existing Cloudflare and Live errors panels. For the latest hour of raw automation signals use **VPS → Server**. Use **Tool growth** and the counter review to see traffic removed retrospectively.

## New catalogue entries in an open dashboard

Refresh reports, the Worker error log or the saved collection outcomes to pick up newly published tool names and links. These requests share a public catalogue read without the owner credential. If that read fails the previous names remain usable. A historical ID without a trusted local destination stays plain text. Unsaved featured choices are retained when names change.

## PlaceFile and SourceWatch

Both are site pages in this repository, published by the normal Pages build and counted under Connections and Datasets respectively. They need no standalone repositories, Worker tool IDs or VPS jobs. Run `python scripts/build.py` and the catalogue browser tests after changes.

PlaceFile reads the published Census Lens, Broadband Atlas and Housing Pulse editions on demand. Maintain reviewed geography links by census ID in `places/places.mjs`. SourceWatch uses `source_registry` in the site builder to project public catalogue evidence fields into the static page. The optional GitHub request reads the existing public collection report. Workflow status alone cannot diagnose a publisher outage. Search text stays local.

## Investigating a traffic spike

Open [VPS](https://coolcode.ca/admin/#vps) and choose **SQL history**. Pick a UTC date, then drill into an hour and minute. Use the measured seconds and the peak to describe server workload. Statements include routine local checks. In **Stats & reports**, compare **HTTP requests** with **Pageviews** over the same UTC interval to describe traffic. One page can request many files. A request can also come from a program that never sends a pageview. The two series overlap. Keep their denominators separate.

See [private archive exports](../services/reporting-vps/HISTORY.md) for reproducible UTC extracts and [collection rules](../services/cloudflare-edge/README.md) for sampling and exclusions. The public [Robot Watch](https://coolcode.ca/robotwatch/) publishes delayed aggregate cases. Cite the release date and source alongside the numbers.
