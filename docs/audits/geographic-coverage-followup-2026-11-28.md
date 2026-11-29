# Geographic coverage review · November 28, 2026

Canada is the first expansion priority. Expand a general task across provinces when the source supports the same useful result. Preserve explicitly local subjects such as Camp Calendar’s Nova Scotia reservation history. Consider US coverage after Canadian additions, where source fields and the user task remain comparable.

This extends the [earlier coverage review](geographic-coverage-2026-11-28.md), which records the first New Brunswick, library and grocery-price expansions.

## What was reviewed

Screened all 309 catalogue entries (298 browser tools) at hub revision `271f9a4`. The table below covers every entry whose description or data-source summary mentions BC, NS, Halifax, Langley or Vancouver. This is an initial catalogue screen. A regional example can appear in a tool that already works across Canada.

Read current repository documentation for 20 expansion candidates. Inspected collectors for Federal Property Atlas, Toxic Ground, Spill Ledger, Forecast Receipt, Mushroom Calendar, Museum Drawer and Sun Ledger, plus Government Tracker Census’s configured website list and Flight Weather’s airport configuration. Reviewed Care Compass’s full collection, search, guide and refresh path. Other table entries identify source-review work still needed.

## First implementation

Care Compass already had Alberta, BC, New Brunswick, NS, Ontario and Québec. This pass adds Manitoba with a complete paginated collection, sanitized public profiles, community guides, search and private shortlists. The validated release contains 21,916 listings across seven provinces, including 1,239 Manitoba listings. Thirteen new community guides include Winnipeg (675 listings) and Brandon (37). The guides use published address localities, which exclude providers that hide their locations. Seven searchable provinces now share the existing daily workflow. Manitoba’s official finder remains the destination for its current vacancy and licensing details.

The importer checks result counts, page sizes, page identity and unique facility IDs. It applies hidden-name and hidden-location flags before saving a record. Hidden locations retain the postal prefix shown by the finder. Manitoba’s general profile-edit dates do not establish vacancy dates, and age-group capacity maxima can overlap. No additional API key is needed.

Manitoba references are the [public finder](https://childcaresearch.gov.mb.ca/), [finder FAQ](https://www.gov.mb.ca/education/childcare/mccs-faq.html), and [OpenMB licence](https://www.gov.mb.ca/asset_library/en/legal/OpenMB-Information-Data-Use-Licence.pdf).

## Follow-up: Newfoundland and Labrador

The next Care Compass expansion adds 272 named child-care centres from Newfoundland and Labrador, taking searchable coverage to 22,188 listings across eight provinces. All 67 published address communities are searchable; 30 have generated community guides, including St. John’s (76 centres), Corner Brook (11), Happy Valley-Goose Bay (5), Labrador City (1) and Nain (1). These pages contain provider contacts, exact age ranges, source attribution and links into the configured shortlist tool. They enter the existing Care Compass sitemap on the same build as the source capture.

The public list and map must agree on every centre ID, name, street and community. The importer follows a complete page size offered by the source, validates the displayed total, checks government reuse permission and rechecks the full list before publication. It retains public centre contacts, exact ages and Operating Grant participation. Individual contact names are discarded. Family-home community totals, family resource centres and satellite programs are separate categories and are excluded. Postal codes, capacities, opening hours and vacancies stay unknown in this extract. Under 3 means a published minimum age below 36 months, not acceptance of every age below three.

References: [provincial directory explanation](https://www.gov.nl.ca/education/childcare/registry/), [public finder](https://childcare.gov.nl.ca/public/ccr/search), [government copyright permission](https://www.gov.nl.ca/disclaimer/) and the [source/field review](https://github.com/jsdyer/carecompass/blob/main/docs/newfoundland-source-notes.md). No new repository, API key or deployment secret is required.

PEI's linked directory is explicitly compiled through July 2024, and its general website copying terms are restrictive. Keep its official finder link while looking for a current reusable source. Saskatchewan retains an official link pending source and reuse review. [The November 29 territorial follow-up](geographic-coverage-territories-2026-11-29.md) adds Yukon, the Northwest Territories and Nunavut. Canada-wide finder links should not be described as Canada-wide imported provider coverage.

The follow-up inventory check accounts for all 315 public repositories: 309 catalogue tools, 15 documented exclusions and no repositories awaiting review. The deployed Worker accepts all 310 measured IDs, including the existing unlisted measurement. The current Federal Property Atlas, Toxic Ground and Spill Ledger collectors were rechecked and still contain explicit BC/NS filters; they remain the first broader-data batch below.

## Next practical batches

1. Federal Property Atlas, Toxic Ground and Spill Ledger. Their collectors contain explicit BC/NS filters over broader federal sources. Expand them together so property, contamination and incident links remain useful across provinces.
2. Forecast Receipt, Mushroom Calendar, Museum Drawer, Sun Ledger and Restroom Reach. Add Canadian stations or bounded city areas from existing sources, check collector limits and let new history accumulate with honest dates.
3. Violation Sheet, Grid Pulse, Well Layers and Snow Courses. Verified source candidates are Ontario police-service crime table 35-10-0180, IESO hourly demand, Ontario WWIS and CanSWE. Each needs field/period mapping before publication.
4. Care Compass’s remaining jurisdictions. Saskatchewan’s public finder is present, but the reviewed website terms contain specific reproduction restrictions. PEI's linked directory is dated July 2024. Review current reusable sources for these and territorial directories next; Newfoundland and Labrador is covered by the follow-up above.

Source references for batch 3 are [Statistics Canada](https://www150.statcan.gc.ca/t1/tbl1/en/tv.action?pid=3510018001), [IESO](https://ieso.ca/en/Power-Data/Data-Directory), [Ontario well records](https://data.ontario.ca/en/dataset/well-records) and [CanSWE v8](https://zenodo.org/records/19075529). The CanSWE release ends in 2025, so its historical coverage must be labelled alongside newer BC measurements.

## Regional entries

The priority numbers describe implementation order. Entries marked for source review have no completed import in this pass.

| Tool | Review outcome | Next action or reason |
| --- | --- | --- |
| [Packet Detour](https://coolcode.ca/packet-detour/) | Already broader | The two routes are examples. Visitors can annotate their own traceroutes. |
| [Evidence Lab](https://coolcode.ca/evidencelab/) | Already broader | NS bridge PDFs are guided examples. The PDF tool accepts other searchable documents. |
| [Corporate Ghosts](https://coolcode.ca/corporateghosts/) | 2 · Registry adapters | Federal records already cover Canada. Provincial business registries have different access routes and identifiers. Review Québec/Alberta/ON for official reusable records. |
| [Trailglass](https://coolcode.ca/trailglass/) | 2 · Municipal trail adapters | Private GPX works anywhere. Add municipal trail layers in ON/QC/AB/MB, then distinguish geographic availability of weather, road and trail-condition overlays. |
| [Shipwreck Explorer](https://coolcode.ca/shipwrecks/) | 2 · Regional collections | Already includes NS and Fathom Five, ON. Add documented collections in QC/NL where location and historical-source reuse supports the task. |
| [BC Place Names Explorer](https://coolcode.ca/bcplacenames/) | Keep named scope | The BC identity and geographical-names decision history are explicit. A national place-name tool can be evaluated separately. |
| [Hidden Water](https://coolcode.ca/hiddenwater/) | Regional source review later | Current waterways and fish-crossing evidence are specifically Langley/Fraser Valley. More BC data and then comparable watersheds are possible. |
| [Halifax Time Lens](https://coolcode.ca/halifaxtimelens/) | Keep named scope | The historical aerial comparison is explicitly Halifax. |
| [Langley Changes](https://coolcode.ca/langleychanges/) | Keep named scope | Preserve the Langley planning focus and existing record routes. |
| [Langley Trades](https://coolcode.ca/langleytrades/) | Keep named scope | The tool is explicitly a Langley business-licence history. |
| [Highway Frame](https://coolcode.ca/highwayframe/) | 2 · Camera-feed adapters | A general highway-camera task could include Ontario/Québec feeds. Check still-image reuse, refresh frequency and camera availability before extension. |
| [Violation Sheet](https://coolcode.ca/violationsheet/) | 2 · Parallel provincial source | Existing table 35-10-0184 covers BC specifically. Ontario table 35-10-0180 supplies the same kind of police-service statistics. Review offence identifiers, reporting breaks and provincial comparisons before combining extracts. |
| [Otherworld Names](https://coolcode.ca/otherworldnames/) | Already broader | Planetary feature comparison is global. Expand observing-location presets independently of the feature database. |
| [Event Radar](https://coolcode.ca/eventradar/) | Already national | The catalogue reports 37 cities across all ten provinces and three territories. |
| [Clam Grounds](https://coolcode.ca/clamground/) | Already broader in part | Provincial commercial landings are broader than its Maritime habitat and NS historical examples. Evaluate each source layer separately. |
| [Ferry Counts](https://coolcode.ca/ferrycountss/) | 2 · Ridership source review | Halifax and SeaBus data use different units and aggregation. Review Toronto ferries and Québec STQ publications for an equivalent passenger-pattern task. |
| [Well Layers](https://coolcode.ca/welllayers/) | 2 · Additional provincial source | Ontario WWIS supplies well records and a downloadable database. Review lithology intervals, depth units and download size before extending the BC/NS log comparison. |
| [Camp Calendar](https://coolcode.ca/campcalendar/) | Keep regional subject | Keep the Nova Scotia reservation-analysis scope as requested. |
| [Snow Courses](https://coolcode.ca/snowcourses/) | 2 · Historical national source | CanSWE v8 covers 1928–2025 across Canada. Add historical stations with their measurement methods and quality flags. Fresh BC readings and national historical records need their own coverage dates. |
| [Coal Below](https://coolcode.ca/coalbelow/) | Keep regional subject | Current maps describe NS coal geology and workings. Other coalfields would require separately reviewed geology and archives. |
| [Ferry Record](https://coolcode.ca/ferryrecord/) | 2 · Operator reports | BC Ferries route history can be joined by other operators’ published operating statistics after checking measures and service periods. |
| [Schoolhouse Ledger](https://coolcode.ca/schoolhouseledger/) | 2 · Historical source review | The current 1894–95 BC school report supports more BC schools first. Other provincial annual reports could be added after checking enrolment/attendance definitions. |
| [Spill Ledger](https://coolcode.ca/spillledger/) | 1 · Existing report | scripts/refresh.py filters report province sections to BC/NS. Review all remaining sections of the 2023–24 claims appendix, validate table extraction and publish their incidents with original page citations. |
| [Bridge Ledger](https://coolcode.ca/bridgeledger/) | 2 · Inspection source review | NS ratings come from released historical reports. Review Ontario/Québec inspection data and distinguish rating schemes before a cross-province comparison. |
| [Library Workbench](https://coolcode.ca/libraryworkbench/) | Already broader in part | The existing equipment examples include ON, BC and NS. Add library services where published prices and policies support a practical comparison. |
| [Shopfront Diary](https://coolcode.ca/shopfrontdiary/) | 2 · Historical source review | Add comparable Toronto, Montréal or Winnipeg directory editions when scans and addresses support matched street comparisons. |
| [Dispatch Ledger](https://coolcode.ca/dispatchledger/) | Regional source review later | Halifax police reports have specific count definitions. Other police-board reports need a comparability review. |
| [Crossing Record](https://coolcode.ca/crossingrecord/) | Regional source review later | Road-work attribution depends on project documents and ICBC junction records. Expand only where both parts exist. |
| [Streetwork Diary](https://coolcode.ca/streetworkdiary/) | Regional source review later | Halifax Cityworks custom fields underpin closure/resolution interpretation. Other 311 sources would need their own mapping. |
| [Route Mirror](https://coolcode.ca/routemirror/) | Regional source review later | Directional peak-load tables are TransLink-specific. Review other transit agencies for equivalent measures. |
| [Postmark Places](https://coolcode.ca/postmarkplaces/) | 2 · Historical source review | Extend the local heritage excerpts with reviewed Library and Archives Canada postal histories. Preserve precise opening/renaming dates and citations. |
| [Lake Profiles](https://coolcode.ca/lakeprofiles/) | 2 · Sampling-source review | Look for Ontario/Québec depth-profile measurements with station identity and repeat dates. Surface-only quality readings cannot answer the current depth-comparison task. |
| [Forecast Receipt](https://coolcode.ca/forecastreceipt/) | 1 · Existing source, new captures | scripts/collect.py has two station definitions. Add Toronto, Montréal, Calgary and Winnipeg station identities after checking hourly observations. New cities begin forecast-receipt history at collection time. |
| [Sun Ledger](https://coolcode.ca/sunledger/) | 1 · Existing international source | Six cities cover six provinces. Add NB, PEI, NL and SK plus the territories where POWER supplies complete series. A later US comparison fits the same NASA source and units. |
| [Aircheck Diary](https://coolcode.ca/aircheckdiary/) | 2 · Existing national source | CRTC TV logs cover more stations. Add stations outside BC/NS while retaining broadcast dates, local time zones and completeness checks. |
| [Donair After Dark](https://coolcode.ca/donairafterdark/) | Keep regional subject | The Halifax menu and pickup-hour comparison is a focused local task. |
| [Last Refill](https://coolcode.ca/lastrefill/) | 2 · Municipal facilities | The route-gap calculation can support other cities with compatible public fountain, boundary and bikeway data. |
| [Meter Math](https://coolcode.ca/metermath/) | 2 · Parking tariff adapters | Compare Toronto/Ottawa/Montréal meter data only after mapping time bands, restrictions and duration limits. |
| [Federal Property Atlas](https://coolcode.ca/federal-property-atlas/) | 1 · Existing national source | The collector filters DFRP parcels to BC/NS in scripts/edition.py. Add the other provinces and territories, then verify parcel IDs, property links and map performance. The heritage enrichment is a separate, manually matched subset. |
| [Inflation Basket](https://coolcode.ca/inflation-basket/) | Already national in part | National/provincial CPI calculations already extend across Canada. Rental presets can expand with published city series. |
| [Toxic Ground](https://coolcode.ca/toxic-ground/) | 1 · Existing national source | The FCSI collector filters BC/NS in scripts/edition.py. Expand fiscal history nationwide and retain the companion relationship with the already national Contaminated Places tool. |
| [Surplus Crown](https://coolcode.ca/surplus-crown/) | 2 · Expand provincial layer | Federal sale/housing-land sources already extend beyond NS. Evaluate other provinces’ completed disposals as a separately identified dataset. |
| [Transit Receipt](https://coolcode.ca/transitreceipt/) | 2 · Transit-feed adapters | Halifax receipts and optional TransLink feeds need agency-specific vehicle and prediction semantics. Review Toronto or Ottawa feeds and access requirements before collecting history. |
| [Tide Receipt](https://coolcode.ca/tidereceipt/) | Already broader in part | The existing CHS gauges span BC, NS and PEI. Add Canadian gauges with both observations and predictions, preserving station datum and future-prediction capture times. |
| [Gov Tracker Census](https://coolcode.ca/govtrackercensus/) | 1 · Public website sample | config/sites.json supplies the federal/BC/NS sample. Add provincial and territorial government homepages with the same observation conditions. Describe it as a measured sample. |
| [Border Pulse](https://coolcode.ca/borderpulse/) | Already national in part | Current Canada-bound CBSA coverage is national. Extend retained crossing history to additional provinces. US-bound waits would need a clearly identified CBP source. |
| [Mushroom Calendar](https://coolcode.ca/mushroomcalendar/) | 1 · Existing international source | Collector hardcodes Langley/Halifax rectangles. Expand to bounded areas in ON, QC, AB and MB, retaining geoprivacy, observation-year labels and full-query checks. Large queries may need narrower areas. |
| [Law Delta](https://coolcode.ca/lawdelta/) | 2 · Legislative formats | BC title catalogue and XML histories are source-specific. Review federal Justice Laws XML first, then provinces with stable section identifiers and accessible editions. |
| [Dawn Chorus](https://coolcode.ca/dawnchorus/) | 2 · Broader regional comparison | Source includes BC and four Atlantic province queries. Add central/Prairie regions and appropriate same-species recordings using the existing xeno-canto account key and per-record licences. |
| [Museum Drawer](https://coolcode.ca/museumdrawer/) | 1 · Existing international source | Collector hardcodes two GBIF regions. Add museums/specimen comparisons around ON/QC/AB/MB communities while preserving time bands, sampling disclosures and withheld-coordinate handling. |
| [Road Pulse](https://coolcode.ca/roadpulse/) | 2 · Road-feed adapters | DriveBC Open511 provides the existing source. Review Ontario and Québec 511 data, access terms and event identifiers before collecting change histories. |
| [Dock Diary](https://coolcode.ca/dockdiary/) | Already broader in part | Already covers Vancouver, Toronto and Montréal. Add Canadian CityBikes/GBFS networks with usable availability feeds before considering US networks. |
| [Restroom Reach](https://coolcode.ca/restroomreach/) | 1 · Existing international source | Already covers BC, NS, central Ottawa and Winnipeg. Add bounded urban extracts in QC, AB and SK with complete Overpass responses and visible geographic limits. |
| [Park Ready](https://coolcode.ca/parkready/) | 2 · Provincial park adapters | BC Parks supplies live catalogue/advisory semantics. Ontario Parks is a useful next review, with separate advisories, seasons and facility descriptions. This is broader trip planning than Camp Calendar’s NS reservation analysis. |
| [Tariff Bench](https://coolcode.ca/tariffbench/) | 2 · Review utility tariffs | Add Ontario and Québec utilities after verifying residential tariffs, time bands, seasonal rules, fixed charges and effective dates. Province alone cannot identify every household’s utility plan. |
| [Clam Counter](https://coolcode.ca/clamcounter/) | Keep regional subject | Halifax-area restaurant portions and prices have an explicit local purpose. |
| [Halifax Next](https://coolcode.ca/halifaxnext/) | Keep named scope | Halifax live bus and ferry departures are explicit in the name and feed. |
| [Inspection Trail](https://coolcode.ca/inspectiontrail/) | 2 · Different inspection systems | NS reports underpin the current tool. Assess Toronto DineSafe and Québec inspection publications for compatible facility IDs, dates and findings. Provincial/municipal ratings need explicit source meanings. |
| [Fuel Window](https://coolcode.ca/fuelwindow/) | 2 · Expand one component | The city gasoline-price component is already national. Evaluate NB and NL regulated-price publications for the provincial-limit component. |
| [Care Compass](https://coolcode.ca/carecompass/) | Expanded in two passes | Added Manitoba and Newfoundland and Labrador to the six existing searchable provinces. Provider display privacy choices are applied before persistence. NL imports named centres with exact age ranges and excludes family-home community totals. Other jurisdictions retain their official finders. |
| [Harbour Now](https://coolcode.ca/harbournow/) | 2 · Collector configuration | The separately installed AIS collector could add other Canadian ports when coverage and retention are adequate. Verify the deployed collector before promising harbour history. |
| [Address Chronicle](https://coolcode.ca/addresschronicle/) | 2 · Historical source review | Expand indexed directory OCR to other Canadian cities, preserving printed-page citations and edition dates. |
| [Grid Pulse](https://coolcode.ca/gridpulse/) | 2 · Additional utility feed | IESO supplies Ontario hourly demand reports. Map Ontario demand, market demand, units and time conventions explicitly before adding Ontario. Current NS/PEI captures have a different history depth from BC. |

## Additional checks from the earlier audit

Flight Weather still retains four airports in BC/NS (`CYVR`, `CYHZ`, `CYYJ`, `CYXX`). Toronto Pearson is a practical next airport, followed by Montréal, Calgary and Winnipeg once both METAR and TAF coverage are checked. Its configured limit is 40 airports. Park Visits already covers national Parks Canada records, and Price Atlas covers all ten provinces plus the published Whitehorse/Yellowknife city series. Camp Calendar and Transfer Window retain their explicit NS reservation and Carvolth/Lougheed connection subjects.

## International candidates after the Canadian work

NASA POWER, Aviation Weather Center, GBIF, iNaturalist, OpenStreetMap and shared-bike networks can support useful US city comparisons with source-specific coverage checks. Canadian tax, benefits, licensing, provincial legislation and regulatory-history tools need jurisdiction-specific rules. Any US addition should keep the jurisdiction and source visible in filters, results, dates and exports.

## Release integration

The Care Compass identity, accepted Cloudflare ID, daily schedule, schedule guard and watchdog freshness field remain the existing ones. Its own build generates all new community pages and its child sitemap from the validated capture. The hub already includes that child sitemap, so the new Manitoba and NL routes require no extra sitemap service. The hub releases update the catalogue and imported guide, and add Winnipeg, Brandon, St. John’s and Happy Valley-Goose Bay links to the moving-and-settling-in-Canada topic after verification of the deployed tool. Camp Calendar remains explicitly focused on Nova Scotia.
