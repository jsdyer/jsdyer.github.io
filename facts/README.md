# Interesting facts and the data quiz

Search across subjects by tool name, publisher, place or wording on the facts index. The shared strip and the index shuffle visit every available subject before returning to one. Each visit starts a new deck.

The public collection lives at [/facts/](https://coolcode.ca/facts/). Each entry has a stable fragment on its subject page, a calculation, a dated input edition, a CoolCode record and the original publisher. The quiz draws its questions and answers from those same entries. A mixed five-question set visits each available subject before drawing from it again.

## Vancouver’s web archive

[Five questions](https://coolcode.ca/facts/vancouver-web/) and the [format comparison](https://coolcode.ca/archiveweight/) use a single public aggregate from the City of Vancouver Archives, [Archive-It collection 8849](https://archive-it.org/collections/8849), January 2–5, 2019 UTC. The [Field Note](https://coolcode.ca/field-notes/vancouver-web-archive-april-2017/) compares two different denominators for references to April 2017.

Run `python3 -m unittest discover -s tests -p 'test_vancouver_web*.py'` to check answers and evidence offline. To verify the saved edition, compare `facts/inputs/vancouver-web-2019.json` byte for byte with [the pinned Web History summary](https://github.com/jsdyer/webhistory/blob/98687e448bb22ecfe66bd3038056d9fdd6702f81/web/vancouver-crawl.json). Only aggregate data belongs here. Keep archive files, captured material and individual record details local. For a later crawl, create a separate edition and review the time zone, denominators, format labels, hyperlinks and new quiz choices before publishing. Build with `python3 scripts/build.py` and check the quiz, shared fact and explorer on mobile and desktop before publishing via the main Pages workflow.

## Blue Jays and Expos

[Three baseball questions](https://coolcode.ca/facts/ballgames/) use four games from the [Retrosheet regular-season logs](https://www.retrosheet.org/gamelogs/index.html) and two venue rows from the [ballpark directory](https://www.retrosheet.org/ballparks.zip). Open the game in Ballpark Diary to see the inning scores, attendance and starters. The home club and the city hosting the game can differ.

The information used here was obtained free of charge from and is copyrighted by Retrosheet. Interested parties may contact Retrosheet at "www.retrosheet.org".

Run `python3 facts/miners/ballgames.py --check` to verify the saved extract offline. Add `--archive PATH_TO_GL1990_99_ZIP --parks PATH_TO_BALLPARKS_ZIP` to compare the two original files with their reviewed hashes and selected rows. Omit `--check` to regenerate. Review revised source files alongside the Ballpark Diary edition before changing hashes. Keep the earlier input, date the new extract and check the scores, venue aliases, quiz choices and game links together.

## Glaciers and ice caps

[Three glacier questions](https://coolcode.ca/facts/glaciers/) use 65 annual balances from the [February 2026 WGMS release](https://doi.org/10.5904/wgms-fog-2026-02-10). Each link opens Glacier Ledger at the cited edition and year. The water equivalent measures mass change per unit area. Different glaciers can have different survey dates. The 2025 Peyto balance is preliminary.

Run `python3 facts/miners/glaciers.py --check` to reproduce the cards from the saved extract. Add `--archive PATH` with the [original ZIP](https://wgms.ch/downloads/DOI-WGMS-FoG-2026-02-10.zip) to check its digest, units, Canadian site and year selections, and source flags against `data/mass_balance.csv`. To regenerate, omit `--check`. For a new edition, retain this snapshot, check for revised figures and qualifications, and review the comparison years, answer choices, citation and Glacier Ledger links together.

## Canada in charts

Six [Canadian questions](https://coolcode.ca/facts/canada-in-charts/) link to the selected time, town, year or quarter in Data Drawer. They keep their reviewed answers when the underlying series changes. Run `python3 facts/miners/canada-in-charts.py --check` offline. Add `--checkout ../datadrawer` to check the inputs against the pinned archive. For a new edition update the revision, input date, prompts and options together and review the public publisher pairs.

## Inside the charts

Five [Data Drawer questions](https://coolcode.ca/facts/inside-charts/) open specific dates on the interactive charts. The quizzes use a fixed edition so later revisions stay distinguishable. Run `python3 facts/miners/inside-charts.py --check` offline. Add `--checkout ../datadrawer` to reconstruct the extract from the pinned Git revision. For a new edition, review dates, attribution, source links, answers and choices before changing the revision and dated input path. The charts and their controls follow the regular Data Drawer checks independently.

## Data Drawer

The illustrated chart above the game reads /datadrawer/feed/front.json and its SVG files when the section comes into view. Data Drawer publishes these on its own schedule. The homepage builds offline and keeps a local 1700–2025 SILSO illustration, caption and credit in case the feed cannot load. To replace that fallback, copy a reviewed illustration from the Data Drawer build into assets and update the matching dates, links and credit in templates/home-v2.html. Test Another chart, a topic search and the direct link to Guess first on the published homepage.

The homepage game opens one chart each UTC day and visitors can play any of the other questions. The chart, fact cards and quiz share one reviewed file. The normal site build works offline. Guesses stay in the page. Comparing years opens Data Drawer with the two selected years in the URL.

Run `python3 facts/miners/data-drawer.py --check` for the saved edition. Add `--checkout ../datadrawer` to compare both the inputs and the two browser assets to the pinned Git revision. In that revision, `python3 scripts/rounds.py` checks the values against the original rows and hashes. Each plotted sample contains its reporting year, value in the source units and archive hash.

For another edition update REV and EDITION in the miner, point the homepage data-file at the new edition, run the miner with --checkout and without --check, and review the statements, licences, question links, prompts and discovery IDs. Preserve published answers and links when a provider revises a series. The interactive Yearbook follows the latest selected editions. The quiz stays on its stated edition.

## Choose facts for the shared page header

Edit `facts/discovery-ids.json` to rotate the selection. Use an existing reviewed ID once. Pick statements that make sense without their card title, keep each to 160 characters and include each subject. Keep dates, coverage and units in the original finding. When replacing a source edition, review these selections too.

Run `python3 -m unittest discover -s tests -p test_fact_pages.py` and `python3 scripts/build.py`. The build writes `/facts/discovery.json` from those IDs. The shared scripts include up to two cards per subject. Pressing Another once also requests the full reviewed feed. If the request fails, the smaller deck keeps working. The facts library and V2 use the full collections appropriate to each view. Each feed entry contains the original `topic` and `fact`, plus an `href` to the exact evidence card. Check a link in the local preview and publish the hub through its usual Pages workflow. Tools using the shared header pick up the new selection as caches refresh. No separate copy of the text or figures needs editing.

## Reproduce an edition

Run these commands from the hub root with Python 3. The ordinary site build only reads the reviewed JSON in `facts/data/`. Source collection takes place separately.

| Collection | Check the saved facts |
| --- | --- |
| Commons hearings, heritage photos and federal tender notices | Run `python3 facts/miners/december-records.py --check` to check the reviewed cards. Add `--committeereceipt PATH --forgottenplaces PATH --bidwindow PATH` to reproduce and compare the three extracts from pinned Git revisions. For another edition, pin the revisions, use `--write-inputs` with the relevant checkouts, and review the wording against the original transcripts, designations and notice fields. A witness estimate belongs to its hearing date. Tender listings can change or leave the open file. Keep the old extracts and use new identifiers for changed findings. |
| Federal party contributions | Run `python3 facts/miners/party-contributions.py --check` or add `--checkout PATH` for a local Donation Radar checkout of the pinned edition. The miner checks both the national index and the reviewed shard with blank province codes. Recheck grouped labels, year and answer choices before changing editions. |
| Restaurant inspection records | Run `python3 facts/miners/inspections.py --check`. To reproduce the saved totals, build Inspection Trail at `83fa8e19bf9a1e524398b543424cf82842a9adff` with `python3 scripts/build.py` and compare `dist/data/questions.json` with the dated input. Keep new editions separate. |
| Bus predictions and sightings | Run `python3 facts/miners/transit-timing.py --check` offline. Add `--download` or `--checkout PATH` to verify the dated extract against ten pinned Transit Receipt files. Keep the local UTC offsets for these specific December dates. Two predictions can show a revision without establishing an arrival. A nearby GPS report cannot confirm boarding or departure. |
| Canadian IPv4 ranges | Run `python3 facts/miners/ip-ranges.py --check` offline. Add `--checkout PATH` for the pinned ASN Canada checkout. For a new edition, review the source dates, wording, quiz options and DB-IP credit before regenerating. |
| Federal record retention | Run `python3 facts/miners/record-retention.py --check` to fetch the pinned inventory, or add `--checkout PATH` for an offline Government Memory Map checkout. For a new edition, review all five official rules, exceptions and quiz answers before updating the revision and digest. |
| Federal access requests | Run `python3 facts/miners/atip-requests.py --check` offline. Add `--csv PATH` to reconstruct the 30 selected bilingual rows from the exact December 6, 2026 federal CSV. The miner checks both hashes. Review new editions manually because summaries, disclosure decisions and portal availability can change. The cards describe requests and reported outcomes. They do not reproduce released documents. |
| Lighthouse keepers | Run `python3 facts/miners/lightkeepers.py --check` against the dated federal extract. For another edition, compare the national overview with station relocations, verify both signal timings and update the Lightkeeper guide. Save the new extract, update the miner, regenerate without `--check` and review the quiz choices and discovery text. |
| Fees and thresholds | Run `python3 facts/miners/fees.py --check` against the reviewed extract in `facts/inputs/fees-2026-12-06.json`. For another edition, check each linked publisher and calculator, save a new dated extract and revise the miner’s examples, labels, dates and choices. Regenerate without `--check` and review the discovery wording. The saved questions remain tied to their stated periods when calculators update. |
| Canadian rental inflation | `python3 facts/miners/rental-inflation.py --check` with optional `--checkout PATH` to Inflation Basket. |
| Canadian broadband adoption | `python3 facts/miners/broadband.py --check` checks Archive Shelf’s local index and PDF hashes. |
| Canadian exchange memberships | `python3 facts/miners/exchanges.py --check` checks the saved IX Ledger edition. |
| Canadian fire perimeters | `python3 facts/miners/fire-perimeters.py --check` with optional `--checkout PATH` to Fire Footprints. |
| Offshore records and Canadian investment | Run `python3 facts/miners/offshore.py --check` on the saved extract. Add `--checkout PATH` for Offshore Records Atlas or `--download` to verify it against the pinned revision. Review ICIJ roles, dates, coverage, attribution and Statistics Canada vectors separately before updating the edition and regenerating without `--check`. |
| Canadian importers | Run `python3 facts/miners/importers.py --check` for the saved 2024 extract. Add `--checkout PATH` for an Import Trail checkout or `--download` to verify every input against the pinned chapter files. For another edition, review the trade year, revision, descriptions, value groups, quiz choices and discovery text before regenerating without `--check`. |
| Canadian export destinations | `python3 facts/miners/export-markets.py --check` with optional `--checkout PATH` to Export Neighbours. |
| House of Commons divisions | `python3 facts/miners/commons-divisions.py --check` with optional `--checkout PATH` to Vote Record. |
| Shipwrecks, cruise schedules, Canadian holidays, snow depth and weather stations | `python3 facts/miners/coasts.py --check`. This reads a pinned hub revision with Git and downloads the pinned Weather Archive inventory. For an offline check, pass `--checkout PATH` for that hub revision and `--weather PATH` for that Weather Archive revision. |
| Nova Scotia bridge inspections | `python3 facts/miners/bridges.py --check` with optional `--checkout PATH` to Bridge Ledger. |
| Canadian trademark histories | `python3 facts/miners/mark-histories.py --check` with optional `--checkout PATH` for `trademarktrail`. |
| Canadian species at risk | `python3 facts/miners/species-ranges.py --check` with optional `--checkout PATH` for `saraatlas`. |
| Internet during Canadian storms | Run `python3 facts/miners/storm-internet.py --check` with optional `--checkout PATH` for Grid Dark. The miner verifies the pinned file and matches IODA hours to the linked Nova Scotia Power and BC Hydro updates. For a new edition, review the local times, coverage, utility counts and quiz choices before changing the revision and digest and regenerating without `--check`. |
| Canadian internet paths | `python3 facts/miners/internet-paths.py --check` with optional `--checkout PATH` for `atlas-canada`. |
| Canadian product labels | `python3 facts/miners/product-origins.py --check` with optional `--checkout PATH` for `maplelabel`. |
| Industrial release reports | `python3 facts/miners/release-records.py --check` with optional `--checkout PATH` for `pollutantledger`. |
| Fediverse networks | `python3 facts/miners/fediverse.py --check` with optional `--checkout PATH` for `fedifootprint`. |
| JavaScript package releases | `python3 facts/miners/npm-releases.py --check` with optional `--checkout PATH` for `packagepulse`. |
| Halifax beach sampling | `python3 facts/miners/beach-stations.py --check` with optional `--checkout PATH` for `beachsheet`. |
| Recycling drop-offs | `python3 facts/miners/recycling.py --check` with optional `--checkout PATH` for `depotfinder`. |
| Canadian crude oil exports | `python3 facts/miners/oil-exports.py --check` with optional `--checkout PATH` for `pipepulse`. |
| Internet routing history | `python3 facts/miners/route-history.py --check` with optional `--checkout PATH` for `routearchaeologist`. |
| Nova Scotia inspection documents | `python3 facts/miners/pdf-evidence.py --check` with Poppler pdftotext and optional `--pdf PATH` for the original disclosure. |
| Linux download times | `python3 facts/miners/linux-images.py --check` with optional `--checkout PATH` for `openseed`. |
| Langley MPs in the House of Commons | `python3 facts/miners/langley-votes.py --check` with optional `--checkout PATH` for Vote Record. Compare the linked House divisions before changing the pinned edition. |
| The Orion Nebula | `python3 facts/miners/orion.py --check` reads the reviewed `connections/orion/samples.json`. Recreate those samples with `node scripts/orion_samples.mjs ../skygeometry` from the hub root using the reviewed Sky Geometry checkout. Review any changed coordinates, UTC offsets, links and quiz answers before updating the digest. |
| Early web archives | `python3 facts/miners/early-web.py --check` with optional `--checkout PATH` for `ghostlinks`. |
| Gravitational waves | `python3 facts/miners/gravitational-waves.py --check` with optional `--checkout PATH` for `chirproom`. Requires Python 3.10 or later. |
| Federal record requests | `python3 facts/miners/copy-requests.py --check` with optional `--checkout PATH` for `atippopularity`. |
| Federal elections | `python3 facts/miners/elections.py --check` with optional `--checkout PATH` to Ballot History. |
| Halifax lakes | `python3 facts/miners/lakes.py --check` with optional `--checkout PATH` to Lake Profiles. |
| Museums and heritage | `python3 facts/miners/museums.py --check` with optional `--checkout PATH` to Museum Atlas. |
| Canadian music | `python3 facts/miners/music.py --check` with optional `--checkout PATH` to CanCon Atlas. |
| Earthquakes | `python3 facts/miners/quakes.py --check` with optional `--checkout PATH` to Quake Echo. |
| Solar energy | `python3 facts/miners/sunlight.py --check` with optional `--checkout PATH` to Sun Ledger. |
| Dalhousie engineering grants | `python3 facts/miners/research-awards.py --check` with optional `--checkout PATH` to Research Grants. Verify each award link against its fiscal year and application ID. |
| Canadian labour assessments | `python3 facts/miners/lmia.py --check` with optional `--checkout PATH` to LMIA Trail. |
| Money services registrations | `python3 facts/miners/msb.py --check` with optional `--checkout PATH` to Registration Check. |
| Langley business licences | `python3 facts/miners/langley.py --check` with optional `--checkout PATH` to Langley Trades. |
| Nova Scotia police reports | `python3 facts/miners/police-reports.py --check` with optional `--checkout PATH` to Violation Sheet. |
| Canadian impact structures | `python3 facts/miners/impact-structures.py --check` with optional `--checkout PATH` to Crater Shelf. |
| Federal bill timelines | `python3 facts/miners/bill-times.py --check` with optional `--checkout PATH` to Bill Clock. |
| Flu and RSV test results | `python3 facts/miners/virus-peaks.py --check` with optional `--checkout PATH` to Respiratory Seasons. |
| Government homepage requests | `python3 facts/miners/homepage-requests.py --check` with optional `--checkout PATH` to Gov Tracker Census. |
| Federal land listings | `python3 facts/miners/land-listings.py --check` with optional `--checkout PATH` to Surplus Crown. |
| Population by age | `python3 facts/miners/ages.py --check` with optional `--checkout PATH` to Census Lens. |
| Asteroid flybys | Run `python3 facts/miners/flybys.py --check` offline. Add `--checkout PATH` to verify the extract against a Flyby Files checkout at `92c00539b6ae7980590281d7473a6611ac6b3f5f`. For a new edition, review the linked observatory accounts and dates, update the revision, file hashes, filename, examples and quiz choices, then regenerate with `--checkout PATH` and review the diff. |
| Aviation reports | Run `python3 facts/miners/aviation-reports.py --check` against the saved extract. Add `--shard PATH` to verify it against the pinned Strange Skies `data/records-2025.json.gz`. For another edition, update the decompressed SHA-256, edition dates and filename, regenerate with `--shard`, and review the answers and links. |
| Airport traffic | `python3 facts/miners/airports.py --check` with optional `--checkout PATH` to Terminal Pulse. |
| Canada.ca traffic | Run `python3 facts/miners/canada-ca.py --check`. The saved input contains the group, label and raw monthly counts for selected rows from the December 4 Canada.ca Pulse edition. For a new period, save a new dated extract from `/canadaanalytics/data/pulse.json`, retain the original source fields and review the periods, wording, links and quiz choices. |
| Federal paper cheques | `python3 facts/miners/cheques.py --check` with optional `--checkout PATH` to Paper Cheque Trail. |
| Fireballs | `python3 facts/miners/fireballs.py --check` with optional `--checkout PATH` to Fireball Ledger. |
| Given names | `python3 facts/miners/names.py --check` with optional `--checkout PATH` to Name Waves. |
| Parks and historic sites | `python3 facts/miners/parks.py --check` with optional `--checkout PATH` to Park Visits. |
| Historic schools | `python3 facts/miners/schools.py --check` with optional `--checkout PATH` to Schoolhouse Ledger. |
| Canadian postal history | `python3 facts/miners/postmarks.py --check` with optional `--checkout PATH` to Postmark Places. |
| Municipal public art | `python3 facts/miners/publicart.py --check` with optional `--checkout PATH` to Public Art Atlas. |
| Pacific herring | `python3 facts/miners/herring.py --check` with optional `--checkout PATH` to Herring Shore. |
| Fungi observations | `python3 facts/miners/fungi.py --check` with optional `--checkout PATH` to Mushroom Calendar. |
| Undergraduate tuition | `python3 facts/miners/tuition.py --check` with optional `--checkout PATH` to Tuition Trail. |
| Restaurants and lodging | `python3 facts/miners/hospitality.py --check` with optional `--checkout PATH` to Business Bench. |
| Winter roads | `python3 facts/miners/winterroads.py --check` with optional `--snapshot FILE` for the pinned history.json. |
| Metro Vancouver buses | `python3 facts/miners/buses.py --check` with optional `--snapshot FILE` for the pinned loads.json. |
| Toronto maps | `python3 facts/miners/toronto-maps.py --check` with optional `--checkout PATH` to Toronto Fire Plates. Compare the marked details with the scans when changing editions. |
| Early Canadian internet | `python3 facts/miners/early-internet.py --check` with optional `--checkout PATH` to FreeNet Echo. |
| Prairie grain | `python3 facts/miners/grain.py --check`. Use `--csv FILE` with the original 2024–25 Canadian Grain Commission CSV for an offline check. |
| Coastal lights | `python3 facts/miners/lights.py --check`. Use `--checkout PATH` with a Lightkeeper repository containing the pinned revision for an offline check. |
| Canal engineering | `python3 facts/miners/locks.py --check`. Use `--snapshot FILE` with Lock Profile’s pinned `web/data/route.json` for an offline check. |
| Pacific salmon | `python3 facts/miners/salmon.py --check`. Use `--checkout PATH` with the Salmon Lines repository containing its pinned snapshot for an offline check. |
| Exoplanets | `python3 facts/miners/space.py --check`. Use `--checkout PATH` with a Planet Papers repository containing the pinned revisions for an offline check. |
| House of Commons debates | `python3 facts/miners/hansard.py --check` with optional `--checkout PATH` to Hansard Lines. |
| Airport forecast accuracy | `python3 facts/miners/forecast.py --check` with optional `--checkout PATH` to Forecast Receipt. |
| Remarkable weather days | Run `python3 facts/miners/weather-events.py --check` against the dated ECCC cells. Add `--verify-source` to recheck each date, station, value and flag. Review the wording, arithmetic and quiz choices together if readings change. |
| Weather | `python3 facts/miners/weather.py --check`. Use `--checkout PATH` with a Weather Archive repository containing the pinned revision for an offline check. |
| Border waits | `python3 facts/miners/border-waits.py --check` with optional `--checkout PATH` to `borderpulse`. |
| Felt | `python3 facts/miners/felt.py --check` with optional `--checkout PATH` to `quakeecho`. |
| Flight decisions | `python3 facts/miners/flight-decisions.py --check` with optional `--checkout PATH` to `sameflight`. |
| Fountains | `python3 facts/miners/fountains.py --check` with optional `--checkout PATH` to `lastrefill`. |
| Power | `python3 facts/miners/power.py --check` with optional `--checkout PATH` to `gridpulse`. |
| Land | `python3 facts/miners/land.py --check` with optional `--checkout PATH` to `surplus-crown`. |
| Properties | `python3 facts/miners/properties.py --check` with optional `--checkout PATH` to `federal-property-atlas`. |
| Marine claims | `python3 facts/miners/marine-claims.py --check` with optional `--checkout PATH` to `spillledger`. |
| Federal sites | `python3 facts/miners/federal-sites.py --check` with optional `--checkout PATH` to `toxic-ground`. |
| Road reports | `python3 facts/miners/road-reports.py --check` with optional `--checkout PATH` to `roadpulse`. |
| Grocery prices | `python3 facts/miners/prices.py --check` uses the saved month in `facts/inputs/`. Add `--verify-source` to compare its cells with Statistics Canada. |

To review a new edition, update that miner’s input reference, run it without `--check` and inspect the changed facts and answer choices together. Keep existing fact IDs when the identity and scope of a finding are the same. Give a different period or comparison a new ID if an earlier quiz or citation would otherwise change meaning. The generator in `scripts/fact_pages.py` validates the bank and builds its public pages, permalink targets and quiz data with `python3 scripts/build.py`.

## What an answer proves

The coastal collections keep their December 2026 input links pinned even when the linked tools refresh. For a new edition, review the two revision constants in `coasts.py`. Check the original schedule editions, names, dates, calculations and quiz wording before replacing the reviewed files. Cruise times describe plans, shipwreck entries include vessels that survived, and each weather station’s date range can contain gaps.

The grain comparisons use reported shipping-point deliveries, with the province, commodity and crop year specified in the finding. The weather comparisons use the station dates and measurement coverage stated on the card. The exoplanet comparisons refer to measurements in the named Planet Papers snapshot. A coastal-light cycle sums the published on/off intervals, while a geographic ranking uses only entries that have the requested measurement. The price comparisons use the same reference month and item sizes. Wherever a tool can show newer data, the saved edition is the reference for the answer.

The canal comparisons follow Parks Canada’s charted distances and identify which stations are on the main route or a branch. The salmon comparisons use Fisheries and Oceans Canada’s natural adult spawner estimates for a named population and waterbody. An unreported survey year is distinct from a reported estimate of zero.


Observation counts describe what people recorded. Survey coverage, dates and place boundaries matter when comparing them. Transit boardings can count one rider more than once. Each business comparison identifies its reporting band. Historical maps and documents also support questions about words or landmarks. For those cards, follow the evidence to the exact page or plate to check the reading.

To feature subjects on the facts index, edit `SPOTLIGHT` in `scripts/fact_pages.py`. A task in `data/topics.json` can name a reviewed `fact` ID from that tool. The guide displays its question with an expandable answer, evidence and quiz links. Its subject page links back to the guide. Changing the source record updates both pages on the next build.

## The Curiosity Cabinet

The public index at `/facts/try/` leads to fourteen short experiences. Each has a canonical HTML page, a worked example without JavaScript, a link to the underlying tool and a way to check the source. The covers are illustrations. Each experience loads only its own script and measurements. The four Name Waves examples are saved locally. Other spellings load published files from Name Waves when requested. Shared name links include the selected name and year in the fragment.

The name print leaves years without comparable counts blank, including suppressed and conflicting records. The slider can inspect every year. Previous and next count skip gaps. Nova Scotia publishes annual top 20 lists by sex, so the print gives the number of appearances and the latest listed count. When refreshing this source, check that the top 20 rule still applies and verify the Jeffrey example in `tests/curiosity_browser.py`.

Edit titles, introductions, topic connections and tool routes in `scripts/curiosity.py`. The first six entries appear on the homepage and the facts shelf. All entries appear on the Cabinet index, in search, in The Feed and in the shared links on their own tools. Put each new key into one activity group in `COLLECTIONS`. The Surprise me button chooses within the active group. Public stories enter the ordinary facts sitemap automatically. Individual renderers live in `scripts/try_*.py`, with controls and styles under `assets/try-*`.

### New exhibits from Canadian tools

| Exhibit | What to try | How to interpret the result |
| --- | --- | --- |
| [The night December had 32 days](https://coolcode.ca/facts/try/midnight/) | Convert two marine forecasts and test a leap year. | Distinguish archived time fields from February practice cases. |
| [Five Mondays, one eclipse](https://coolcode.ca/facts/try/eclipse/) | Spot April 8 with the dates hidden. | Compare the next hour with the other Mondays and change the series to demand. |
| [Frame the space station](https://coolcode.ca/facts/try/exposure/) | Shoot for a trail filling 80% of the height with both ends visible. | Nightfinder models one December 2026 pass over Langley. The background stars are illustrative. |
| [The postmark that moved overnight](https://coolcode.ca/facts/try/postmark/) | Match the Langley Prairie postmark across May 15 and 16, 1911. | The envelopes illustrate dated office histories. They are reconstructions. |
| [Will these two streams meet?](https://coolcode.ca/facts/try/confluence/) | Trace Yorkson Creek and Salmon River on their way to the Fraser. | The eight rounds use mapped shared reaches or distinct known outlets. |
| [Play spring by ear](https://coolcode.ca/facts/try/spring/) | Order four signs of spring and listen to the intervals. | Volunteer records supply the median dates. Equal dates sound together. |
| [Two wells, one drill](https://coolcode.ca/facts/try/drill/) | Find the same depth that satisfies both targets. | The strips describe individual drilling records, with each log’s material labels. |
| [Who booked further ahead?](https://coolcode.ca/facts/try/camping/) | Compare campers at two Nova Scotia parks over a long weekend. | The median booking lead covers successful reservations for Friday and Saturday arrivals. It cannot show availability. |

The six activities use a saved edition of their underlying tools. The exposure miner needs Node to regenerate the orbital samples. Controls and saved examples run locally in the visitor’s browser. Run the browser checks for each new story from `tests/curiosity_browser.py` as part of the full browser suite.

To reproduce the saved editions, run these from the hub root. Omit the checkout option to read the pinned GitHub edition directly.

```sh
python3 facts/miners/try_exposure.py --checkout ../nightfinder --check
python3 facts/miners/try_postmark.py --checkout ../postmarkplaces --check
python3 facts/miners/try_confluence.py --checkout ../watershedjourney --check
python3 facts/miners/try_spring.py --checkout ../springclock --check
python3 facts/miners/try_drill.py --checkout ../welllayers --check
python3 facts/miners/try_camping.py --checkout ../campcalendar --check
python3 facts/miners/try_sunlight.py --checkout ../sunledger --check
python3 facts/miners/try_names.py --checkout ../namewaves --check
python3 facts/miners/try_votes.py --checkout ../ballothistory --check
python3 facts/miners/try_lake.py --checkout ../lakeprofiles --check
python3 facts/miners/exchanges.py --check
python3 facts/miners/broadband.py --check
```

For a new edition, review the upstream changes, update the miner's revision and checks, regenerate without `--check` and inspect the new file under `facts/experiences/`. Check the worked examples, printed output and shared links against the tool before publishing. Run `python3 scripts/build.py` and `python3 tests/browser_smoke.py` with Playwright Chromium installed. Commit the reviewed inputs and code together. The existing main branch Pages workflow publishes the hub and shared includes. No extra database or schedule is required.


For a newer exchange edition, copy the reviewed IX Ledger `web/data/YYYY-MM-DD.json` into `facts/experiences/exchanges.json`. Update the pinned revision, date, digest, source URL, worked examples and checks. Review the shared networks by ASN. Directory membership alone cannot establish where traffic went. For broadband, check the survey population and age cutoffs before comparing new years.

After changing a story title or its SVG cover, run `python3 scripts/render_story_previews.py` with Playwright Chromium installed. Inspect and commit the resulting `assets/cab-*.png` social previews.

## Questions worth asking

Use `prompts.json` for an alternative question about an existing fact. Use
`answers.json` for a longer explanation with its own permanent page. Keep the
slug stable. Write a first paragraph that answers the question on its own,
then give a concrete example, limits and primary sources. Record the actual
review date and recheck time-sensitive figures and eligibility rules before
changing it. The first tool supplies the icon. List other relevant tool IDs
for discovery, optional search aliases and optional `explore` pairs of link
text and site paths for specific examples.

The build generates the index, individual pages, sitemap entries, finder
results and tool suggestions together. For an interactive example define
the fields and assumptions in scripts/public_questions.py, add its calculation
to assets/question-models.mjs and cover it in tests/question-models.test.mjs.
Keep the answer and source links usable without scripting. Run scripts/build.py,
the Node tests and tests/browser_smoke.py before publishing.

### Canadian visa and permit estimates

Run `python facts/miners/processing-times.py` to verify the saved two-edition comparison offline.
To rebuild it, pass `--source /path/to/processinghistory` at commit
`0c709057b5278853512669b153415280a84c10b4`. The extract records the source URLs,
capture times and hashes. The quiz and Field Note compare only numbered pairs for
each program. Each application location counts once regardless of application volume.

## Science Arcade and economic history

The December 9 collection adds four worked demonstrations and four historical comparisons. Each card links a pinned input revision and a live experiment or chart. For a new edition, replay the two linked settings or open the two monthly observations, recompute the stated result, and check the model assumptions and attribution. Keep a small selection in discovery-ids.json to limit the shared download. All eight cards remain in the full quiz and topic pages.

## December 18 field examples

[Five things to try](https://coolcode.ca/facts/five-to-try/) follows the lighthouse photograph, Argyle interchange, refrigerator, GameCube and Lower Fort Garry examples. Check those against the linked model settings, handbook and source pages when a revision changes. The repair is fictional and the guide to the fort establishes a location only.

[Counting public records](https://coolcode.ca/facts/public-snapshots/), [Roads, signals and crossings](https://coolcode.ca/facts/travel-records/) and [Nunavut food prices](https://coolcode.ca/facts/nunavut-basket/) use dated editions. Each evidence panel links its pinned tool input. Keep Alberta inspection overlap at province level, retain differences in published and summed figures and never use the historical light descriptions for navigation.

[Five comparisons](https://coolcode.ca/facts/five-comparisons/) uses rain observations, stellar spectra, Canada Day temperatures and two fictional exercises. Run `python3 tests/test_december_fact_sets.py` for the answer checks. To check the pinned data and examples against the linked Git revisions, add `--workspace ..` with sibling checkouts of rainbarrel, plaskettplates, decadebox, hardwarebench, moneyplayground, carecompass, licencestreets, servicepromise, roadpulse, borderpulse, lightkeeper, broadbandatlas and priceatlas. The Margaretsville comparison checks the documented 1.5 km example. Its full road geometry remains in Broadband Atlas. Nunavut evidence links go directly to the original workbooks. Copyright © Government of Nunavut. [Reproduction terms](https://www.gov.nu.ca/en/copyright) apply.

## Four model stars

[Four model stars](https://coolcode.ca/facts/four-stars/) uses the January 1, 2027 [Science Arcade spectra](https://coolcode.ca/sciencearcade/four-stars/) generated with [ChromaStar](https://openstars.smu.ca/ChromaStarSVG/ChromaStarGas.html) by Dr. Ian Short, Saint Mary’s University. The four models use solar composition and one solar mass. The small input file keeps each window’s peak sample and the original pairs bracketing the chosen wavelengths. Convert both logged columns back to physical units before interpolating. The 700 nm question compares surface flux per unit wavelength before each curve gets its own scale.

Run `python3 facts/miners/four-stars.py --check` and `python3 tests/test_four_stars_facts.py` offline. Add `--checkout ../sciencearcade` to the miner command to check both pinned modules and reconstruct the extract with Node. For another edition, review the model settings, cursor links and quiz choices, revise the date, revision and hashes in the miner and regenerate with the checkout option and no `--check`. Verify the displayed percentages and exported CSV, keep the earlier input available, then publish through the normal catalogue build.

## New Year clocks and electricity curves

Reproduce all ten clock and electricity cards offline with `python3 facts/miners/clock_and_eclipse.py --check`. To check the original records, supply `--buoybench ../buoybench --ieso ../ieso` as well. Fetch the Buoy Bench revision specified by `REV` and save the two IESO downloads at the first two URLs in `facts/inputs/eclipse-hour.json` as `hourly.xml` and `demand.csv`. Omit `--check` only when deliberately refreshing the saved edition. Review hash changes, field names, hour labels and both games before committing. Compare all 50 overlapping hours to the 120-row Data Drawer file at `web/new-charts/eclipse/april.csv`.

The homepage quiz in `scripts/preview_shelves.py` and both games read the same extracts as the facts. The electricity plots use Ontario demand and grid-connected solar. The comparison cannot isolate lost generation on local distribution systems. The clock activity uses the offset in each saved file. February exercises use simulated local times.

Regenerate social images with `python3 scripts/render_story_previews.py` and check the catalogue, unit tests, built sitemap and browser checks described in the repository guide. Push to main for the Pages release and confirm the live exhibits, archived XML links, Field Note and Data Drawer routes. The homepage links to each puzzle below the visual selector. No scheduled collector is required for these pinned historical examples.
