# Where browser tools get their answers

A successful page load can hide a failed lookup. Inspection Trail can still show saved Toronto records when the Nova Scotia search fails. Label Compare can open normally when Open Food Facts fails. Open Food Facts runs directly in the browser. The separate optional NutriGraphAPI check uses the shared Worker.

This review covers the main data interactions in the [catalogue](../data/tools.json), including optional lookups. On 4 December 2026 we reviewed the live and mixed entries, plus two exceptions found in other modes. Evidence comes from tool guides, public entry pages, first-party scripts and the [gateway handlers](../services/cloudflare-visitor/). This is a routing inventory. It makes no uptime claim.

- **Shared Worker** names the route group or comma-separated groups under `/api/`. An incident there may come from the adapter, an upstream service or an intermediate relay. Check the actual response and whether a fallback was served.
- **Browser lookup** names representative sources called outside that Worker, including other CoolCode services. A server check can succeed even when browsers cannot read the response. For important flows, exercise the UI from the deployed origin with a fixed public example and assert a meaningful result. Keep private inputs, uploads, visitor-selected destinations and paid operations out of routine checks.
- **Two dashes** mean we found no primary live data lookup in the reviewed flow. Saved data can still go stale. Keep checking the published capture dates and the jobs that produce them. A tool can use both saved data and a live lookup.
- **Unreviewed** tools appear in the JSON report. Catalogue modes describe how a tool works and can miss optional live calls. Generic visitor events, outbound links, ordinary map tiles, media playback, embeds, CDN assets and site features outside the catalogue are outside this review. Dynamically configured providers and secondary pages can be missed.

On 7 December we checked the new browser lookups in Maple Hosting and NASA Overhead. Both keep their saved data available when the optional lookup fails.
On 12 December we checked the Radar Scenes water explorer in a browser. Its five dated examples load locally. The live search and refresh use three read-only Worker routes for Digital Earth Africa.

See [scheduled service checks](external-checks.md) for active coverage. Adding a row here does not start traffic or send reports.

## Maintain and check the inventory

From the homepage repository run `python3 scripts/audit_live_dependencies.py` for totals or add `--json` for all browser tools, review status and catalogue freshness probe counts. Both run offline and fail on missing live/mixed reviews, invalid rows or disagreement with the Worker’s monitored route groups. They cannot detect an independent app changing providers by themselves.

When adding a tool or changing its data sources, follow the public page’s script imports and configuration to the actual request. Check whether it reads a published file, uses the shared Worker or calls another service. Include secondary searches and fallbacks. Keep provider names here, omit queries and visitor data, and update the table between the markers. For a new shared route, review the Worker logging allowlist as well. For a browser lookup, decide whether a stable public sample, an occasional manual check or a browser test is appropriate. Recheck after deployment.

<!-- routes:start -->
| Tool ID | Shared Worker | Browser lookup | Reviewed flow |
| --- | --- | --- | --- |
| abuse-kit | - | DNS, RDAP, RIPEstat | Optional enrichment |
| accessreceipt | - | - | Saved results and local imports |
| accountcheck | - | - | Rate differences, fee waivers, plan terms and monthly usage stay in the calculator. |
| afterthevote | - | - | Curated Vancouver votes and dated evidence with local search. |
| aidatlas | - | - | The coverage view compares saved Canadian aid activity counts with dated IATI Datastore counts. |
| airpair | - | Open-Meteo, Environment and Climate Change Canada (MSC GeoMet) | Optional forecasts and ERA5 wind at a public monitor. Check AQHI requests observations and forecasts by public reporting area from aqhi-observations-realtime and aqhi-forecasts-realtime. The place list, NAPS, Fire M3, the Taiwan MOENV comparison with Langley and Washington ZIP lookup use saved files. Read current US conditions on AirNow. |
| analogbench | - | - | The guide matches tape formats, console revisions and signal paths. Manuals open on request. |
| apiarchaeology | - | - | Archived examples and local imports |
| arcadechronicle | - | RetroAchievements via Reference Worker | Local clues filter a catalogue of arcade machine specifications. Source manuals open on request. Pinball Years uses curated lists or a local CSV. Achievement Atlas — Local examples and progress work without an account. Load a console list from RetroAchievements on request. |
| arttimeline | arttimeline | Met, Art Institute of Chicago, Cleveland Museum of Art | The Worker searches Harvard Art Museums. Images open at Harvard. Colour matching uses the saved Chicago index on this device. |
| atlanticdial | - | - | Saved station guide, playback excluded |
| atlas-canada | - | RIPE Atlas | Optional probe details alongside saved routes |
| backbonecompare | - | RIPEstat, PeeringDB | Network details |
| ballparkdiary | - | - | Game searches and scorecards use saved Retrosheet logs and ballpark records. Division standings use a second static file of regular-season results. Eligible game dates link to Chart Time Machine. |
| bankfamily | - | - | Saved OSFI names, CDIC member failures, selected Canadian name changes and FDIC failures. External checks open by choice. |
| bankrates | - | - | Published Bank of Canada series and three Bank of Thailand checks covering policy, loans and deposits. |
| bbsatlas | - | - | FidoNet and Usenet comparisons use saved directories and proposal results. |
| benchmarkwalk | - | OpenStreetMap | The MASCOT search, field list and distance plot use a local edition. Opening the optional street map requests tiles for the displayed area. |
| bookgraveyard | - | Open Library, HathiTrust, PoetryDB, Seattle Public Library | Book and poetry searches. A submitted title or creator can query Seattle checkouts. The adaptation examples and Gutenberg catalogue are saved. |
| breachledger | - | - | Searches the saved Canadian notice index locally. Official notices and school directories open by choice. |
| browserreceipt | browserreceipt | Separate DNS check service | Optional connection check uses Worker |
| budgetmirror | - | - | Published spending tables |
| carbench | - | NHTSA | Check US recall campaigns for a selected model year, make and model. Canadian and US fuel data are saved separately. |
| cardchronicle | - | - | Compares a saved set list on the device. Links to MTGJSON open on request. |
| cardreceipt | - | - | Local examples and visitor-entered terms drive the rewards, fee and interest comparisons, including the monthly spending calendar. |
| ccts-ledger | - | - | Canadian reports and saved Australian TIO and US FCC figures. Source links open by choice. |
| census-lens | - | - | Canadian profiles, Statistics Poland municipal age counts and Japanese e-Stat census figures use saved editions. Official records open on request. |
| certtrail | - | crt.sh | Certificate records |
| channelqueue | channelqueue | - | YouTube |
| chargegaps | - | - | Langley compares saved Open Charge Map API and country editions by ID. AFDC counts stay separate. Distances and filters run locally. |
| chartwatch | chartwatch | - | Current Apple storefront, TMDB and Open Library charts. Canada Pulse and ListenBrainz weeks load from saved files. |
| chordsteps | - | - | Reviewed Open Guitar Chords voicings and fret positions are bundled with the page. Practice and playback run in the tab. |
| cinematrail | - | - | Filters an edited list of cinemas. Visitors open external screening calendars directly. |
| circuitbench | - | - | Component values, voltage calculations and circuit drawings stay in the browser. |
| civiclookup | - | Open North Represent | Representative search |
| collectorcatalogue | mintmarks | - | Collector Catalogue and Mint Marks share optional Numista searches, temporary detail previews and the existing Mint Marks quota. Only a chosen reference link enters the local inventory. Brick Timeline compares selected LEGO sets and reads optional CSV or gzip files locally. |
| commonslens | - | Wikimedia Commons, Reference Worker (Freesound) | Search Commons or request CC0 audio. Playback contacts the Freesound CDN on demand. |
| courtclock | - | Reference Worker (CanLII) | The optional court directory is filtered locally, separate from the Statistics Canada survey. |
| corporateghosts | corporateghosts | BC OrgBook | Worker handles federal detail. Nova Scotia co-operatives use saved data |
| datasetexplorer | datasetexplorer | Open Government Canada, CKAN, Socrata, Opendatasoft, udata | Compare open data catalogues in the browser. US Data.gov search uses the Worker. The Singapore selection uses a daily metadata snapshot. |
| decadebox | - | - | Looks up the day in a saved Canadian edition and runs a dial-up transfer estimate locally. |
| dependencyxray | - | Package metadata, OSV | Package details |
| dincompare | - | Health Canada | Drug records |
| distropilot | distropilot | - | Repology project lookup |
| dnslens | - | Google, Cloudflare, RDAP | DNS and registration records |
| donairafterdark | - | - | Dated donair and clam menu records. Personal quotes stay in the browser. |
| dockdiary | - | CityBikes | Bike station status |
| domain-biography | domain-biography | RDAP, crt.sh | Worker handles archive lookup |
| drifttracks | - | - | Replays archived buoy positions on a local coastline map and computes distances in the browser. |
| drivecohort | - | - | Saved Backblaze records and local imports |
| edge-map | - | Cloudflare | Map requests and Colo Check timing runs |
| eventradar | - | Has Things | City feeds alongside saved listings |
| federalcompetitions | - | - | Saved Public Service Commission files. Comparison runs in the browser. |
| feedharbour | feedharbour | - | Feed retrieval |
| ferryrecord | - | Community BC Ferries API | Optional sailing lookup, including the four directions between Metro Vancouver and Nanaimo. Planning uses example or entered times until a visitor selects a departure. |
| foodlicence | - | - | Provincial snapshot and local CSV. Submitting the federal form opens the CFIA registry. |
| formatshift | - | MusicBrainz | Release search. Tape Change uses a local Statistics Canada series. Streaming History uses a saved timeline of service launches and transfers. |
| fossilneighbours | - | Macrostrat | Compare rock units with saved fossil ages |
| fuelwindow | - | - | The Canadian price series and NSW FuelCheck station prices use saved files. Australian station searches and fill estimates run locally. |
| fxreceipt | - | Bank of Canada, Frankfurter | The separate baht calculator reads a dated Bank of Thailand summary. All round trips run locally. |
| gateclock | - | Swedavia and Schiphol Public Flight API via the mobility Worker | Boarding estimates run locally. Canadian checkpoints link to CATSA for travellers to enter their own wait ranges. Check departures and queues at Stockholm Arlanda or look up one Amsterdam Schiphol flight on request. Schiphol results clear after five minutes. |
| gearautopsy | - | Internet Archive | Manual Shelf searches the archive only when requested. The device index and selected manual pages are saved locally. |
| ghostlinks | - | Internet Archive | Archive availability and optional link checks |
| glacierledger | - | - | Searches the local WGMS edition. The original publication and archive open by choice. |
| govgrade | govgrade | - | Visitor lookups for phone LCP history alongside the saved weekly directory |
| gridpulse | - | NESO Carbon Intensity | Compare British half-hour regional forecasts and generation mixes. Replay saved Canadian generation, monthly exchanges and five hourly New Brunswick connections. |
| halifaxnext | halifaxnext | - | Halifax Transit realtime |
| halifaxtimelens | - | NRCan, Halifax ArcGIS | Historical imagery is the main result |
| harbournow | - | Separate CoolCode harbour service | VPS collects AIS observations |
| hardwarebench | - | - | Parses benchmark files and compares job times and measured power on this device. |
| harvestcompare | - | NRCan GeoNames, Agriculture and Agri-Food Canada Annual Crop Inventory | Search a Canadian location and read annual crop pixels. Regional trends and sample fields use saved editions. |
| hauntatlas | - | - | Reviewed stories and historical evidence are included locally. Open archival links on request. |
| headlinevault | newspapers, headlinevault | Google Books Ngram Viewer | Library of Congress including Oddities, Trove and weekly U.S. Media Cloud counts. Word Timeline opens a custom Google Books chart only on request. |
| holidayclock | - | OpenHolidays | Compare school breaks and public holidays. Canadian and UK calendars are saved separately. |
| hosted-where | - | - | Dated hosting records |
| housing-pulse | - | HM Land Registry Price Paid Data | A submitted postcode or street and town goes directly to HM Land Registry. Saved examples omit street addresses. |
| inflation-basket | - | - | Saved Statistics Canada and INEGI monthly indexes. Spending inputs and comparisons stay in the browser. |
| inspectiontrail | inspectiontrail | - | Nova Scotia search and reports. Toronto uses saved data |
| ipsnapshot | - | InternetDB | Public IP records. GreyNoise and VirusTotal open only as external links. |
| jobadcompare | - | O*NET via Reference Worker | Saved Job Bank aggregates and local ad parsing. Skill Overlap — Compare the saved O*NET edition locally. Check one job against O*NET Web Services on request. |
| lastrefill | - | - | Saved Vancouver amenities and local routes |
| lostcode | - | Software Heritage | Public origin search. A separate weekly authenticated check writes federal archive coverage. |
| mapeditions | - | OCUL Scholars Portal | Browse the saved index and local comparisons. Additional Ontario topographic scans and original sheets come from the collection. |
| maplegarage | - | NHTSA vPIC | Compare US model years by make ID alongside the Canadian assembly collection. |
| maplehosting | - | Google Public DNS, RIPEstat | Optional domain, routed block and network comparison with the monthly sample |
| maplephish | - | - | Saved summaries and local imports |
| marinenames | - | World Register of Marine Species, OBIS, Open-Meteo | Species names, place search and annual presence records |
| maplelabel | labelcompare | Open Food Facts | Label Compare checks barcodes on demand. Its optional NutriGraphAPI request uses the existing Worker route. The dated starter labels are refreshed by hand, separately from monthly product checks. |
| marketshadows | - | OpenFIGI via Reference Worker | The fixed Robintrack replay loads daily counts from this site. Visitor-supplied CIRO reports stay in the browser. Ticker Check uses saved cross-listings or an optional ticker lookup. |
| marketweekend | - | - | Market hours and closures use saved calendars. Vendor comparisons use archived Meadow Trove fees. Filtering and sales calculations stay in the browser. |
| measurebench | measurebench | - | Optional Wolfram Alpha short answer, fetched on each request without caching. Results link to Wolfram Alpha. |
| measuredhere | - | - | Weekly IERS Earth rotation updates and fixed observation examples use same-site data. Dates and anniversary comparisons stay in the browser. |
| mediaechoes | - | Internet Archive | Collection search |
| meetbytime | - | - | Daily Halifax Transit GTFS snapshot. Both itineraries are calculated locally. |
| midwayatlas | - | - | The planner uses a saved park directory and visitor-entered prices. Operators publish dates and admission rules. |
| missionmedia | - | NASA | Media search |
| movebench | - | - | Published spending tables |
| museumdrawer | - | Catalogue of Life via ChecklistBank | Check accepted names, synonyms and classifications against museum labels |
| nasa | - | NASA GIBS | Two satellite views for the selected Canadian area and dates alongside a saved daily briefing |
| namesforget | - | BC Geographical Names, Reference Worker (Geoapify) | A town search can supply a centre for the local index. BC Place Names Explorer requests provincial records separately. |
| nightfinder | - | Open-Meteo, Fireball Ledger, Satellite Pass, NOAA | Optional forecast. Observatory Atlas uses reviewed programs and station codes. Check current viewing conditions and booking with the operator. Explain the Light — Saved records support local comparisons. Optional data checks request shared files without sending the sighting location. |
| observatory | - | - | Reads Radar Scope’s published daily archive on CoolCode. A bundled dated copy covers outages. The simulations run in the browser. |
| oceanobservatory | - | Copernicus Marine WMTS, Open-Meteo Marine | Compare NOAA wave forecasts or request monthly ocean layers. Canadian sensor records and World Ocean Atlas 2023 temperature and salinity layers are saved locally. |
| openingdiary | - | Chess.com PubAPI | A username lookup reads the public archive index and monthly games one request at a time. The Lichess opening dictionary, PGN import and move replay run locally. |
| outagescope | - | Georgia Tech IODA | Outage observations |
| packagepulse | - | npm, jsDelivr, Packagist, Hex, NuGet | Find packages and compare release histories by registry. |
| packet-detour | - | - | Saved traces and local paste |
| parcelbench | parcelbench | - | Canada Post |
| parkingtimeline | - | - | Saved sign and street files with local schedule and image processing. |
| patchsignal | - | CVE records, FIRST EPSS | Published records and saved NVD monthly totals |
| petitionpulse | - | - | Saved House counts and dates. A visitor can open an official petition number. |
| photolab | - | That One WebSocket relay | Photo editing, print layouts and Illusion Lab camera geometry stay in the browser. Camera Cabinet uses a saved film and battery list. Prices and rejected exposures stay local. That One marks and exports pictures locally. Starting or joining a two-person session shares a reduced photo and picks through the relay. |
| planehere | planehere | AirportMiles | Community ADS-B observations, saved monthly movements and worldwide runway profiles |
| plantatlas | - | Canadensys, NRCan | Plant records and geography |
| platesolvelab | - | Astrometry.net | Visitor-initiated submission |
| podcastroute | podcastroute | - | Podcast Index |
| powerreturn | - | - | Saved Hydro-Québec observations and nearby labels. Entered restoration times stay in the tab. |
| prizepaths | - | - | The page reads a weekly snapshot of the Nobel Prize API. Links open the original award records. |
| protocol-cabinet | - | Visitor-selected HTTP sources, Google DNS | Also accepts local imports |
| puzzlepress | - | - | The browser generates puzzles and answers from a theme or a private word list. |
| pwncheck-kanon | - | Have I Been Pwned | Private interactive use |
| quakeecho | - | Earthquakes Canada FDSN dataselect | Visitor-initiated requests load station recordings from NRCan. No stored copies. |
| rackexpiry | - | - | Saved release history and local inventory |
| radarscenes | radarscenes | Microsoft Planetary Computer, NASA GIBS, Open-Meteo | Public scene search, image layers and place lookup. The Worker queries Digital Earth Africa for water bodies, outlines and observations on demand. |
| rainbarrel | - | - | Replays a local copy of daily rain. Roof area and water demand are calculated in the browser. |
| rebateroutes | - | - | Saved RebateHub directory checked weekly alongside separately reviewed program guides. Links open official program pages. |
| recipemath | recipemath | - | USDA food records |
| renewalbench | - | - | Mortgage scenarios run locally. The arrears comparison reads saved metropolitan and provincial series from CMHC’s quarterly Equifax tables. |
| renewalboard | - | RDAP, crt.sh | Registration and optional certificate data |
| repairreceipt | - | - | Repair quotes, costs and service life comparisons stay in the browser. A link can prefill two public energy ratings. The iFixit finder links to the original site. Only the check results are saved. |
| researchledger | - | Crossref, OpenAlex, PubMed, DataCite, Europe PMC | Search papers, references and datasets. The project view uses saved NIH funding, patent, publication and DataCite records. The Japanese title comparison reads a separate weekly CiNii Research sample. |
| riverpulse | - | Environment and Climate Change Canada | Water observations |
| roadplanhistory | - | - | Five fixed provincial highway plan editions. Source links open the relevant PDF pages. |
| roadpulse | - | WSDOT ArcGIS and WZDx, OpenStreetMap tiles | Washington border waits and work zones alongside saved corridor times and a historical DriveBC event calendar. |
| routearchaeologist | - | RIPEstat | Routing history alongside saved RouteViews collector comparisons |
| rpkiguard | - | RIPEstat | Routing records |
| sameflight | - | - | Saved decisions and local imports |
| saraatlas | - | GBIF | Look up annual totals of public occurrence records. IUCN categories and Canadian assessments are saved separately. |
| scamtrace | - | - | Saved notices and local timeline |
| scanreceipt | - | - | Published receipts and imported reports |
| schoolorbus | - | HRCE, Environment and Climate Change Canada | HRCE notices and ECCC City Page Weather on request. A missing or undated announcement leaves the decision unverified. |
| screencredits | - | - | Reviewed tax credit lists and local comparisons with a visitor-selected CMF export. Imported rows stay in the browser. |
| sciencearcade | - | - | Planet Years uses saved NASA/JPL periods. A weekly Solar System OpenData comparison publishes agreement flags. Chirp Room plays saved detector data from GWOSC. Plaskett Plates compares saved plate measurements with a trial orbit. Spare Cycles uses published pulsar rates stored locally. |
| screenplaces | screenplaces | Wikidata | Worker handles TMDb details |
| screenradar | screenradar | TVmaze, Wikidata | Worker handles TMDb details |
| servicepromise | - | - | Published GC Service Inventory records. Searches run locally and links lead to official service channels. |
| setlistatlas | setlistatlas | Internet Archive, Open-Meteo, Apple iTunes, Phish.in | Search recordings, cities, albums and concert setlists. Only setlist.fm uses the Worker. Pasted lists stay local. |
| sharewareshelf | - | Internet Archive | The shelf and Winamp skins use saved indexes. Visitors can request file metadata from the Internet Archive. |
| shieldcheck | shieldcheck | DNS resolvers | Direct comparison or optional relay. Scheduled samples use familiar sites and URLhaus when available. |
| signalrelics | signalrelics | - | The optional Canadian collection search uses the shared Worker for Ingenium metadata and checks full object-record links. Historical equipment selections use saved records; original collection pages open by choice. |
| sliptoline | - | - | Saved 2025 directions with links to CRA instructions and benefit calendars. |
| stationkit | - | ECCC GeoMet | The directory and dated examples load locally. Check latest sends only the selected MSC station ID as the search value for a surface observation. Generated device programs use that same public feed in live mode. |
| streamatlas | - | Radio Browser | Station search |
| subscriptionaudit | - | - | Subscription lists and TV bundle previews stay in the browser, including switching costs. Money Playground uses a separate fictional budget. |
| sunledger | - | SunriseSunset.io, Weather Archive, AWS Terrain Tiles | Compare daylight, NASA solar profiles and PVGIS tilt, direction and terrain estimates. A custom point requests elevation tiles. |
| takedown-watcher | - | DNS, RDAP | Optional record checks |
| tariffbench | - | - | Utility rates, archived BC Hydro bills and rate blocks, historical fridge scales and the shared appliance catalogue with a dated fallback sample. Green Button files, household inputs, Heat Bench fuel comparisons and EV schedules stay in the browser. |
| tide-and-dark | - | Environment and Climate Change Canada, CHS water levels | Optional weather. Tide Dial includes two local plans. A request for another plan sends the station and dates to Fisheries and Oceans Canada. |
| tidereceipt | - | NOAA CO-OPS | Compare predicted and measured US water levels. Canadian predictions are saved in advance. |
| trailglass | - | Open-Meteo, Environment and Climate Change Canada, DriveBC Open511 | Conditions alongside local tracks |
| translationdesk | - | Visitor-selected LibreTranslate service | Optional translation |
| transitreceipt | - | Fintraffic Digitraffic railway API, DB InfraGO FaSta and Swiss trip updates via the mobility Worker | The [Swiss feed](https://coolcode.ca/transitreceipt/swiss/) fetches aggregate counts only on request. The five-network position comparison and Paris and Gothenburg boards use saved data. Look up Finnish train times or German station lift and escalator status on request. Selecting a German station updates the plan link locally. Canadian receipts, Laval schedules and GPS samples, Winnipeg departures and Edmonton timing-point rates use saved data. The Uppsala comparison uses a saved hour of UL departure forecasts and the matching Trafiklab Regional timetable. The [forecast comparison](https://coolcode.ca/transitreceipt/forecasts/) uses saved Portland arrivals, Helsinki departures and Stockholm departures. All three load dated first-party snapshots. Connection calculations run locally. |
| tripbrief | - | - | Saved advisories and ECB rates with local itinerary and budget calculations |
| unexplainedfiles | - | - | The case files, timelines and comparisons use a reviewed set of Canadian records. Source documents open on request. |
| weatherarchive | - | ECCC GeoMet, NOAA GHCN-Daily, Open-Meteo | Canadian normals, station and month comparisons, freeze–thaw calendars, saved ERA5 and NASA GISTEMP grids, UK observations, precipitation forecasts, model schedules and Europe maps. Madrid and Oslo use saved AEMET and MET Norway readings and a separate check status for each source. |
| weatherwindow | - | Environment and Climate Change Canada, Open-Meteo | Current observations, place search and hourly Canadian ensemble forecasts |
| webhistory | - | - | A fixed edition of HTTP Archive metrics supports local comparisons and a link to the Slow Web transfer simulator. Browser Wars uses saved compatibility tables. Plugin Era uses Flashpoint snapshots. |
| welllayers | - | Ontario well records | Well logs |
| whichbin | - | - | Saved Toronto item catalogue and local label recognition. |
| wikitrails | - | Wikipedia | Article search |
| wordweave | - | Datamuse, FreeDictionaryAPI.com | Word searches, multilingual definitions and pronunciation |
| workplacesafety | - | - | The tool compares archived Ontario visits and orders. British Columbia penalties have their own separate historical view and link to the official search. |
<!-- routes:end -->

Recall Radar’s Notice Garage uses the same monthly vehicle files. A saved garage stays in the browser.

Price Atlas serves Meal Receipt and its dated fallback. Pantry and custom price inputs stay in the browser. ATIP Records Explorer retains separate monthly copy requests. Dataset Explorer includes dated evidence for removed catalogue entries.
