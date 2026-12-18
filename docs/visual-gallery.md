# Visual gallery

Edit `data/visual-gallery.json` and update its editorial date when the collection changes. Choose three distinct featured cards. Link each preview to a registered browser tool, public data connection or published How Canada Works experiment and open the illustrated selection whenever possible. Check links after source changes. The build renders all cards as ordinary links. Filters share a canonical page.

Capture the loaded tool, including any map attribution. Save a 720 × 450 WebP in `assets/visual-data-tools/` and describe what the image shows. A preview illustrates one edition. Counts in rolling tools can change.

## How Canada Works

Edit the collection and individual lessons in `topics/how-canada-works/`. The lesson pages contain the questions, controls, assumptions and source links. Keep calculation functions and the selected NRCan listings in `assets/how-canada-works/model.mjs`. Append new fridge rows after checking the model, capacity, kWh/year and listing ID against NRCan. Keep the existing order so saved links still select the same models. The controls read this list directly. Update the introduction when the selection changes. The other examples use teaching inputs. They need no scheduled downloads.

The SVG illustrations live in `art.mjs`. The controls, explanations and URL fragments live in `lab.mjs`. Add each new lesson to the collection, gallery and browser checks. For a preview, open the default example at 1080 CSS pixels wide and capture the top of `#bench` with a 10 pixel margin. Use the same crop on `#turntable` in Canadian 78s, `#experiment` in Lab Next Door and `#desk` in Measured Here.

Run `node --test tests/how-canada-works.test.mjs`, `python scripts/build.py` and `python tests/browser_smoke.py`. The normal Pages workflow publishes the built site on main. Verify the gallery, lesson links, saved inputs and sitemap after publication.

## Earthquake and crossing examples

Use Chromium at double device resolution. Resize the following captures to 720 pixels wide before cropping.

- At 800 CSS pixels wide, open Quake Echo, select Sechelt in the shaking chart and capture `#chart`. Keep the top 450 pixels.
- At 900 CSS pixels wide, open Border Pulse with `?crossing=peace-arch&day=2026-11-26&compare=2026-11-27#quick`. Capture the wait chart and keep 450 pixels starting 78 pixels down. Check the dates and axes after any layout change.

## Capturing eight more gallery previews

Use each project’s ordinary offline build and committed municipal or archival data. Serve each build at its project path over HTTP. These previews used the December 4, 2026 snapshots. For frequently refreshed tools, keep the preview labelled as an example and check the crop again when recapturing.

Use Chromium at 100% zoom, device scale 1 and viewport height 1000 CSS pixels. Load the gallery link and wait for the records and charts. The table gives viewport width, then the crop rectangle in full-page CSS pixels from the upper left. Adjust to the named visual if fonts or records have moved it.

| Project | Width | x, y, width, height | View |
| --- | ---: | --- | --- |
| dockdiary | 1060 | 358, 2101, 664, 415 | Vancouver Mobi, Helmcken & Burrard, no bikes, morning hours in station time. Keep the legend. A star means fewer than three samples. |
| grid-dark | 790 | 27, 1183, 736, 460 | Fiona, active probing, local time, change from previous week. Select the lowest measured hour. |
| hansardlines | 790 | 27, 516, 736, 460 | Tariff history, March 4, 2025, 50 sittings each side. Include both rates. |
| lastrefill | 1040 | 356, 327, 680, 425 | English Bay example, 250 m, all seasons, washrooms visible. Keep the route strip and gap. |
| ministersays | 1200 | 49, 1300, 688, 430 | Wait for the English prepared-response comparison of tariffs and trade. Capture the five paired rows from 2022 through 2026. |
| roadpulse | 1060 | 53, 1804, 952, 595 | Ontario, all reports, default extent. Scroll the map into view and wait for all visible tiles and markers. Keep the complete OpenStreetMap and road data attribution. Capture a full-page PNG first so the lazy map stays rendered while cropping. |
| sunshineledger | 790 | 19, 405, 752, 470 | Alberta Crown Prosecutor result, median line with recent disclosure rows. |
| transitreceipt | 790 | 39, 2550, 712, 445 | Halifax stop 6107, December 4, 2026, sightings compared with timetable. The gallery link opens the current sample because specific dashboard dates expire after 14 days. For a fresh capture select another day with both early and late first sightings. |

For example, with Playwright Python and a loaded page, capture the rectangle directly using Chromium. For a full-page screenshot, display the unscaled PNG at the top left of a blank page with zero body margin before taking the same crop.

```python
import base64
from pathlib import Path

session = page.context.new_cdp_session(page)
shot = session.send("Page.captureScreenshot", {
    "format": "webp", "quality": 94, "captureBeyondViewport": True,
    "clip": {"x": x, "y": y, "width": width, "height": height, "scale": 720 / width}
})
Path(f"assets/visual-data-tools/{project}.webp").write_bytes(base64.b64decode(shot["data"]))
```

Check the 720 × 450 output at card size, verify the linked controls and update the alternative text if the example changes. Preserve the original data, labels and colours.

## TorIX traffic records

Open the `torix-ratios` gallery link in Chromium at 1200 × 1000 CSS pixels and device scale 1. Wait for fonts and the December 1, 2026 snapshot. Keep the half-speed scenario visible and the matching-date filter off. Use the WebP example above at quality 91. Centre a 1048 × 655 crop horizontally on `.ratio-console`, starting at its top edge. Check the legend, both percentages and the missing rate count.

## Reproduce the six chart previews

Use Chromium with a fresh profile, a 900 CSS pixel viewport height, device scale factor 1.5 and the widths below. Open the gallery card URL, wait for the underlying data and fonts, and leave controls at the linked settings. No data, styling or chart labels were added. The originals used the local project builds listed below, with their files served at the public paths. The same URLs also work on the deployed site. Data and labels can change between editions.

For each selector, add the indicated x and y offsets to the rounded document coordinates of its top-left corner. Include the page scroll offset when converting a viewport rectangle. Capture the resulting rectangle at device resolution with Playwright's full-page screenshot and clip options. Resize the 8:5 crop proportionally to 720 × 450 and encode WebP at quality 91. Check all text and chart edges visually when updating. Use the card ID as the filename.

| Card and linked selection | Local files and revision | Viewport width | Playwright selector | x, y | Crop width × height |
| --- | --- | ---: | --- | --- | --- |
| [atipmetrics](https://coolcode.ca/atipmetrics/#law=ati&year=2024-25&trace=Immigration+Refugees+and+Citizenship+Canada) | `atipmetrics` at `f5b7f41df4` | 1160 | `#trend` | -12, 286 | 512 × 320 |
| [metroeconomy](https://coolcode.ca/metroeconomy/?left=205&right=933&month=2026-11&lag=12&metric=0&span=60#trend-title) | `metroeconomy/dist` at `2ba7676982` | 660 | `#chart` | -22, -191 | 608 × 380 |
| [nightfinder](https://coolcode.ca/nightfinder/?capital=NS&date=2026-12-19#graph) | `nightfinder/dist` at `0f0ea9093e` | 720 | `#graph` | -13, -84 | 656 × 410 |
| [drivecohort](https://coolcode.ca/drivecohort/?model=ST12000NM0007&quarter=2026-Q2#history) | `drivecohort/dist` at `70e32d676b` | 506 | `#rates` | -11, -7 | 464 × 290 |
| [shipwrecks](https://coolcode.ca/shipwrecks/#map-heading) | `shipwrecks/dist` at `8d570a5d10` | 1080 | `#map` | 1, 24 | 544 × 340 |
| [fraudpulse](https://coolcode.ca/fraudpulse/?start=2024-01-01&end=2024-12-31) | `fraud/web` at `7586f87325` | 626 | `h2:has-text("Reporting calendar")` | -22, -25 | 576 × 360 |

ATIP shows the last two fiscal years of the received and closed series. Metro Economy shows the unemployment indicator, both city labels and the complete five-year plot. Nightfinder uses the default Andromeda Galaxy target. Drive Cohort shows all six bars with Q2 2026 selected. Shipwreck Explorer uses the initial Nova Scotia map with no zoom or pan. FraudPulse uses Canada for the full 2024 calendar year. Its calendar appears near the bottom of the reports view.

## Grant payments and labour assessments

Capture both cards from the linked pages in Chromium at double device resolution.

- For LMIA Trail use a 790 CSS pixel viewport, capture `.chart`, resize to 720 pixels wide and centre crop to 450 pixels tall.
- For Research Grants use a 550 CSS pixel viewport and capture the first `.card` on the Chen project page. Fit the whole card inside 720 × 450 on white so both years remain visible.
- For Restroom Reach select Metro Vancouver and capture the regional map at 738 × 430. Fit the entire map into 720 × 450 on white. Keep the scale and the attribution to OpenStreetMap contributors, OpenFreeMap and OpenMapTiles.
- For Violation Sheet open the linked Langley Township property crime chart at 760 × 1700 CSS pixels in light mode. Scroll to the top and capture 712 × 445 starting 24 pixels from the left and 12 pixels above `#measure`. Resize to 720 × 450.

### Government homepage requests

Open the linked Google Analytics comparison. Use the November 22 through December 2, 2026 visits in UTC. Capture the top of `#matrix` in light mode with all six dates visible. Keep the caption, the successful visit counts and the question mark for the Nova Scotia Legislature. Resize to 720 pixels wide and crop the first 450 pixels.

### Crater diameters, time to royal assent and respiratory seasons

Use the linked examples in Chromium in light mode at double device resolution.

- For Crater Shelf capture `.plate` at 750 CSS pixels wide. Fit inside 720 × 450 with a #faf5ea background.
- For Bill Clock capture the whole `.chart` at a 1050 × 1100 viewport and fit it inside 720 × 450 on white.
- For Respiratory Seasons capture `.plot` at 810 CSS pixels wide. Resize to 720 pixels wide, keep the top 434 pixels and pad below with white to 450 pixels.

### Airport traffic, releases, labels, wildlife and internet routes

Use the linked examples in Chromium in light mode at double device resolution. Fit each capture inside 720 × 450 on white unless specified below.

- For Terminal Pulse select 2025 on the Vancouver annual chart and capture `.plate` at 810 CSS pixels wide.
- For Pollutant Ledger use a 1000 × 820 viewport. Include the map key and all of `#map`, including attribution.
- For Maple Label open the drinks question at 880 CSS pixels wide. Capture from the top of the question through 14 pixels below `.choices` and pad with #fffdf7.
- For SARA Atlas capture `.comparison` at 800 CSS pixels wide. Resize to 720 pixels wide and keep the top 450 pixels.
- For Atlas Canada capture `#route-card` at 1040 CSS pixels wide and pad with #faf9ed.

### Oil transport, internet networks, beach samples and recycling

Use Chromium in light mode at double device resolution. Open the linked selections. Fit each capture inside 720 × 450 on white unless specified below.

- For Pipe Pulse use a 1100 × 1000 viewport and capture the barrel comparison with all modes visible.
- For the network comparison capture `#nr-grid` at 1100 CSS pixels wide and pad with #f7f6ef. The example uses the December 4, 2026 directory.
- For Beach Sheet capture the Campbell Point `.panel` at 830 CSS pixels wide and pad with #fffdf7.
- For Route Archaeologist capture `.replay` at 840 CSS pixels wide. Resize to 720 pixels wide and keep the first 450 pixels.
- For Depot Finder capture `#overlap` at 835 CSS pixels wide and pad with #f6f7f2.
- For FediFootprint capture the worldwide software rankings in `.board` at 860 CSS pixels wide. Resize to 720 pixels wide and keep the first 450 pixels.
- For Package Pulse capture `#history` at 940 CSS pixels wide with 2016 selected.

### Record requests, Linux installers and PDF evidence

Use Chromium in light mode at double device resolution. Fit each example inside 720 × 450.

- For ATIP Popularity open the main rankings at 840 CSS pixels wide. Capture x 4, eight pixels above #ranking, width 832 and height 520. Scale to 720 × 450.
- For Distro Pilot capture `#plate` with the server pair at 1024 CSS pixels wide and pad with white.
- For Evidence Lab use a 765 CSS pixel viewport. Capture the width of `#example` from 12 pixels above `#case-choice` to 12 pixels below `#preview` and pad with #faf9ec.

## Chirp Room and Ghost Links

- Open `/chirproom/#merger` at 700 × 1000 with device scale 2. Capture the pitch map and traces at x 22, starting 19 CSS pixels above the figure, width 656 and height 410. Scale to 720 × 450.
- Open `/ghostlinks/old-web/#one-night` at 616 × 1000. Capture the timestamp list at x 20, eight CSS pixels above the panel, width 576 and height 360. Scale to 720 × 450.

### Two coasts and the winter sky

Use a device scale of 1. For Orion, open the connection at its initial time and
1100 × 1000. Capture 1040 × 650 from x 30 and 149 pixels above the city panels.
For Sky Geometry open `#demo=orion` at 1280 × 1050 and capture 720 × 450 from
(488, 421). For Nightfinder open `#altitude` at 840 × 1000 and capture 800 × 500
from x 20 and eight pixels below the panel top. Resize each crop to 720 × 450.

For Import Trail use the telescope report at `#origin-chart` with a 1110 × 1100
viewport and device scale 2. Capture 1080 × 675 CSS pixels from x 15 and 260
pixels above the top of `.ranking`. Resize to 720 × 450.

### House voting records

Open the Tako Van Popta summary at 840 × 1000, device scale 1. Capture the
full width from 138 pixels above the top of `.score` for 525 pixels. Resize
to 720 × 450 and check the caption against the visible snapshot counts.

### Langley municipal elections

Open Municipal Ballot with `?area=BC%3ALangley&year=2026` at 1000 × 1000,
device scale 1. Capture 920 × 575 from x 40 and eight pixels above the first
`.record`. Resize to 720 × 450. Each chart uses the leading candidate in its
own race as the maximum.

## December network, ocean, asteroid and public record previews

The homepage starts with the three editorial picks. **Three more visuals** loads a small
index on demand and walks through the remaining cards in file order. The full
gallery, structured list, sitemap images and homepage index all use `data/visual-gallery.json`.
The first three links and the full gallery remain available without scripts.

Capture these examples in Chromium at device scale 1, light mode and a viewport
height of 900 CSS pixels. Wait for the data and fonts. Use the linked settings.
The crop starts at the stated page x and at the rounded document y of the
anchor plus the offset. Use the WebP capture example above. Shared network
evidence and recent DNS replies can change. Recheck the descriptions and
alternative text when replacing the images.

| Example | Viewport width | Anchor | Page x | y offset | Crop width × height |
| --- | ---: | --- | ---: | ---: | --- |
| [boomerang-meter](https://coolcode.ca/boomerang-meter/?date=2026-12-02&direction=6888-6775#route-title) | 760 | `#route-title` | 20 | +166 | 720 × 450 |
| [flybyfiles](https://coolcode.ca/flybyfiles/?pass=2020+CD3%402019-04-04#pass) | 824 | `#name` | 12 | -8 | 800 × 500 |
| [anycastcompass](https://coolcode.ca/anycastcompass/#kroot-city-title) | 760 | `#kroot-city-title` | 0 | -5 | 760 × 475 |
| [backbonecompare](https://coolcode.ca/backbonecompare/?a=5645&b=11260&show=exchanges&record=906#explore) | 1240 | `.explore-grid` | 60 | −6 | 1120 × 700 |
| [gridpulse](https://coolcode.ca/gridpulse/?series=nt&source=supply&metric=0) | 758 | `#plot` | 31 | −159 | 696 × 435 |

## Interactive Canada

The public [Interactive Canada collection](https://coolcode.ca/topics/interactive-canada/) links to working examples in independent tools. Its exchange panel reuses the same markup, measurements and controls as the homepage patch panel. The public page has its own canonical address, appears in the topics index and sitemap, and works as a directory without JavaScript.

Maintain the activities in `scripts/interactive_canada.py` and their searchable previews in `data/visual-gallery.json`. Each participating project provides a full `#play` section and a compact `?embed=1#play` view. The homepage mounts only the selected activity and removes it when switching away, so audio and animations stop. A full-size link remains available. The homepage admin picker gets its choices from the build.

The collection opens with the activities in `ASTRONOMY`. Turn the night sky uses named stars from the IAU catalogue and links to Sky Archive Explorer and Nightfinder. Catch a planet models a transit with a published radius from the NASA Exoplanet Archive and an adjustable comparison star. Its radial velocity and astrometry views show two projections of the same simulated stellar orbit. Keep their direct links in `METHODS` and their separate sky gallery previews in sync with the simulator. The two astronomy activities appear in the Interactive Canada picker at `/starwheel/` and `/transitlab/`.

The DNS activity links to a [saved hour in Manitoba](https://coolcode.ca/anycastcompass/?example=manitoba#map-panel). Keep that link in the collection, homepage and gallery pointed at the same archived example. Capture the full board so the shared IP on the dotted line and all 30 tests are visible together. The main activity continues to use the latest capture. The two stellar motion previews show the Halfway step. Keep the measured shift and the matching point on the graph visible together. Leave changing NASA counts and examples in Planet Papers, where the monthly refresh updates them. Refresh these three previews with `--only manitoba --only velocity --only astrometry`.

Run `python scripts/capture_interactive_canada.py` with Playwright and Chromium to refresh the 720 × 450 previews. Pass `--only starwheel --only transitlab` to refresh just the astronomy pair. For a local server with the same project paths pass `--base http://localhost:8000`. Check each crop and its alternative text. Publish the individual projects first, verify both views, sync the catalogue and README, then rebuild and test the hub before publishing it through Pages. No new recurring capture is needed.


## Network maps and gambling licence fees

For IX Ledger open the Akamai gallery link at 1200 CSS pixels wide. Capture the complete `#net-map` with its Natural Earth credit, fit it within 720 × 450 and centre it. Each expanded cable in the Canadian exchange patch panel also links to the selected ASN with the panel date as the later snapshot.

For Gambling Regulator Watch open the Curaçao fee example at 1050 CSS pixels wide. Keep the default single licence. Capture `#cga`, resize to 720 pixels wide and take the first 450 pixels. Review amounts whenever a schedule changes.

## Commercial fees and public accounts

Use the default project build at 1200 CSS pixels wide. Capture Terminal Pulse `#calculator` and Park Visits `#film`, resize to 720 pixels wide and keep the first 450 pixels. Fit the complete Contaminated Places `.plot` into 720 × 450 with dark teal padding. For Spectrum Explorer select Rogers in Toronto, capture `.pair` at 1150 pixels wide and fit on a pale background. For Ferry Record open Route 30 in fiscal 2026 at `#compare` at 1200 pixels wide, resize the viewport capture to 720 pixels wide and keep the first 450 pixels. The related quiz lives at `/connections/company-costs/`.

## Grid, harbour, flight and spectrum charges

Use the linked calculator defaults in Chromium, light mode, at double device resolution and a viewport height of 1,400 CSS pixels. Wait for the figures and fonts. Capture these full-page rectangles in CSS pixels. Fit each crop proportionally inside 720 × 450, centre it on the colour sampled at its top left and save WebP at quality 91. If a source date moves the calculator, realign the crop to the indicated control. Check figures against the visible rates and update the alternative text after a rate change.

| Card | Width | x, y, width, height | Keep visible |
| --- | ---: | --- | --- |
| gridpulse-rates | 1100 | 14, 416, 1072, 670 | Three shifts, Tuesday demand and the selected 4 pm bill in the first `.panels`. |
| portwindow-fees | 940 | 24, 378, 892, 521 | The 300 m ship controls and four arrival-plus-departure bars. |
| planehere-fees | 824 | 12, 403, 800, 500 | Both Calgary–Vancouver legs and billable distance in `#calculator`. |
| spectrum-annual | 1080 | 80, 468, 920, 390 | Larger group preset, four inputs and both amounts in `.bill`. |

## Child care, internet bursts, Webb time, rent and northern freight

Open each card’s default view at its project path. Use Chromium in light mode, device scale 2 and a 1,250 CSS pixel viewport height. Wait for scripts and fonts before capturing the full page. Crop at the CSS coordinates below, doubling them for the saved image. Fit the crop proportionally inside 720 × 450 and centre it on its top-left pixel colour. Encode WebP at quality 91. Recheck the crop and the amounts in the alternative text whenever the layout or source edition changes.

| Card | Viewport width | x, y, width, height | Keep visible |
| --- | ---: | --- | --- |
| carecompass-funding | 1050 | 50, 531, 950, 585 | Fraser Valley infant controls and the two shares of monthly fees |
| planetpapers-webb | 1100 | 72, 86, 956, 561 | Cycle 5 heading and the full hundred-square observing chart |
| businessbench-rent | 1100 | 15, 406, 1070, 601 | Restaurant example at a 30% rent increase |
| priceatlas-north | 1100 | 148, 811, 804, 534 | Product buttons and both frozen fruit shipment cards |

## Modem lines, airport reports and the price of a busy month

Serve each project build under its public path. In Chromium use light mode, device scale 2, a viewport height of 1150 CSS pixels and the widths below. Open the gallery link, wait for fonts and controls, make the indicated selection and scroll back to the top. Capture the full page. The crop starts at page x and the rounded top of the anchor plus the y offset, all in CSS pixels. Double these coordinates for the screenshot. Fit the crop proportionally inside 720 × 450, centre it on its top-left pixel colour and encode WebP at quality 93. Recheck the figures and alternative text when refreshing.

| Card | Width | Anchor | x | y offset | Crop width × height | Selection |
| --- | ---: | --- | ---: | ---: | --- | --- |
| slowweb-pool | 1070 | `#exchange` | 22 | −14 | 1024 × 592 | Press Dial in once. Keep BUSY, all 72 lights and the extra monthly cost visible. The link starts immediately before this call so visitors can make it. |
| strangeskies-wildlife | 970 | `#experiment` | 23 | −6 | 924 × 578 | 199 feet, no boxes checked. |
| lightkeeper-fees | 970 | `#calculator` | 36 | +133 | 898 × 547 | 100,000 GT and five visits. Keep the ship key. |
| postmarkplaces-money | 970 | `.counter` | 55 | 0 | 860 × 398 | Choose $20.01. Keep the clerk’s receipt and the saving. |
| importtrail-security | 1040 | `#lab` | 78 | +131 | 884 × 518 | Year-end rush, with the peak bar and both amounts visible. |
| trademarktrail-fees | 970 | `#fee-tool` | 42 | −12 | 886 × 558 | CANADARM application 2060180, twelve classes, online. |
| gridpulse-peaks | 1050 | `#lab .actions` | 30 | −14 | 990 × 584 | Move 15 MW out of the first, third and fifth hours in the list. Keep the four-month label. |
| tripbrief | 980 | `#world-map svg` | 43 | −9 | 586 × 366 | Open the world map with all advice levels visible. Keep the Natural Earth credit. |
| burstboard | 1030 | `#compare` | 11 | −2 | 1008 × 630 | Open the linked pair from FRB20220912A and keep the 15 millisecond interval visible. |
| trawldeck | 1170 | first `.deck` | 49 | 0 | 1072 × 670 | Choose American lobster in 2023. Keep the map and summer history together. |
| paygrid | 753 | `.axis` | 30.1 | −7 | 692.8 × 433 | Use the linked customs search on June 20, 2025 with a $100,000 target. |
| lostcode | 880 | `#compare` | 0 | −24 | 880 × 550 | Open the Apollo 11 comparison with both bars and the legend visible. |
| metermath | 1200 | `#across` | 394 | −5 | 772 × 482.5 | Open the Halifax Saturday example and expand the comparison across seven cities. |
| telecompulse | 704 | `#coverage-chart` | 30 | −10 | 644 × 402.5 | Zoom the coverage scale for urban Langley Township and Halifax. |
| oceanobservatory | 820 | first plot figure | 10 | −4 | 800 × 500 | Select the linked Endeavour South peak with readings connected. |
| dispatchledger | 980 | `#changes` | 42 | +9 | 896 × 560 | Rank traffic measures by percentage change. |
| scorecard | 1130 | `#chart` | 67.8 | +2 | 996 × 622.5 | Show the latest public forecasts for 2024. |
| cloud-ledger | 1050 | `#compare` | 42 | 0 | 966 × 603.75 | Compare suppliers for Copilot mentions. |
| ix-ledger-billing | 880 | `#twenty` | 40 | −5 | 800 × 500 | Leave the first spike selected. |
| abusepulse | 880 | `.reason-summary` | 40 | −5 | 800 × 500 | Include the percentages and monthly coverage explanation. |
| maplehosting | 1030 | `#match` | 38 | 0 | 954 × 596.25 | Use the linked December 4, 2026 capture. |
| releasereceipt | 1030 | `#pay-prices` | 57 | 0 | 916 × 572.5 | Select September 2026 in Nova Scotia. |
| enforcementledger | 1000 | `#browse` | 20 | 0 | 960 × 600 | Group the December 4 edition by law. |
| mainstreetcensus | 1000 | `#result` | 36 | 0 | 928 × 580 | Compare automotive repair in the two Langleys. |
| forgottenplaces | 820 | `.quiz` | 20 | −57 | 780 × 487.5 | Open Barkerville before answering. Charles Gentile, 1865, Library and Archives Canada C-088919, public domain. |
| blockedorgone | 1250 | `#day-story` | 303 | 0 | 869 × 543.125 | Compare archive.org in Indonesia and Canada on May 26, 2025. |
| bidwindow | 1100 | `.workspace` | 36 | −12 | 1028 × 642.5 | Choose Nova Scotia delivery and group by buyer. |
| beachsheet-compare | 1040 | `#plot` | 62 | −10 | 916 × 572.5 | Compare Ottawa’s two Petrie Island sites on August 11, 2026. |
| spectrumatlas | 1110 | `#compare` | 25 | +5 | 1060 × 662.5 | Compare terrestrial sites within 25 km of Langley. |
| committeereceipt | 1080 | `#count` | 40 | −5 | 1000 × 625 | Search the hearing directory for artificial intelligence. |

## Rainfall, stellar velocities, Atlantic drift and arcade cabinets

Use each card’s saved link from `data/visual-gallery.json` and the project build under its own path with the shared layout. In Chromium, set the viewport to 1160 × 960 CSS pixels and scale factor 1. Wait for the selected records and chart to load. Round the selector’s top-left coordinates, add the offsets below, and capture with Page.captureScreenshot at 720 divided by the crop width, WebP quality 92. The fact strip above each example can change height.

| ID | Selector | x offset | y offset | Crop in CSS pixels | What to verify |
| --- | --- | ---: | ---: | --- | --- |
| rainbarrel | `#calc` | −18 | −11 | 1144 × 715 | The two July 2025 station cards show 200 L and 0 L extra. |
| plaskettplates | `#lab` | −22 | −2 | 1152 × 720 | Published phases, plate 7282, helium, +200.8 km/s. |
| drifttracks | `.board` | −14 | −11 | 1088 × 680 | February 8, 1990 at 18:00 UTC, buoy 0358188. Keep the track legend. Coastlines from Natural Earth. |
| arcadechronicle | `#matches` | −12 | 65 | 752 × 470 | Centipede and Millipede side by side with the original manual links. |

## A 1995 desk, two benchmarks, two drive-ins and a paycheque

Open each saved selection in `data/visual-gallery.json` with the shared layout at scale factor 1 and a viewport height of 960 CSS pixels. Wait for the example to render. Use the same WebP capture settings as above. The offsets are relative to the rounded top-left corner of the indicated element.

| ID | Width | Selector | x offset | y offset | Crop in CSS pixels | What to verify |
| --- | ---: | --- | ---: | ---: | --- | --- |
| decadebox | 1320 | `.grid` | −39 | −57 | 1248 × 780 | July 1, 1995 at Halifax Stanfield, 16 °C and a $5.59 basket. |
| hardwarebench | 1160 | `#results` | −15 | −74 | 1120 × 700 | Fictional render, 300 and 450 jobs per hour, 150 W for B. |
| cinematrail | 1360 | `.mast` | −115 | 1 | 1320 × 825 | Both BC drive-in tickets with their distinct operating status and dated records. |
| moneyplayground | 1140 | `.desk` | −14 | −78 | 1100 × 687.5 | Bike repair, $100 monthly bill, $120 gap in May and $160 in December. |

## Illustrated topic guides

Open [the guided examples](https://coolcode.ca/topics/visual-data-tools/?guided=1). Choose **Follow the steps** to land on the matching question in a topic guide. A guide and its screenshot also work when scripting is disabled. The filter combines with subject, view and search, and **Surprise me** chooses only from the visible results.

To illustrate an existing task, set its `preview` in [topics.json](../data/topics.json) to the ID of a [gallery card](../data/visual-gallery.json) for that tool. Choose one destination guide per card. The screenshot opens the gallery preset. The question uses that same destination unless it already has a specific selection, record or example. Make different starting points explicit in the instructions. Place required source notices in `scripts/visual_gallery.py`. The gallery, guide and feed share these credits. Keep cards requiring full notices out of the compact homepage picks.

Run the [editorial coverage check](editorial-coverage.md) to review recent additions. Test the question, the preview and the guide link at both phone and desktop widths. Run the build and browser checks above before publishing.

### Captures from December 18, 2026

Use each gallery link with the shared layout in Chromium at scale factor 1. Set the viewport width shown, wait for the example to finish loading and add the offsets to the selector’s rounded top-left coordinates. Capture the specified rectangle with Page.captureScreenshot at 720 divided by the crop width, WebP quality 92, with capture beyond the viewport enabled. Source links in the tool identify each edition. The maps in Midway Atlas, Haunt Atlas and Observatory Atlas use Natural Earth.

| ID | Width | Selector | x offset | y offset | Crop in CSS pixels | What to verify |
| --- | ---: | --- | ---: | ---: | --- | --- |
| accountcheck | 1050 | `#main` | −13 | −24 | 992 × 620 | Use the default fee waiver with 12 months waived. Keep the $180 and $120 bars and the $60 difference. |
| analogbench | 1300 | `#wire-screen` | −19 | −28 | 640 × 400 | Open the Console to HDMI preset. Check the path from Composite out through a converter to TV HDMI in. |
| ballparkdiary | 1400 | `#workspace` | −83 | −18 | 1336 × 835 | Open game TOR199707020. Keep all 13 innings, Toronto’s 7–6 win and the complete Retrosheet notice. |
| benchmarkwalk | 888 | `.spread` | −7 | −14 | 848 × 530 | Open GCM 415133 at the default one-kilometre radius. Keep the illustrated disc, location warning, true north and 29 records. Leave the optional street map off. |
| breachledger | 936 | `.mast` | −9 | 4 | 888 × 555 | Open Protect yourself in a fresh tab. Leave All steps selected and check that all four situations, 0 of 30 checked and the offline copy link are visible. |
| calendarrepair | 1040 | `.work` | −12 | −8 | 992 × 620 | Open the Halifax weekend example with All events selected. Keep both Harbour walk entries and the Film club row with no time zone visible before edits. |
| cameracabinet | 1300 | `.answer` | 7 | 10 | 624 × 390 | Open the Sun 660 model link. Check the 600 film, battery in the pack and eight exposures. |
| cardreceipt | 1160 | `.workspace` | −10 | −10 | 1088 × 680 | Keep the default First year comparison. Include the spending column and both receipts showing $270 and $367. |
| circuitbench | 1200 | `.bench` | −44 | −10 | 1128 × 705 | Leave the default 5 V indicator selected. Check the 330 Ω resistor, 9.09 mA current and 9.89 mA upper estimate. |
| clockdrift | 1456 | `.panel` | −164 | −14 | 1448 × 905 | Keep Bench clock at 7 days, Full log and Delay. Wait for reading 169, +0.0531 s per day and both plots. |
| consolechronicle | 1140 | `#matrix` | −17 | −12 | 1104 × 690 | Open the DOL-001 USA component link. Check DOL-101 USA in the second column and the highlighted Component row. |
| cordcutbench | 760 | `#results` | −16 | 4 | 720 × 450 | Keep the default six months of sports and Year 1 selected. Show all 12 bar pairs, the January breakdown and the June break-even month. |
| explainthelight | 1160 | `.figure` | −10 | −72 | 640 × 400 | Open Manitoba flash and wait for the sky compass. Keep the northeast sector, orange peak, 11-second offset and uncertainty statement. |
| glacierledger | 1072 | `.board` | 4 | 0 | 1000 × 625 | Open the 2014–2023 comparison with 2023 selected. Keep both plots, the estimate label for Peyto, the missing value for Place in 2014 and the slider. |
| hauntatlas | 1290 | `#explorer` | −21 | −19 | 1232 × 770 | Open Banff Springs Hotel with the answer hidden. Check the Alberta marker on the Natural Earth map and the 1926–28 entry. |
| illusionlab | 1400 | `#photo` | 3 | 17 | 696 × 435 | Open Lighthouse in Camera view. Keep the tower on the palm and all four white frame corners visible. |
| midwayatlas | 1024 | `.filters` | −10 | −17 | 960 × 600 | Open World Waterpark with all filters clear. Check the Edmonton ticket and red Alberta marker on the Natural Earth map. |
| observatoryatlas | 1080 | `figure` | −6 | −11 | 664 × 415 | Open the Dominion Astrophysical Observatory place link. Keep Saanich selected in gold, the other matches and the approximate location note. |
| puzzlepress | 1216 | `#issue` | −67 | 1 | 1104 × 690 | Open On the midway, Classic issue 1997, before selecting a letter. Keep the 10 × 10 grid, all eight words and both print buttons. |
| repairreceipt | 1050 | `.workspace` | −13 | −25 | 992 × 620 | Keep the default refrigerator with a $240 repair and four extra years. Show the $120 difference and $360 break-even quote. |
| returnledger | 1360 | `.stats` | −132 | −10 | 1344 × 840 | Use a fresh browser profile and leave the example ledger untouched. Check all four purchases and the $74.50 pending total. Dates move with the day of capture. |
| roadplanhistory | 1045 | `.matrix` | −14 | −14 | 640 × 400 | Open `#project=argyle`. Keep the full legend and all five plan rows. The last row starts its listings in 2028. |
| stationkit | 1216 | `.bench` | −34 | −12 | 1208 × 755 | Leave Sable Island on the saved temperature sample in Celsius with Raspberry Pi selected. Check the sample date, 4.3 °C and 76% humidity. Refresh the alt text when the sample changes. |
| tidedial | 1160 | `#clock` | −16 | −12 | 1072 × 670 | Open Vancouver station 07735 at 10:00 UTC on December 18, 2026. Leave it paused at 57.4° and keep the navigation warning and both half-turn durations. |
| unexplainedfiles | 1332 | `#comparison` | −12 | −89 | 808 × 505 | Open Shag Harbour with Montréal selected for comparison. Keep both witness accounts, both findings and their source numbers. |
| postmark-openings | 992 | `#map` | −13 | −12 | 936 × 585 | Open `/postmarkplaces/archive/#mode=map&decade=1910` with all regions selected. Keep the 4,619 openings, Saskatchewan’s 1,037, the Natural Earth credit and the note on reopenings. |
