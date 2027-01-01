"""Generate CoolCode's source-linked facts library from reviewed, offline snapshot results."""
from html import escape
import curiosity
import public_questions as questions
import connections
import json
import re
import shutil
from urllib.parse import urlsplit

ORIGIN = "https://coolcode.ca"
SLUG = re.compile(r"[a-z0-9]+(?:-[a-z0-9]+)*")
TOPIC_DESCRIPTIONS = {
    "marine-midnight": "The local clocks worked. The UTC calendar slipped. Check two coastal forecasts and count how often the same file turned up under different names.",
    "eclipse-hour": "Can you see the Moon in an electricity report? Compare five Ontario Mondays in April 2024, then follow the drop and recovery in solar power.",
    "four-stars": "Can a giant and a dwarf have the same temperature? Read the dark lines in four model stars from ChromaStar at Saint Mary’s University in Halifax.",
    "vancouver-web": "Why does a January 2019 web crawl point back to 2017? Follow the dates, find the busiest 12 hours and compare 32 video responses with 8,852 HTML responses.",
    "nova-scotia-ferries": "Compare two Cape Breton crossings, check the unit at Petit Passage and see what changed between a ferry budget and its forecast.",
    "five-comparisons": "Compare a second rain barrel, two stellar spectra, two Canada Day temperatures, a rendering job and a budget with a surprise bill.",
    "five-to-try": "Fit a lighthouse on your palm, track a highway project, price a fridge repair, check a GameCube cable and follow a ghost story to its setting.",
    "public-snapshots": "Count BC winery licences, find repeated dates in Alberta child care reports and check whether federal IT incident figures add up.",
    "travel-records": "Follow a wharf light through two editions, compare Highway 3 reports and Peace Arch standards, and see where two mobile providers overlap.",
    "nunavut-basket": "Compare survey prices for eggs, bread, milk, apples and potatoes in Iqaluit, Arctic Bay and Rankin Inlet across six March surveys from 2013 to 2018.",
    "ballgames": "What changed between two identical Expos wins? Check the crowds, read an extra-inning line score and find a surprising home park in the 1990s.",
    "glaciers": "When did Peyto Glacier last gain mass? Compare it with Place Glacier and see how much water a square metre of Meighen Ice Cap lost in a year.",
    "science-arcade": "Guess how much time passes on a spaceship, or how a third filter can let more light through. Change the settings in each experiment to check your answer.",
    "economic-history": "Find a time when the Canadian dollar bought more than a US dollar. Explore jobs, factory hours, coffee prices, industry and interest rates in historical charts.",
    "data-drawer": "Try questions about changing places, technology, harvests and weather. Open a chart to see the years between the two readings.",
    "committee-hearings": "What did MPs hear about plugging in cruise ships, second-hand IKEA furniture, VIA Rail reliability, a week of email and a $10 internet offer? Check each reply in the transcript.",
    "heritage-photos": "Read five photographs alongside Canadian historic designations. Trace salmon from Fort Langley to Hawaii, find a town before a fire and see what moved between two lighthouses.",
    "processing-times": "Compare two IRCC editions four weeks apart. See where visitor visa, super visa, work permit and study permit estimates rose or fell.",
    "tender-notices": "Explore a horse-drawn carriage for Ottawa, a Canadian pavilion for Seoul and six notices with closing dates in 2100 in the December 6, 2026 CanadaBuys file.",
    "transit-timing": "Compare a bus timetable, a changing prediction and a nearby GPS sighting. Five saved visits in Halifax Regional Municipality and Langley show why those times can differ.",
    "inspections": "Can a restaurant pass with findings? Follow Toronto’s next dated result, read both columns in Surrey and see how much time can pass before a Québec conviction appears online.",
    "party-contributions": "Find out why one federal party contribution row holds millions of dollars, compare provinces and see what changed after review of Canada’s 2023 annual returns.",
    "atip-requests": "What have people asked Ottawa for? Explore federal access requests about everything from a Twitter emoji to first contact with extraterrestrials. Each entry describes a request and its outcome. Open the summary for the reference number and, where records were released, instructions for getting a copy.",
    "fees-and-thresholds": "Try seven questions about child care funding, restaurant rent, Webb telescope time, northern groceries, gaming duty, charity spending and internet ports.",
    "rental-inflation": "Compare rental inflation on two coasts, see Calgary and Edmonton move in opposite directions and track New Brunswick alongside Canada.",
    "exchanges": "Compare network listings at Canadian internet exchanges, from Vancouver and Halifax to two Toronto exchanges, using the December 1, 2026 PeeringDB snapshot.",
    "broadband": "Trace Canada’s shift from dial-up to broadband, compare British Columbia with Atlantic Canada and see how a telephone line could carry high-speed internet.",
    "fire-perimeters": "Compare mapped Canadian fire areas, prescribed burns and the same perimeter near two Nova Scotia communities.",
    "offshore": "Check Canada’s Pandora Papers tags, follow a dated shareholding and compare Bermuda with the UK in a separate Canadian investment series. A listing alone cannot establish wrongdoing.",
    "importers": "Find Canadian lobster coming back across the border, the fourth name on the video game list and why one banana origin has more entries than the national list.",
    "export-markets": "Follow Saskatchewan wheat, Quebec maple products, P.E.I. potatoes and B.C. lumber to their largest export markets.",
    "commons-divisions": "Count recorded House votes on a single day and compare amendments, paired members and a unanimous tally.",
    "langley-votes": "Follow Langley MPs through a tied vote, a two-vote budget decision and two readings of the same bill.",
    "orion": "Follow the Orion Nebula across the sky from Langley and Halifax on the same winter night.",
    "early-web": "Compare the dates requested with the actual Wayback captures for early websites.",
    "gravitational-waves": "Listen to two LIGO detectors and see how seven milliseconds change the match during a black hole merger.",
    "linux-images": "Compare the time to download a Linux installer over dial-up and fibre.",
    "pdf-evidence": "Follow structure numbers across a page break and compare inspection dates in a Nova Scotia disclosure.",
    "route-history": "Replay the 2008 YouTube routing incident and compare the sizes of the address ranges involved.",
    "oil-exports": "Compare how Canadian crude leaves the country and how rail volumes changed between two Septembers.",
    "recycling": "Count recycling listings that accept two materials in Winnipeg and Nova Scotia.",
    "beach-stations": "Compare five measurements taken at different stations on the same Halifax beach in one day.",
    "npm-releases": "Compare Preact and Vue release histories and inspect the dependencies behind two versions.",
    "fediverse": "Compare Pixelfed’s share of servers with its share of active accounts and explore Canadian hosting.",
    "release-records": "Explore the release histories of a Cape Breton generating station and a Nova Scotia pulp mill.",
    "product-origins": "Check what a regional coffee listing and a Canadian sock label tell you about ingredients, fibres and manufacturing.",
    "storm-internet": "Follow internet replies through Hurricane Fiona and the Vancouver Island windstorm. Compare each hour with published routes and power company reports.",
    "internet-paths": "Follow Canadian internet tests through unanswered hops and surprising IP location labels.",
    "species-ranges": "Explore the monarch’s Canadian range and see why two blue whale populations appear separately on the federal list.",
    "mark-histories": "Follow COFFEE CRISP, MR. DONAIR and BLUENOSE through their Canadian filing and registration histories.",
    "impact-structures": "Draw Canadian impact structures at one scale, compare crater widths and see how far apart the Clearwater impacts occurred in time.",
    "bill-times": "Follow Canadian bills from first reading to royal assent, compare two online laws and count successful private members’ bills.",
    "virus-peaks": "Compare the weeks when flu and RSV test positivity peaked in Canada, British Columbia and Nova Scotia across two completed seasons.",
    "homepage-requests": "See which Canadian government homepages contacted Adobe and why Google tag and Analytics counts differ.",
    "land-listings": "Compare housing land records by province and follow a Brandon property number across two federal files.",
    "police-reports": "Compare the Halifax municipal property crime rate with Nova Scotia and follow the provincial series back to 1998.",
    "research-awards": "Follow four Dalhousie engineering grants across fiscal years and open the original NSERC award descriptions.",
    "lmia": "Compare approved positions with positive Labour Market Impact Assessments in four Canadian quarterly employer lists.",
    "msb": "See how PayPal Canada appears under two registration numbers and four operating names in FINTRAC’s public file.",
    "langley": "Count the business licences that share map coordinates in the Township of Langley.",
    "border-waits": "Compare the busiest moments and the middle of a day’s reported traveller waits at Peace Arch.",
    "felt": "Compare how strongly people felt the 2025 Sunshine Coast earthquake and how many responded in each community.",
    "flight-decisions": "Follow one Montréal departure through more than two years of air passenger decisions.",
    "fountains": "Count Toronto park fountains by street address and check what their seasonal labels meant on a December day.",
    "power": "Find the highest and lowest hourly electricity demand in Nova Scotia Power’s 2023 records.",
    "land": "Find one-dollar contracts and compare annual totals in Nova Scotia’s public land disposal records.",
    "properties": "Look up construction years for a research farm in Kentville and a national park in Cape Breton.",
    "marine-claims": "See why marine pollution claims can outnumber incidents and why some cases describe no spill.",
    "federal-sites": "Explore active and closed federal inventory files in Lunenburg and trace the years recorded for Railway Wharf.",
    "road-reports": "See how Manitoba 511 describes closures and how Road Pulse maps reports that span a stretch of road.",
    "canada-ca": "Follow Linux traffic, compare mobile and desktop visits and find old browser names in Canada.ca’s monthly reports.",
    "hansard": "Count words in the English House of Commons debates across the 2025 federal election.",
    "forecast": "Compare saved temperature predictions with airport thermometers by time of day and hours ahead.",
    "wrecks": "Read Nova Scotia marine heritage records for clues about cargo, destinations and vessels that ran into trouble on the same day.",
    "holidays": "Compare names and dates in the 2026 provincial and territorial holiday calendars. Eligibility and closures depend on local rules.",
    "harbour": "Compare scheduled cruise calls on both Canadian coasts. The saved timetables show what ports planned, including visits that overlap.",
    "snow": "See how quickly snow depth changed at Canadian airport stations, from a white Christmas in Vancouver to a metre of snow in St. John’s.",
    "stations": "Look up weather stations that share a name, compare dates across climate IDs and find the oldest daily record in a saved Canadian inventory.",
    "bridges": "Compare Nova Scotia bridge inspections across years and see how general grades and detailed scores differ.",
    "elections": "Explore close races, matching vote counts and turnout across Canada’s 343 ridings in the 2025 federal election.",
    "lakes": "Follow temperature and dissolved oxygen down through Halifax lakes, including Kearney, Bayers, Banook and Chocolate Lake.",
    "museums": "Compare online collections and subject coverage across Canadian museums, archives and heritage institutions in the 2022–23 survey.",
    "music": "Explore the CRTC music database through Canadian artists, song lengths, genres and Canadian content decisions for individual entries.",
    "quakes": "Explore earthquake clusters, depths and felt reports around Canadian communities using USGS records from 2016 to 2025.",
    "canada-in-charts": "Play a day in Canada, follow a GDP revision, compare solar estimates and check the station readings and maps behind six answers.",
    "sunlight": "Compare winter and summer solar energy in six Canadian cities using monthly NASA POWER averages for 2001–2020.",
    "ages": "Compare the numbers of children and seniors in Canadian communities using Statistics Canada’s annual population estimates.",
    "aviation-reports": "Compare animal and vehicle runway incursions, find the peak month for bird strike reports and see why two counts of unusual sightings differ.",
    "airports": "Follow passenger traffic at Canadian airports and compare monthly security screening counts with other airports.",
    "cheques": "See which federal payments still went out on paper and how the cheque count compares with the dollars paid.",
    "flybys": "Did astronomers spot the asteroid before it passed Earth? Follow a temporary moon, a decade-old measurement and a discovery that came six hours late.",
    "fireballs": "Compare the times, locations, heights and speeds of bright meteors in NASA’s fireball records.",
    "names": "Find ties, long runs at number one and changes in the popularity of Canadian baby names.",
    "parks": "Compare visits to national parks, historic sites and canals across 25 years of Parks Canada attendance records.",
    "schools": "Look inside historic British Columbia school records and compare enrolment, attendance and spending.",
    "buses": "See how Metro Vancouver bus loads shift by direction and compare annual boardings in TransLink’s records.",
    "early-internet": "Trace the arrival of dial-up networks and high-speed internet through Canadian libraries and community networks.",
    "fungi": "Compare seasonal patterns in licensed iNaturalist fungi observations around five Canadian cities.",
    "herring": "Follow Pacific herring along the B.C. coast through decades of Fisheries and Oceans Canada spawning records.",
    "hospitality": "Compare Canadian restaurant and accommodation businesses in the same revenue range.",
    "postmarks": "Find shared place names, banking services and renamed offices in Canada’s July 1874 postal directory.",
    "publicart": "Look for artists, materials and dates in municipal public art collections.",
    "toronto-maps": "Read street labels, school plans and railway landmarks on Goad’s 1884 and 1890 Toronto maps.",
    "tuition": "Compare domestic undergraduate tuition across Canadian provinces, fields of study and academic years.",
    "winterroads": "See how long Northwest Territories winter roads and ice crossings stayed open from 1993–94 to 2024–25.",
    "grain": "Compare grain deliveries at Prairie delivery points across crop years.",
    "ip-ranges": "Where do databases place Canadian network addresses? Compare location estimates and see which ranges have registry dates going back to the 1980s.",
    "record-retention": "How long can a passport application, a call to CRA or a permanent resident card photo stay on file? See when each department starts counting and which exceptions matter.",
    "lightkeepers": "Find out what Canadian lighthouse keepers do, why some moved long after automation and how two coasts mark five seconds.",
    "lights": "Explore the heights, ranges and flash patterns recorded for Canadian coastal lights.",
    "locks": "Compare station lifts and distances along Ontario’s Trent–Severn Waterway.",
    "prices": "Compare what the same grocery items cost across places in the same month.",
    "salmon": "Trace Pacific salmon spawning estimates across rivers, runs and survey years.",
    "space": "Find the shortest orbits and compare planets within their star systems.",
    "weather-events": "Compare the Lytton heat wave, September snow in Calgary and two extraordinary Atlantic snowfalls using daily station readings.",
    "weather": "Find the extremes and changes in Canadian weather station records.",
}
# Put this edition first on the library page. Every subject stays in the directory.
SPOTLIGHT = ("marine-midnight", "four-stars", "eclipse-hour", "vancouver-web", "five-to-try", "travel-records", "nunavut-basket", "public-snapshots", "data-drawer", "processing-times", "heritage-photos", "committee-hearings", "tender-notices", "lightkeepers", "transit-timing", "inspections", "offshore", "atip-requests")
TOPIC_STARTERS = {
    "marine-midnight": "marine-midnight-date",
    "eclipse-hour": "eclipse-hour-monday",
    "four-stars": "four-stars-sodium",
    "vancouver-web": "vancouver-april",
    "lightkeepers": "keepers-work",
    "transit-timing": "transit-timing-bridge",
    "storm-internet": "storm-internet-fiona",
    "inspections": "inspections-pass",
    "offshore": "offshore-panama",
    "party-contributions": "party-contributions-pooled",
    "atip-requests": "atip-requests-contact",
    "importers": "importers-lobster",
    "rental-inflation": "rental-inflation-coasts",
    "exchanges": "exchanges-coasts",
    "fire-perimeters": "fire-perimeters-shared",
    "export-markets": "export-markets-algeria",
    "commons-divisions": "commons-divisions-sixteen",
    "canada-ca": "canada-ca-linux",
    "hansard": "hansard-tariffs",
    "forecast": "forecast-halifax-lead",
    "bridges": "bridges-dillmans",
    "elections": "elections-same-count",
    "lakes": "lakes-williams-step",
    "museums": "museums-all-nine",
    "music": "music-anka",
    "quakes": "quakes-whitehorse-day",
    "sunlight": "sunlight-langley",
    "ages": "ages-two-coasts",
    "airports": "airports-winnipeg-halifax",
    "cheques": "cheques-oas",
    "parks": "parks-northern-tie",
    "flybys": "flybys-old-image",
    "fireballs": "fireballs-distant-peaks",
    "names": "names-emma-emily",
    "schools": "schools-per-pupil",
    "buses": "buses-r4-and-49",
    "tuition": "tuition-nursing-gap-2025",
    "hospitality": "hospitality-2024-service-gap",
    "herring": "herring-big-bay-two-dates",
    "grain": "grain-saskatchewan-wilkie-crop-switch",
    "lights": "lights-belle-isle",
    "prices": "prices-produce-basket-range-2026-10",
    "space": "space-kepler-1869-laps",
    "weather": "weather-cold-night-run",
}
COAST_GUARD_CREDIT = (
    '<details class="data-credit"><summary>Coastal light data credit</summary><p>Contains information '
    'published by the Canadian Coast Guard and Department of Fisheries and Oceans licensed under the '
    '<a href="https://www.canada.ca/en/canadian-coast-guard/corporate/publications/open-information-licence.html">'
    'Canadian Coast Guard Open Information Licence</a>. This Information is available in its original format '
    'for free download on the <a href="https://www.canada.ca/en/canadian-coast-guard.html">Canadian Coast '
    'Guard website</a> and the <a href="https://notmar.gc.ca/">Monthly Edition of the Notices to Mariners '
    '(NOTMAR) website</a>.</p></details>'
)


def link_ok(url, *, record=False):
    if not isinstance(url, str) or any(c.isspace() for c in url) or "\\" in url:
        return False
    parsed = urlsplit(url)
    return (parsed.scheme == "https" and bool(parsed.hostname) and not parsed.username and not parsed.password
            and (not record or parsed.hostname == "coolcode.ca"))


def read_collections(root):
    catalogue = root / "data/tools.json"
    names = {tool["id"]: tool["title"] for tool in json.loads(catalogue.read_text())} if catalogue.exists() else {}
    guides = {item["href"]: item["title"] for item in connections.guides(root)}
    collections = {}
    prompts_file = root / "facts/prompts.json"
    prompts = json.loads(prompts_file.read_text()) if prompts_file.exists() else {}
    seen = set()
    for source_file in sorted((root / "facts/data").glob("*.json")):
        slug = source_file.stem
        records = json.loads(source_file.read_text(encoding="utf-8"))
        if not SLUG.fullmatch(slug) or slug in {"quiz", "inputs", "try", "questions"} or not isinstance(records, list) or not records:
            raise ValueError(f"Invalid or empty facts collection: {source_file.name}")
        for row in records:
            validate(row, seen, root)
            if row["id"] in prompts:
                prompt = prompts.pop(row["id"])
                if not isinstance(prompt, str) or not prompt.endswith("?") or len(prompt) > 145:
                    raise ValueError(f"Check reader question for {row['id']}")
                row["prompt"] = prompt
            path = urlsplit(row["record"]).path
            tool_id = path.split("/")[1]
            if names:
                if path in guides:
                    row["toolName"] = guides[path]
                elif tool_id not in names:
                    raise ValueError(f"Unknown fact tool for {row['id']}: {tool_id}")
                else:
                    row["toolName"] = names[tool_id]
            row["topicSlug"] = slug
            row["permalink"] = f"/facts/{slug}/#{row['id']}"
        if len({row["topic"] for row in records}) != 1:
            raise ValueError(f"Use a single topic label in {source_file.name}")
        collections[slug] = records
    if prompts:
        raise ValueError("Reader questions reference unknown facts: " + ", ".join(prompts))
    if not collections:
        raise ValueError("No reviewed facts found in facts/data/")
    return collections


def local_snapshot_path(url):
    if not url.startswith((ORIGIN + "/", "/")):
        return None
    path = url.removeprefix(ORIGIN).removeprefix("/")
    if not path.startswith("facts/inputs/"):
        return None
    if not re.fullmatch(r"facts/inputs/[a-zA-Z0-9][a-zA-Z0-9_.-]*", path):
        raise ValueError(f"Invalid input snapshot path: {url}")
    return path


def validate(row, seen, root):
    text_fields = ("id", "topic", "title", "fact", "method", "question", "answer", "record",
                   "source", "publisher", "snapshot")
    if not isinstance(row, dict) or not all(isinstance(row.get(k), str) and row[k].strip() for k in text_fields):
        raise ValueError("A fact is missing its identifying text, question or source")
    key = row["id"]
    if not SLUG.fullmatch(key) or key in seen:
        raise ValueError(f"Invalid or repeated fact ID: {key}")
    seen.add(key)
    if not link_ok(row["record"], record=True) or not link_ok(row["source"]):
        raise ValueError(f"{key}: invalid record or publisher link")
    options = row.get("options")
    if (not isinstance(options, list) or len(options) != 4 or row["answer"] not in options
            or any(not isinstance(s, str) or not s.strip() for s in options)
            or len({s.strip().casefold() for s in options}) != 4):
        raise ValueError(f"{key}: the quiz needs four distinct choices including the answer")
    evidence = row.get("evidence")
    if not isinstance(evidence, list) or not 2 <= len(evidence) <= 6:
        raise ValueError(f"{key}: expected two to six pieces of evidence")
    for item in evidence:
        if (not isinstance(item, dict) or any(not isinstance(item.get(k), str) or not item[k].strip()
                                              for k in ("label", "value"))
                or ("url" in item and not link_ok(item["url"]))):
            raise ValueError(f"{key}: invalid evidence")
    input_url = row.get("input")
    if input_url:
        if not isinstance(input_url, str):
            raise ValueError(f"{key}: invalid input snapshot link")
        relative = local_snapshot_path(input_url)
        if relative:
            input_file = root / relative
            if input_file.is_symlink() or not input_file.is_file():
                raise ValueError(f"{key}: missing input snapshot {input_url}")
        elif not link_ok(input_url):
            raise ValueError(f"{key}: invalid input snapshot link")


def anchor(url, label, attrs=""):
    return f'<a href="{escape(url, quote=True)}"{attrs}>{escape(label)}</a>'


def credits(slug):
    if slug == "marine-midnight":
        return ('<p>Data Source: Environment and Climate Change Canada. Contains information licenced under the '
                '<a href="https://eccc-msc.github.io/open-data/licence/readme_en/">Data Server End-use Licence of ECCC</a>. '
                'CoolCode independently converted the local times. ECCC does not endorse this project.</p>')
    if slug == "four-stars":
        return ('<p>Models generated with <a href="https://openstars.smu.ca/ChromaStarSVG/ChromaStarGas.html">'
                'ChromaStar</a> by Dr. Ian Short, Saint Mary’s University. These are synthetic spectra.</p>')
    if slug == "eclipse-hour":
        return ('<p>Source: Independent Electricity System Operator (IESO), Ontario. CoolCode compared April 2024 '
                'hourly generation and Ontario demand. Solar values cover grid-connected plants only.</p>')
    if slug == "five-comparisons":
        return ('<p>Rainfall data from Environment and Climate Change Canada. Contains information licenced under the '
                '<a href="https://github.com/ECCC-MSC/open-data/blob/master/docs/licence/readme_en.md">Data Server '
                'End-use Licence of Environment and Climate Change Canada</a>.</p>'
                '<p>Stellar dates and velocities adapted from Tables 1 and A2, © 2024 T. J. Davidge, '
                '<a href="https://doi.org/10.3847/1538-3881/ad9389">Old Dogs, New Tricks</a>, '
                'under <a href="https://creativecommons.org/licenses/by/4.0/">CC BY 4.0</a>.</p>')
    if slug == "nunavut-basket":
        return ('<p>Nunavut Food Price Survey. Copyright © Government of Nunavut. Independent, '
                'non-commercial comparisons by CoolCode. No affiliation or endorsement is implied. '
                '<a href="https://www.gov.nu.ca/en/copyright">Reproduction terms</a>.</p>')
    if slug == "nova-scotia-ferries":
        return ('<p>Crown copyright © Government of Nova Scotia. Independent, unofficial comparisons '
                'by CoolCode. No affiliation or endorsement is implied. '
                '<a href="https://www.novascotia.ca/copyright">Source terms</a>.</p>')
    if slug == "travel-records":
        return COAST_GUARD_CREDIT + '<p>Historical light descriptions must never be used for navigation.</p>'
    if slug == "ballgames":
        return ('<p>The information used here was obtained free of charge from and is copyrighted by '
                'Retrosheet. Interested parties may contact Retrosheet at '
                '<a href="https://www.retrosheet.org/">"www.retrosheet.org"</a>.</p>')
    if slug == "ip-ranges":
        return ('<p>CoolCode grouped December 2026 City Lite location estimates by network. '
                '<a href="https://db-ip.com">IP Geolocation by DB-IP</a> · '
                '<a href="https://creativecommons.org/licenses/by/4.0/">CC BY 4.0</a>. '
                'A location can describe an entire range and cannot identify where a subscriber lives.</p>')
    if slug == "inspections":
        return ('<p>Contains information licensed under the Open Government License – City of Surrey '
                'and the Open Government Licence – Toronto. Québec intervals calculated by CoolCode '
                'from Gouvernement du Québec, MAPAQ, <a href="https://creativecommons.org/licenses/by/4.0/">CC BY 4.0</a>.</p>')
    if slug == "offshore":
        return ('<p>CoolCode calculated counts and summarized historical roles from the '
                '<a href="https://offshoreleaks.icij.org/pages/database">ICIJ Offshore Leaks Database</a>. '
                'The International Consortium of Investigative Journalists makes the database available under '
                '<a href="https://opendatacommons.org/licenses/odbl/1-0/">ODbL 1.0</a>. Its contents and these '
                'adapted archive summaries use <a href="https://creativecommons.org/licenses/by-sa/3.0/">CC BY-SA 3.0</a>. '
                'An entry alone cannot establish wrongdoing or present ownership. Statistics Canada’s investment '
                'positions describe the whole economy and cannot identify parties in the files.</p>')
    if slug == "aviation-reports":
        return ('<p>Transport Canada publishes the Civil Aviation Daily Occurrence Reporting System (CADORS). '
                'Reports can change as more information arrives. Contains information licensed under the '
                '<a href="https://open.canada.ca/en/open-government-licence-canada">Open Government Licence – Canada</a>.</p>')
    if slug == "gravitational-waves":
        return ('<p>Chirp Room filters and crops <a href="https://doi.org/10.7935/82H3-HH23">GWTC-1 strain records</a> '
                'from the LIGO Scientific Collaboration, Virgo Collaboration and KAGRA via GWOSC. '
                'These comparisons use the modified traces under '
                '<a href="https://creativecommons.org/licenses/by/4.0/">CC BY 4.0</a>.</p>')
    if slug in {"copy-requests", "atip-requests"}:
        return ('<p>Contains information licensed under the '
                '<a href="https://open.canada.ca/en/open-government-licence-canada">Open Government Licence – Canada</a>.</p>')
    if slug == "fediverse":
        return ('<p>Counts grouped and shares calculated from <a href="https://fedidb.com/datasets">'
                'FediDB weekly datasets</a> under <a href="https://creativecommons.org/licenses/by/4.0/">CC BY 4.0</a>.</p>')
    if slug == "beach-stations":
        return ('<p>Contains information from Halifax Regional Municipality under the '
                '<a href="https://data-hrm.hub.arcgis.com/pages/open-data-licence">Halifax Open Data Licence</a>.</p>')
    if slug == "recycling":
        return ('<p>Nova Scotia listings come from Divert NS. Contains information from the Government of Manitoba, '
                'licensed under the <a href="https://www.gov.mb.ca/legal/copyright.html">'
                'OpenMB Information and Data Use License (Manitoba.ca/OpenMB)</a>.</p>')
    if slug == "mark-histories":
        return ('<p>Contains data licensed by Her Majesty the Queen in right of Canada, as represented by '
                'the Minister of Industry, the minister responsible for the administration of the '
                'Canadian Intellectual Property Office. '
                '<a href="https://ised-isde.canada.ca/site/canadian-intellectual-property-office/en/'
                'terms-and-conditions-use-canadian-intellectual-property-data">CIPO terms of use</a>.</p>')
    if slug == "wrecks":
        return ('<p>Maritime Museum of the Atlantic records contain information licensed under the '
                '<a href="https://support.novascotia.ca/services/open-data-portal-licence">'
                'Open Government Licence – Nova Scotia</a>.</p>')
    return COAST_GUARD_CREDIT if slug in ("lights", "lightkeepers") else ""


def shared_credits(collections):
    sources = ("marine-midnight", "four-stars", "eclipse-hour", "nova-scotia-ferries", "five-comparisons", "nunavut-basket", "ballgames", "ip-ranges", "inspections", "offshore",
               "aviation-reports", "lights", "mark-histories", "fediverse", "beach-stations",
               "recycling", "copy-requests", "gravitational-waves")
    # The same Coast Guard credit covers all three light collections.
    active = set(collections)
    if active.intersection({"lightkeepers", "travel-records"}):
        active.add("lights")
    return "".join(credits(slug) for slug in sources if slug in active)


def evidence_list(row, *, featured=False):
    items = []
    for item in row["evidence"][:2] if featured else row["evidence"]:
        label = (anchor(item["url"], item["label"]) if not featured and item.get("url") else escape(item["label"]))
        items.append(f'<li><span>{label}</span><strong>{escape(item["value"])}</strong></li>')
    attributes = ' data-feature="evidence"' if featured else ""
    return f'<ul class="evidence-values"{attributes}>' + "".join(items) + "</ul>"


def proof_links(row, *, featured=False):
    record_attr = ' data-feature="record"' if featured else ""
    source_attr = ' data-feature="source"' if featured else ""
    label = "Open in " + row["toolName"] if row.get("toolName") else "CoolCode record"
    return ('<div class="proof-links">' + anchor(row["record"], label, record_attr)
            + anchor(row["source"], row["publisher"], source_attr) + "</div>")


def fact_card(row):
    title = escape(row.get("prompt", row["title"]))
    input_link = anchor(row["input"], "Inspect the input snapshot") if row.get("input") else ""
    play_link = ""
    if row.get("topicSlug") == "data-drawer":
        game = "/datadrawer/yearbook/?play=" + row["id"].removeprefix("drawer-") + "#guess"
        play_link = anchor(game, "Play this chart")
    return f'''<article class="fact-item" data-terms="{escape(row['title'])}" id="{row['id']}" data-fact-card>
      <h3><a href="#{row['id']}">{title}</a></h3><p class="statement">{escape(row['fact'])}</p>
      {proof_links(row)}{play_link}
      <details class="working"><summary>Check the evidence</summary>
        <p>{escape(row['method'])}</p>{evidence_list(row)}
        <p class="edition">{escape(row['snapshot'])}</p>{input_link}
      </details></article>'''


def section_head(title, intro, action):
    return f'''<div class="page-head"><div class="wrap page-head-inner"><div>
      <h1>{escape(title)}</h1><p>{escape(intro)}</p></div>{action}</div></div>'''


def featured_panel(row):
    return f'''<section id="fact-feature" class="featured-fact" data-id="{row['id']}" aria-labelledby="feature-heading">
       <div class="feature-head"><p data-feature="topic">{escape(row['topic'])}</p>
         <button type="button" id="fact-shuffle" hidden>Show another fact</button></div>
       <p id="shuffle-status" class="sr-only" role="status"></p>
       <div class="feature-body"><div><h2 id="feature-heading" data-feature="title">{escape(row.get('prompt', row['title']))}</h2>
       <p data-feature="fact">{escape(row['fact'])}</p>
       {anchor(row['permalink'], 'See the evidence', ' class="calculation-link" data-feature="link"')}</div>
       <div class="feature-evidence">{evidence_list(row, featured=True)}
       <p class="edition" data-feature="edition">{escape(row['snapshot'])}</p></div></div>
       {proof_links(row, featured=True)}</section>'''


def quiz_action(href, label):
    return anchor(href, label, ' class="action"')


def topic_description(slug, rows):
    return TOPIC_DESCRIPTIONS.get(slug, f"Explore {rows[0]['topic'].lower()} through the records.")


def browse_prompt(row):
    """The library can include several reviewed questions while tool headers keep one."""
    return row.get("prompt") or (row["question"] if row.get("browseQuestion") else None)


def reader_questions(bank, answers=(), examples=()):
    rows = [r for r in bank if browse_prompt(r)]
    priority = {slug: i for i, slug in enumerate(SPOTLIGHT)}
    rows.sort(key=lambda r: (priority.get(r["topicSlug"], len(priority)), r["topic"]))
    head = section_head("Questions worth asking",
                        "Expand a question for a short answer and its sources. Questions marked “Open tool” take you straight to the records so you can investigate.",
                        quiz_action("/facts/quiz/", "Try the quiz"))
    cards = [questions.card(r) for r in answers]
    groups = sorted({r['group'] for r in (*answers, *examples)} | {questions.GROUPS.get(r['topicSlug'], 'Everyday records') for r in rows})
    filters = ''.join(f'<option>{escape(group)}</option>' for group in groups)
    for row in rows:
        owner = urlsplit(row["record"]).path.split("/")[1]
        label = row.get("toolName", row["topic"])
        cards.append(f'''<details class="reader-question" data-group="{escape(questions.GROUPS.get(row['topicSlug'], 'Everyday records'))}" data-fact-card data-terms="{escape(row['topic'] + ' ' + row['question'] + ' ' + owner)}">
          <summary><span class="reader-label"><span class="finder-preview" aria-hidden="true"
            data-finder-kind="fact" data-finder-tool="{escape(owner)}"></span>{escape(label)}</span>
            {escape(browse_prompt(row))}</summary>
          <p>{escape(row["fact"])}</p>
          <p>{anchor(row["permalink"], "Check the evidence")} · {anchor(row["record"], "Explore the record")}</p>
          </details>''')
    cards.extend(questions.exploration_card(row) for row in examples)
    return head + f'''<div class="wrap content">
        <div class="list-top"><p id="fact-count" role="status">{len(cards)} questions</p>
          <div data-fact-search="questions" hidden><label for="fact-search">Find a question or tool</label>
            <input type="search" id="fact-search" placeholder="Try citizenship, tuition, tides or donations">
            <label for="question-group">Browse by subject</label>
            <select id="question-group"><option value="">All questions</option>{filters}</select></div></div>
        <nav class="question-tips" aria-label="Question type" hidden>
          <a href="/facts/questions/" data-kind="all">All questions ({len(cards)})</a>
          <a href="/facts/questions/?answers=1" data-kind="answers">Read answers ({len(rows)+len(answers)})</a>
          <a href="/facts/questions/?explore=1" data-kind="explore">Explore tools ({len(examples)})</a>
          <a href="/facts/questions/?try=1" data-kind="try" id="try-questions">Interactive examples ({sum(bool(r.get("model")) for r in answers)})</a>
        </nav>
        <p id="fact-empty" hidden>No matching questions. Try a shorter search, another subject or all questions.</p>
        <div class="fact-list reader-list">{"".join(cards)}</div>
        <p>{anchor("/facts/", "Browse all facts")} · {anchor("/ask/", "Ask the Record")}</p><details class="data-credit"><summary>Source credits and licences</summary>{shared_credits({r["topicSlug"] for r in rows})}</details></div>'''


def landing(collections, featured, shelf=""):
    total = sum(len(rows) for rows in collections.values())
    intro = f"Explore {total} findings across {len(collections)} subjects. Follow any fact back to the tool and original records, or try a five-question quiz."
    head = section_head("Interesting facts", intro, quiz_action("/facts/quiz/", "Take the quiz"))
    cards = []
    for slug, rows in collections.items():
        topic = rows[0]["topic"]
        pick = next((row for row in rows if row["id"] == TOPIC_STARTERS.get(slug)), None)
        if pick is None:
            pick = next((row for row in rows if row["id"] != featured["id"]), rows[0])
        cards.append(f'''<article class="collection-card"><p class="card-count">{len(rows)} facts</p>
            <h3>{anchor(f'/facts/{slug}/', topic)}</h3><p>{escape(topic_description(slug, rows))}</p>
            <p class="sample-link">{anchor(pick['permalink'], pick.get('prompt', pick['title']))}</p></article>''')
    search = '''<section id="library-search" aria-label="Search all facts" hidden>
      <label for="library-query">Search all facts</label>
      <input id="library-query" type="search" autocomplete="off" placeholder="Try Halifax, salmon or a tool name">
      <p id="library-count" role="status"></p><ul id="library-matches"></ul></section>'''
    picks = [anchor(f"/facts/{slug}/", collections[slug][0]["topic"]) for slug in SPOTLIGHT if slug in collections]
    recent = ('<nav class="recent-facts" aria-label="New subjects"><strong>New subjects</strong>'
              + "".join(picks) + '</nav>') if picks else ""
    return head + '<div class="wrap content">' + search + recent + featured_panel(featured) + shelf + (
        '<section class="collections" aria-labelledby="subject-heading"><h2 id="subject-heading">'
        'Browse by subject</h2><div class="collection-grid">' + "".join(cards) + '</div></section>'
        + (shared_credits(collections)) + '</div>')


def record_paths(slug, collections, answers):
    """Connect each record collection to its explanation and the other two quizzes."""
    if slug == "vancouver-web":
        return ('<nav class="trail" aria-label="Explore Vancouver’s web archive">'
                '<a href="/field-notes/vancouver-web-archive-april-2017/">Why two days in April matter</a> · '
                '<a href="/archiveweight/">Compare formats by count and size</a> · '
                '<a href="/webhistory/#vancouver">Explore all 15 files</a></nav>')
    if slug == "processing-times":
        return '<p><a href="/field-notes/ircc-processing-times-by-country/">Compare all four estimates for your application location</a></p>'
    series = {"committee-hearings": "train-reliability", "heritage-photos": "cape-spear-two-lighthouses",
              "tender-notices": "tender-delivery-region"}
    if slug not in series:
        return ""
    question = next(row for row in answers if row["slug"] == series[slug])
    explanation = anchor("/facts/questions/" + question["slug"] + "/", question["title"])
    quizzes = [anchor("/facts/quiz/?topic=" + key, collections[key][0]["topic"])
               for key in series if key != slug]
    return (f'<nav aria-label="Explore more records"><p>{explanation}</p>'
            f'<p>Try another five-question quiz · {" · ".join(quizzes)}</p></nav>')


def topic_page(slug, rows, related=""):
    title = rows[0]["topic"]
    if slug == "data-drawer":
        related += '<nav class="trail" aria-label="Explore the archive"><a href="/datadrawer/yearbook/">Compare two years</a> · <a href="/datadrawer/yearbook/#guess">Guess the ending</a> · <a href="/datadrawer/#find">Search all charts</a></nav>'
    head = section_head(title, topic_description(slug, rows),
                        quiz_action(f"/facts/quiz/?topic={slug}", "Quiz me on this subject"))
    return head + f'''<div class="wrap content">
      <nav class="trail" aria-label="Breadcrumb">{anchor('/facts/', 'All interesting facts')} <span aria-hidden="true">/</span> {escape(title)}</nav>{related}
      <section aria-labelledby="fact-list-heading"><div class="list-top"><div>
        <h2 id="fact-list-heading">Findings</h2><p id="fact-count" role="status">{len(rows)} facts</p></div>
        <div data-fact-search hidden><label for="fact-search">Search this subject</label>
        <input type="search" id="fact-search" placeholder="Search the findings" autocomplete="off"></div></div>
        <p id="fact-empty" hidden>No matching facts. Try a shorter search.</p>
        <div class="fact-list">{''.join(fact_card(row) for row in rows)}</div>
      </section>{credits(slug)}</div>'''


def quiz_page(collections, sample):
    count = sum(len(rows) for rows in collections.values())
    options = '<option value="">All subjects</option>' + "".join(
        f'<option value="{slug}">{escape(rows[0]["topic"])}</option>' for slug, rows in collections.items())
    head = section_head("The data quiz", f"Five questions from {count} findings. Pick an answer, then check it against the records.",
                        anchor("/facts/", "Browse facts", ' class="quiet-action"'))
    return head + f'''<div class="wrap content quiz-content">
      <p id="quiz-loading" role="status">Loading the questions…</p>
      <section id="quiz-game" aria-label="Data quiz" hidden>
        <div class="quiz-bar"><label for="quiz-topic">Subject</label><select id="quiz-topic">{options}</select>
        <span id="quiz-round"></span><span id="quiz-score"></span></div>
        <div class="quiz-card"><h2 id="quiz-question" tabindex="-1"></h2><div id="quiz-options" class="quiz-options"></div>
        <div id="quiz-reveal" class="quiz-reveal" hidden><h3 id="quiz-feedback" role="status"></h3>
        <p id="quiz-fact"></p><p id="quiz-method"></p><p class="evidence-hint">Evidence opens in a new tab so you can keep playing.</p><div class="proof-links">
        <a id="quiz-proof" target="_blank" rel="noopener noreferrer">Check the evidence</a><a id="quiz-record" target="_blank" rel="noopener noreferrer">CoolCode record</a><a id="quiz-source" target="_blank" rel="noopener noreferrer">Original source</a></div></div>
        <button class="action" id="quiz-next" type="button" hidden>Next question</button>
        <div class="quiz-summary" id="quiz-summary" tabindex="-1" hidden></div>
        <button class="action" id="quiz-again" type="button" hidden>Play again</button></div>
      </section>
      <noscript><p>The interactive quiz uses JavaScript. Try this sample question or {anchor('/facts/', 'browse all the facts')}.</p></noscript>
      <details class="sample-question"><summary>Sample question and source</summary><h2>{escape(sample['question'])}</h2>
      <p>{escape(sample['fact'])}</p>{anchor(sample['permalink'], 'See the figures behind this answer')}{proof_links(sample)}</details>
      {shared_credits(collections)}</div>'''


def discovery_feed(root, bank):
    """Select standalone statements without copying figures or truncating qualifications."""
    ids = json.loads((root / "facts/discovery-ids.json").read_text(encoding="utf-8"))
    if not isinstance(ids, list) or not ids or not all(isinstance(key, str) for key in ids):
        raise ValueError("facts/discovery-ids.json must list reviewed fact IDs")
    if len(set(ids)) != len(ids):
        raise ValueError("Duplicate discovery fact ID")
    by_id = {row["id"]: row for row in bank}
    feed = []
    for key in ids:
        if key not in by_id:
            raise ValueError(f"Unknown discovery fact ID: {key}")
        row = by_id[key]
        if len(row["fact"]) > 160:
            raise ValueError(f"Discovery fact exceeds 160 characters: {key}")
        # Keep each repeated subject and its URL prefix adjacent for compression.
        feed.append({"topic": row["topic"], "href": row["permalink"], "fact": row["fact"]})
    return feed


def write_fact_pages(stage, root):
    collections = read_collections(root)
    pages = stage / "facts"
    pages.mkdir()
    bank = [row for rows in collections.values() for row in rows]
    for row in bank:
        relative = local_snapshot_path(row.get("input", ""))
        if relative:
            destination = stage / relative
            if not destination.exists():
                destination.parent.mkdir(exist_ok=True)
                shutil.copyfile(root / relative, destination)
    (pages / "bank.json").write_text(json.dumps(bank, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    feed = json.dumps(discovery_feed(root, bank), ensure_ascii=False, separators=(",", ":"))
    (pages / "discovery.json").write_text(feed, encoding="utf-8")
    template = (root / "templates/facts.html").read_text(encoding="utf-8")

    cabinet = (root / "facts/experiences").is_dir()

    def write(path, title, description, content, interactive=False, exhibit=None):
        assets = '' if interactive else '<script type="module" src="/assets/facts.mjs"></script>'
        if path.startswith("questions/"):
            assets += '<script type="module" src="/assets/question-models.mjs"></script>'
        if path == "questions":
            assets += '<link rel="stylesheet" href="/assets/catalogue-marks.css">'
        if exhibit:
            assets += (f'<link rel="stylesheet" href="/assets/try-{exhibit}.css">'
                       f'<script type="module" src="/assets/try-{exhibit}.mjs"></script>')
            assets += (f'<meta property="og:image" content="{ORIGIN}/assets/cab-{exhibit}.png">'
                       '<meta property="og:image:width" content="1200"><meta property="og:image:height" content="630">'
                       f'<meta property="og:image:alt" content="{escape(title)}">'
                       '<meta name="twitter:card" content="summary_large_image">')
        icon = {"broadband": "/assets/modem.svg", "exchanges": "/assets/patch-panel.svg"}.get(exhibit, "/favicon.svg")
        route = "/facts/" + (path + "/" if path else "")
        name = title.removesuffix(" · CoolCode")
        crumbs = [("CoolCode", "/"), ("Interesting facts", "/facts/")]
        if path.startswith("questions/"):
            crumbs.append(("Questions worth asking", questions.BASE))
        if exhibit:
            crumbs.append(("The Curiosity Cabinet", "/facts/try/"))
        if path:
            crumbs.append((name, route))
        schema = {"@context": "https://schema.org", "@type": "CollectionPage" if path in collections or path in ("", "try") else "WebPage",
                  "name": name, "description": description, "url": ORIGIN + route, "inLanguage": "en-CA",
                  "isPartOf": {"@id": ORIGIN + "/#website"},
                  "breadcrumb": {"@type": "BreadcrumbList", "itemListElement": [
                      {"@type": "ListItem", "position": i, "name": label, "item": ORIGIN + url}
                      for i, (label, url) in enumerate(crumbs, 1)]}}
        if path in collections:
            schema["mainEntity"] = {"@type": "ItemList", "itemListElement": [
                {"@type": "ListItem", "position": i, "name": row["title"], "url": ORIGIN + row["permalink"]}
                for i, row in enumerate(collections[path], 1)]}
        metadata = json.dumps(schema, ensure_ascii=False, separators=(",", ":")).replace("<", r"\u003c")
        replacements = {"ICON": icon, "SCHEMA": metadata, "TITLE": escape(title), "DESCRIPTION": escape(description), "CANONICAL": ORIGIN + route,
                        "BROWSE_CURRENT": ' aria-current="page"' if not path else "",
                        "QUIZ_CURRENT": ' aria-current="page"' if path == "quiz" else "",
                        "CONTENT": content, "PAGE_ASSETS": assets,
                        "CABINET_NAV": ('<a href="/facts/try/">Curiosity Cabinet</a>' if cabinet else '')}
        page = re.sub(r"{{([A-Z_]+)}}", lambda match: replacements[match[1]], template)
        directory = pages / path
        directory.mkdir(parents=True, exist_ok=True)
        (directory / "index.html").write_text(page, encoding="utf-8")

    catalogue = root / "data/tools.json"
    tools = json.loads(catalogue.read_text()) if catalogue.exists() else []
    answers = questions.load(root, tools)
    examples = questions.explorations(root, tools)
    if answers or examples or any(browse_prompt(row) for row in bank):
        write("questions", "Questions worth asking · CoolCode", "Can you buy Canadian citizenship? Who measures tides? Explore everyday questions with short answers, interactive examples and original sources.", reader_questions(bank, answers, examples))
    for row in answers:
        write("questions/" + row["slug"], row["title"] + " · CoolCode", row["answer"][0], questions.page(row, answers))
    lead = next((row for row in bank if row["id"] == "keepers-work"), bank[0])
    sample = bank[-1]
    write("", "Interesting facts from public data · CoolCode", "Discover surprising facts about Canada, from lake temperatures and earthquakes to elections and music. Check the source or try a five-question quiz.", landing(collections, lead, curiosity.shelf() if cabinet else ""))
    write("quiz", "Public data quiz · Five questions with verified answers · CoolCode", "Test your knowledge with five questions based on actual measurements and published records. Every answer links to the figures and their original source.", quiz_page(collections, sample))
    topics = root / "data/topics.json"
    by_fact = {row["id"]: row["topicSlug"] for row in bank}
    guides = {}
    if topics.exists():
        for key, guide in json.loads(topics.read_text()).items():
            for task in guide["tasks"]:
                subject = by_fact.get(task.get("fact"))
                if subject:
                    guides.setdefault(subject, {})[key] = guide["title"]
    for slug, rows in collections.items():
        related = curiosity.related(slug) if cabinet else ""
        related += record_paths(slug, collections, answers)
        for key, title in guides.get(slug, {}).items():
            related += f'<p>Explore the guide · {anchor("/topics/" + key + "/", title)}</p>'
        write(slug, f"{rows[0]['topic']} facts and source records · CoolCode", topic_description(slug, rows), topic_page(slug, rows, related))
    if cabinet:
        curiosity.publish(root, write, collections)
