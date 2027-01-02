# CoolCode live provider workers

These two small Workers support browser features at [CoolCode.ca](https://coolcode.ca/). Each accepts a fixed set of public lookups. Neither needs the visit counter database, owner session, report service or GitHub credentials.

## Deployment

Run from the repository root with Python 3 and Node 24.

```sh
python3 services/provider-apis/build.py
python3 services/provider-apis/build.py --check
node --test services/provider-apis/*.test.mjs
```

Edit `src/common.mjs` for shared request, storage or error handling. Edit `src/reference.mjs` or `src/mobility.mjs` for provider behaviour. Build **before** uploading. Each output is a complete Workers ES module.

| Worker | Upload | Six-hour UTC trigger |
| --- | --- | --- |
| `coolcode-mobility-api` | `mobility.mjs` | `16 */6 * * *` |
| `coolcode-reference-api` | `reference.mjs` | `31 */6 * * *` |

1. Bind a dedicated D1 database as `API_BUDGET` to both Workers. They use disjoint provider names and create the three tables on first use. No personal data or API secrets belong in this database.
2. For an extra per-location request limit, bind a rate limiter as `RATE_LIMITER` on each Worker. Use 20 requests per 60 seconds. It takes the Cloudflare connection address as an ephemeral limiter key. The code never writes addresses to D1. The database enforces separate global provider budgets even without this optional binding.
3. Deploy the matching module with its bindings intact. Enable workers.dev, set its scheduled trigger and keep subrequest traces and request logging off. RetroAchievements, CanLII and Geoapify require authentication in the upstream query. A captured subrequest could expose the credential. Keep sensitive values out of source, logs, public receipts and UI errors.
4. Open the Worker’s **Settings → Variables and Secrets** and add one **Secret** per product in the table below. Save raw values, without adding quotes or header prefixes. Deploy. A matching primary and secondary pair uses just one active value under the same name. Rotate by replacing that value, testing, then retiring the older one as appropriate.
5. Verify the Worker hosts in `admin/provider-health.mjs` and `scripts/provider_health.py` if the account subdomain changes. Run one real lookup per configured service, then inspect `/api-health.json` and the [admin dashboard](https://coolcode.ca/admin/#verification). The first scheduled check may take up to six hours. A cache hit never proves that a rotated key works.

## Which keys to add

| Worker | Secret | Feature | GET example |
| --- | --- | --- | --- |
| Mobility | `SWEDAVIA_AIRPORTINFO_KEY` | Gate Clock airport details | `/airports?airport=ARN` |
| Mobility | `SWEDAVIA_FLIGHTINFO_KEY` | Gate Clock departure list | `/departures?airport=ARN&date=YYYY-MM-DD` with a current UTC day |
| Mobility | `SWEDAVIA_WAITTIME_KEY` | Gate Clock security estimates | `/wait?airport=ARN` |
| Mobility | `SWISS_GTFS_RT_TOKEN` | Transit Receipt trip update summary | `/swiss` |
| Mobility | `DB_CLIENT_ID` and `DB_CLIENT_SECRET` | Transit Receipt station lifts and escalators | `/facilities?station=1071` |
| Mobility | `SCHIPHOL_CLIENT_ID` and `SCHIPHOL_CLIENT_SECRET` | Gate Clock trip or pickup | `/schiphol?flight=KL1001&date=YYYY-MM-DD` with an Amsterdam calendar date |
| Reference | `OPENFIGI_API_KEY` | Ticker Check in Market Shadows, optional for public lookups | `/figi?ticker=IBM&exchange=US&currency=USD` |
| Reference | `ONET_API_KEY` | Skill Overlap in Job Ad Compare, once the CoolCode URL is registered | `/skills?code=15-1254.00` |
| Reference | `RETROACHIEVEMENTS_API_KEY` | Achievement Atlas in Arcade Chronicle, use a Web API key | `/achievements?console=1` |
| Reference | `CANLII_API_KEY` | Court Clock · collection directory | `/courts` |
| Reference | `FREESOUND_API_KEY` | Commons Lens · CC0 sounds | `/sounds?q=harbour` |
| Reference | `GEOAPIFY_API_KEY` | Names That Time Forgot · town centre | `/places?q=Halifax` |

Deutsche Bahn requires FaSta access and an allowed station number. Schiphol requires the Public Flight API with OAuth client credentials. Keep the two raw fields of each application together. Each pair makes one provider check, with two matching health records. Schiphol access tokens live only in Worker memory. Flight lookups bypass result storage and a valid empty match cannot resolve a previous rejection. The scheduled diagnostic uses a fixed public schedule query without a traveller's flight number. Check the private renewal report from Admin → API keys for review dates and rotation notices.

Only configure active products. Additional subscriptions need separately reviewed routes before enabling them. A key for another product from the same provider can be rejected.

Browser requests use GET with no credentials or custom headers. The only allowed browser origin is `https://coolcode.ca`. Configured O*NET, CanLII, Freesound and Geoapify lookups require this Origin even for a command-line test. Origin filtering protects browser access. It is not caller authentication. Global quotas and fixed parameter allowlists constrain every upstream request.

A successful response contains `fetchedAt` in UTC, `results` and a `truncated` flag. The fetch time is when CoolCode obtained the response. An observation’s timestamp is separate. A failed response has a fixed `error.code` and a non-success HTTP status. Visitors retain the local examples and manual alternatives.

## Health, retention and recovery

The diagnostic endpoint is a read-only JSON array of `key`, `status`, `checkedAt` and `lastSuccessAt`. The key is always a **variable name**. Dates are UTC timestamps or null. A missing key is visible even before a check. OpenFIGI can still resolve identifiers under anonymous limits when the optional credential is absent. When configured it never retries a rejected key anonymously.

| State | Next action |
| --- | --- |
| `missing` | Check the runtime secret name and product. A Worker awaiting its first credentials appears as setup in admin. |
| `pending` | Wait for a scheduled check or make an uncached supported lookup. |
| `rejected` | Check the subscription, permissions and key. The provider refused access. |
| `quota` | Review provider limits and reset time. Do not cycle spare credentials to evade the limit. |
| `upstream` | Check provider status and try later. A redirect or network failure can indicate an outage. |
| `invalid` | Review the data contract and source response privately. Do not paste authenticated URLs into issue reports. |
| `ok` | A provider response passed the adapter’s checks. Also verify the visitor task and displayed timestamps. |

Scheduled checks bypass the response cache and exercise one fixed sample for each installed credential. The RetroAchievements check requests only one title. Diagnostics never invoke providers. A missing or invalid secret, failed request or malformed reply cannot overwrite the last-success time. Older concurrent writes cannot supersede a newer check. Public input errors and CoolCode’s own rate limiter do not diagnose a failing credential. Use the `limited` visitor error to diagnose a local budget. Unexpected storage failures return `unavailable` and stop requests instead of disabling limits.

`provider_health` retains the latest state and success time per variable name. `provider_budget` retains current window counters per variable name. `provider_cache` stores selected public result fields with hashed lookup identifiers. The effective TTL is enforced on every read, and cron removes expired rows. No raw response headers, visitor accounts or full upstream records are stored. Budgets reset at UTC window boundaries. Diagnostics have a separate ceiling of eight calls per product per UTC day.

| Product | Visitor requests / minute | Visitor requests / day | Cache lifetime |
| --- | ---: | ---: | --- |
| AirportInfo | 2 | 32 | 6 hours |
| FlightInfo | 6 | 280 | 10 minutes |
| WaitTime | 2 | 280 | 6 minutes |
| OpenFIGI | 10 | 1,200 | 1 hour |
| O*NET | 4 | 500 | 6 hours |
| RetroAchievements | 2 | 45 | 24 hours |
| CanLII | 5 | 300 | No storage |
| Freesound | 15 | 800 | No storage |
| Geoapify | 24 | 1,000 | 1 hour |

## Court collections, audio and town centres

- [Court Clock](https://coolcode.ca/courtclock/) requests [CanLII collection metadata](https://github.com/canlii/API_documentation/blob/master/EN.md) without a query. The browser filters by area, name or ID. Survey choices stay local. The directory contains no individual judgments. The shared minimum spacing is 1.05 seconds.
- [Commons Lens](https://coolcode.ca/commonslens/?collection=freesound&q=harbour) uses [Freesound search](https://freesound.org/docs/api/resources_apiv2.html) with a server-side CC0 filter and a second licence check. Free API use is [noncommercial](https://freesound.org/docs/api/terms_of_use.html). Keep attribution and the original record. The browser contacts the preview CDN when someone presses Play. No download endpoint or original file is proxied. Use the API key for token authentication.
- [Names That Time Forgot](https://coolcode.ca/namesforget/) uses [Geoapify forward geocoding](https://apidocs.geoapify.com/docs/geocoding/forward-geocoding/) for Canadian towns. Only a city, region and rounded point are used. Both town selection and the resulting nearby view need the linked Geoapify and OpenStreetMap credits. The shared minimum spacing is 260 ms.

Deploy only the rebuilt `reference.mjs` as `worker.js` through the existing script content endpoint. Compare the current source to the last reviewed version, verify bindings and the cron before and after, and check all six lookups with the CoolCode origin. To recover, replace only the module with the preceding reviewed version. Retain the health database. During an outage, use the original survey, Wikimedia search and national name index. The separate [Bank of Thailand Statistics collector](https://github.com/jsdyer/datadrawer#readme) uses GitHub Actions and the Data Drawer health file. A saved table cannot clear an API failure.

## Swiss trip updates

CoolCode calculates aggregate counts from the [opentransportdata.swiss GTFS-RT source](https://opentransportdata.swiss/en/cookbook/realtime-prediction-cookbook/gtfs-rt/). This endpoint uses the raw trip update token from tedp_gtfs_rt_plan. Only the initial API request carries authorization. A single HTTPS redirect to a data host receives a fresh set of headers. Protobuf is the production format. The parser skips vehicle and trip identifiers and counts trip update messages, messages with stop information and cancelled trips. A full feed may be empty. No timetable joins are made.

The route shares one atomic minimum interval of 30.5 seconds across ordinary calls and scheduled probes to stay within two requests per rolling minute. It caps ordinary calls at 2,400 per UTC day. The aggregate expires after 30 seconds and is removed from display. A header over five minutes old or more than one minute ahead fails the check. [Terms of use](https://opentransportdata.swiss/en/terms-of-use/)

## Public data contracts

- Swedavia [AirportInfo](https://apideveloper.swedavia.se/content/Using_the_AirportInfo_API_V2.pdf), [FlightInfo](https://apideveloper.swedavia.se/content/Using_the_FlightInfo_API.pdf) and [WaitTime](https://apideveloper.swedavia.se/content/Using_the_WaitTime_API_V2.pdf) v2 cover Stockholm Arlanda in this deployment. Departure dates are UTC and range from yesterday through five days ahead. Checkpoint estimates use the reported observation time. Hide missing or overflowing estimates, negative values and readings older than 15 minutes. Recheck age in the browser at display time. An estimate cannot guarantee boarding. Review [product limits and key rotation](https://apideveloper.swedavia.se/faq).
- [OpenFIGI](https://www.openfigi.com/api/documentation) uses a fixed mapping request. A ticker may have multiple matches. We show up to 50. Exchange and currency filters are optional. No portfolio data or quotes are requested.
- [O*NET Web Services](https://services.onetcenter.org/reference/online/occupation/details/skills) supplies unmodified skill names and standardized importance scores. If a score is missing, the result set is flagged incomplete. Observe the [Web Services licence](https://services.onetcenter.org/help/license_data), declare the registered application, show credit with a link and keep interactive results within that application. No sublicence for republication is provided here.
- [RetroAchievements](https://api-docs.retroachievements.org/v1/get-game-list) supplies public game titles and achievement counts for selected console IDs. Only titles with achievement support are requested. We display at most 1,500 rows per system and indicate a truncated result. The request excludes hashes. No player history, downloads, images or emulator credentials are required.

## Check a failed key

Open [API keys](https://coolcode.ca/admin/#api-keys) and filter by **Key or access problem**. The top card, per-provider rows and verification map use the same hourly observations from the service monitor. Find the exact key name, last attempt and last successful check. Initial Cloudflare setup, rejected credentials, an exhausted quota, a provider outage and a malformed response have different labels. A previous rejection remains visible through a gap or an outage. Only a newer, validated response can clear it.

**Read latest receipts** reads the public status files without sending a sign-in token or spending provider quota. It does not rerun a collector or rewrite the saved report. For repository credentials, use **Collector runs** and run the workflow on main after changing a secret. For Transit Receipt, select the network recheck option to include the daily feeds. For Workers, perform an uncached lookup or wait for the next scheduled probe. **Check GitHub now** in Tool outcomes requests an updated monitor report. The dashboard never needs secret values.

The manifest in `admin/provider-keys.json` lists the tool, provider label, secret name, maximum age in hours and deployment target. Add only monitored integrations. Entries with identical tool, label and deployment form a single check. RTE and WaterNSW each publish two rows with matching successful check times. A partial or inconsistent pair cannot clear a failure. The overview counts one incident per product and identifies missing fields individually. Run `python3 scripts/provider_health.py` for a public read-only snapshot. To test failure handling without affecting deployed secrets, run `python3 -m unittest discover -s tests -p test_provider_health.py` and `node --test tests/provider-health.test.mjs services/provider-apis/*.test.mjs`.
