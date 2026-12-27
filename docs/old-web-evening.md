# [An Evening Online](https://coolcode.ca/topics/what-happened-to-old-websites/#evening=1999)

Start at 7 pm in a Canadian community between 1984 and 2026. The experience lives in [Old Web Explorer](old-web.md) alongside [Canada by Year](old-web-canada.md). It reuses that guide’s national accounts and adds evidence tied to a place and year.

Try [Willowdale in 1984](https://coolcode.ca/topics/what-happened-to-old-websites/#evening=1984&city=citywillowdaleon), [Langley in 1993](https://coolcode.ca/topics/what-happened-to-old-websites/#evening=1993&city=citylangleybc) or [Halifax in 1999](https://coolcode.ca/topics/what-happened-to-old-websites/#evening=1999&city=cityhalifaxns). Open **Line** to inspect the local evidence. Visit a bulletin or web stop to reveal its source.

## Try the same download on two Toronto lines

The [University of Toronto’s November 1999 figures](https://data.utoronto.ca/wp-content/uploads/2024/06/Facts-Figures-2000.pdf#page=77) put the modem ceiling at 56 kbps. The campus high-speed offer opened with a 960 kbps ceiling. Its first entry shows zero active users. The two lines offer a useful comparison of advertised capabilities, with no assumption that a typical Toronto home had either one.

Open [the 56 kbps setup](https://coolcode.ca/topics/what-happened-to-old-websites/#evening=1999&city=citytorontoon&line=56). Connect, open **Music** and request *Aurora Loop*. The model gives the 2,048,921-byte file 5 minutes 26 seconds. Give someone the phone, reconnect and check how much of the file remains. Repeat on [the 960 kbps setup](https://coolcode.ca/topics/what-happened-to-old-websites/#evening=1999&city=citytorontoon&line=960) for a 19-second transfer. Both estimates exclude setup and interruptions.

## Session and clock

[evening-model.mjs](../assets/old-web/evening-model.mjs) resolves exact-year records, builds the choice of lines and tracks time. [evening.mjs](../assets/old-web/evening.mjs) renders the session, loads the corresponding data files and handles the optional sounds. The year, place identifier and decimal kbps go in the URL fragment. Use **Copy setup link** to share the starting conditions. Reloading or changing setup clears the in-memory session. Replies and chat choices stay in the tab. A signed-off session can export a plain-text log.

The messages, characters, replies, illustrations, sounds and phone interruption are reconstructions. The app makes no telephone call and sends no mail. Earlier years use a bulletin menu or network directory. The reader presents accounts of the selected year, with local stops first and other Canadian stops clearly identified. These accounts can combine events from different months. Source links open separately. A browser release establishes a date and gives the reader a period label. The reader runs in the visitor’s current browser.

Line choices include documented capabilities and hypothetical comparisons. No simulated rate establishes a subscription, availability at an address or real-world throughput. A transfer occupies one line, with elapsed seconds given by `ceil(bytes × 8 / (kbps × 1000 × 0.9))`. Reading, replying, visiting a stop and chatting advance the simulated clock. A running transfer can finish during those actions. The automatic clock pauses while the tab is hidden. The phone choice applies to long modem transfers. Reconnecting can resume a paused file. Signing off cancels an incomplete transfer. Only completed files contribute to the receipt’s byte total.

## Evidence and scope

The checked-in files live in [assets/old-web/data](../assets/old-web/data/). A locality appears when at least one source supports it in the selected year. A directory entry, an offer, a web event and a coverage estimate describe different things. The place menu changes with the available sources. Changes in menu size cannot measure internet adoption. Place identifiers fold punctuation, case and accents and include the region. Historical names, communities, telephone exchanges, suburbs and census subdivisions can overlap.

- [Provider records](../assets/old-web/data/evening-providers.json) identify the source, year, place labels, circumstances and optional rate. Campus services may have restricted eligibility. The 2026 dial-up directory records a listing observed that year. Its publication date, working status and local-call cost remain unverified.
- [Interactive stops](../assets/old-web/data/evening-stops.json) pair original prompts and reveals with source links. A stop without a city adds national context. Review these records and the provider notes individually when updating them.
- [Canada by Year](old-web-canada.md) documents the shared historical accounts, Statistics Canada survey figures, Canadian streaming milestones, browser dates from MDN and [Shareware Shelf](https://coolcode.ca/sharewareshelf/) package sizes from the Internet Archive’s Tucows collection. The archive record date can differ from the file version. Only the file size enters the simulation. Historical executables stay in the archive.
- The downloadable bulletin is an original digest generated locally. Its transfer size comes from the encoded text. The music option from 1996 onward uses *Aurora Loop*, an original CoolCode synth recording created for this experience. Its duration is 128 seconds at 128 kbps. The browser can play or save the track after the simulated transfer.

### 2015 locality folders

The [DMOZ contributors’ 2015 RDF edition](https://archive.org/details/dmoz-rdf-20150327) is marked [CC BY 3.0](https://creativecommons.org/licenses/by/3.0/). DMOZ contributors created the directory. [Directory Days](https://coolcode.ca/webhistory/directorydays/) grouped categories, removed page addresses and descriptions, normalized hostnames and counted placements and distinct hosts. The March 22 content dump was archived March 27. This extract retains locality labels, folder paths and the two totals. Several placements can point to one host. A folder records where editors filed a link. The server, publisher or visitor could be elsewhere.

### 2016–2025 coverage and prices

Adapted from the Canadian Radio-television and Telecommunications Commission (CRTC) via [Telecom Pulse](https://coolcode.ca/telecompulse/). Contains information licensed under the [Open Government Licence – Canada](https://open.canada.ca/en/open-government-licence-canada).

[Mobile and broadband availability, Table 9](https://open.canada.ca/data/en/dataset/bd41f23a-6dbc-45ee-9419-422153aff567) supplies estimated coverage for 50 Mbps down and 10 Mbps up with unlimited data. The importer divides the covered estimate by the matching base of usual-resident dwellings within the same census subdivision, population centre type, reserve flag and year. It keeps separate rows for the subareas, preserves zero coverage and omits missing pairs. The CRTC identifies the 2025 high-speed figures as preliminary. See the [facilities survey methodology](https://crtc.gc.ca/eng/publications/reports/PolicyMonitoring/fac.htm).

[Reported prices](https://open.canada.ca/data/en/dataset/8bde476f-49e1-455d-9705-77e6ffab72ca) come from detailed 50/10 Mbps offers in the CRTC pricing survey. Each group reports the count, minimum and maximum positive monthly price in nominal Canadian dollars for the same named exchange, province or territory, survey market and year. The survey date is December 1. An exchange may cover a different area from a similarly named census subdivision. The speed label alone cannot establish that a quoted plan has unlimited data. See the [pricing methodology](https://crtc.gc.ca/eng/publications/reports/PolicyMonitoring/comm.htm). The separate 2026 ISED bands below use a different geography and measure.

## Rebuild and test

Normal builds use the committed extracts. Run the following from the repository root with Python 3.10 or newer. The directory, CRTC and ISED importers reuse cached files and fetch missing inputs. Keep the cache outside the checkout, especially the original FidoNet directories. Retain an edition’s inputs for reproducibility. Use a fresh cache for a deliberate refresh, review source dates and record counts, and inspect the changed JSON before committing.

```sh
cache=$(mktemp -d)
data=assets/old-web/data
python scripts/old_web/prepare_evening.py --cache "$cache/collections" --output "$data"
python scripts/old_web/prepare_evening_fido.py "$data/evening-fido.json" --cache "$cache/fido"
python scripts/old_web/prepare_evening_broadband.py "$data/evening-broadband.json" --cache "$cache/broadband"
```

For an offline FidoNet rebuild, supply a populated cache of year-named files and pass `--manifest` with the pinned BBS Atlas edition file. The FidoNet and broadband importers verify source checksums. Update the reviewed lists and checksums when an edition changes. Keep the manually sourced provider and stop records alongside the generated files. Review the year bounds and supplement selection in both JavaScript modules before adding another year.

To regenerate the optional soundtrack, install NumPy and FFmpeg with the libmp3lame encoder. Render to a temporary file first. Check its duration and size before replacing [aurora-loop.mp3](../assets/old-web/aurora-loop.mp3). If the encoder changes the byte count, update `trackBytes` and the example timings above.

```sh
python scripts/old_web/evening_song.py "$cache/aurora-loop.mp3"
```

Use Node.js for the model checks. Install the repository’s browser dependencies and Chromium for the browser test. The test reads the local build under `dist/`.

```sh
node --test tests/old-web-evening.test.mjs
python scripts/build.py
python tests/old-web-evening-browser.py
```

### Canadian FidoNet directories

The [NodelistDB archive](https://nodelist.fidonet.cc/nodelists) supplies one dated snapshot per year, 1984–2026. The data include 765 Canadian localities and 4,062 locality-year matches. Names follow the records of the day, including suburbs, former municipalities and communities such as Rankin Inlet, listed in the Northwest Territories in 1992. A gap means we found no reviewed match in that snapshot. The data cannot establish that a place lacked service. FidoNet was a bulletin board network. Counts describe directory entries, which can share equipment. They cannot tell us how many internet providers, boards, callers or subscribers there were.

The [December 1984 text list](https://nodelist.fidonet.cc/download/nodelist/fidonet/1984/nodelist.363) supplies one public Willowdale example. We exclude two restricted Ontario entries and use the upper figure in the header’s 300/1,200 baud specification. The [May 1985 fixed-width list](https://nodelist.fidonet.cc/download/nodelist/fidonet/1985/nodelist.136) supplies seven Ontario and Alberta entries at 1,200. From 1986, the importer uses [BBS Atlas’s pinned manifest](https://github.com/jsdyer/bbsatlas/blob/86c07bd61ad666ecc5294e6925a634b690b59fc2/config/edition.json), ordinary entries with a blank keyword field, and exact normalized matches against reviewed locality and province or territory combinations. Administrative, private, down, hold and hub records are excluded. The additional localities use the same rule, restricted to Zone 1 when zones are present.

Rates and names are independent examples. For 1986 onward, both omit mail-only and listed-node-only flags. The rate represents the most frequent nominal modem capability among eligible listings with a telephone field in standard North American form. Each contributes its highest recognized protocol flag from [FTS-0005.003, fields 7–8](https://brainpatchworkdx.com/viewtopic.php?t=5). Without a recognized flag, only 300, 1,200 or 2,400 is accepted from field 7. Ties favour the lower rate. The numbers do not measure actual transfer speeds. The system example is the most frequent reviewed title, breaking ties alphabetically. Operator names, contact details and unreviewed system titles stay out of the extract.

Rebuild with Python 3.10 or newer using the importer and destination JSON path. SHA-256 checks protect against accidental source changes. An optional private cache can hold raw files named by four-digit year outside the repository. Only publish the derived JSON.

### 2026 community coverage

[Innovation, Science and Economic Development Canada, National Broadband Data](https://open.canada.ca/data/en/dataset/00a331db-121b-445d-b119-35dbbe3eedd9) provides the December 3, 2026 household coverage bands and community points. The [Canadian hexagonal grid](https://open.canada.ca/data/en/dataset/4129e42c-bfa6-40f1-9b2a-19dc04136bb4) supplies centre coordinates, dated November 8, 2023. Contains information licensed under the [Open Government Licence – Canada](https://open.canada.ca/en/open-government-licence-canada). The [Broadband Atlas](https://coolcode.ca/broadbandatlas/) regional extracts supply the joined data.

For each community point, we choose the nearest cell centre in its published region, breaking equal-distance ties in source order. Distances use the same 6,371 km radius as Broadband Atlas. A cell covers about 25 km². The percentage describes the reported share of households in that cell with access to 50 Mbps downstream and 10 Mbps upstream. A zero refers only to this threshold. It cannot establish a lack of internet, speeds at a particular address, or the share of residents who subscribed.

Of 13,042 points, 12,446 remain across all 13 provinces and territories. We skip 511 points with ambiguous names after normalizing case, punctuation and accents within a region, four with uncertain characters, 48 beyond five kilometres from the closest mapped centre and 33 whose nearest cell lacks a coverage estimate. We never substitute a more distant measured cell. We round distance only after applying the limit. Multiple communities may share a cell. The December snapshot stays fixed here. Linked regional reports may change as Broadband Atlas updates.

The importer reads the Atlas community list, manifest and 13 regional JSON files. Pass the output filename and a cache directory using `--cache`. Retain this cache for future rebuilds. File checksums prevent mixing new observations with the December edition.
