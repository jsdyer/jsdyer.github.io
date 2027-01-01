# Editing the homepage

The hub build publishes the homepage at `/`. A plain homepage visit deals a random visual from the ones this tab has yet to show. With scripting disabled, the page opens at **Halifax shopfronts** in the 1890–91 directory. The picker groups the exhibits by subject. Every exhibit also has a direct address, such as `/shopfronts/` or `/lakes/`, with its own title, introductory question, rendered example and source links. The tool directory below the exhibits uses the main homepage’s catalogue.

The homepage and Site News have their own search listings. Individual views of the same homepage keep their existing indexing rules. Link to each section directly, for example `/news/`, `/link/` or `/latest/`. The classic directory stays at `/v1/`.

The build assembles optional sections in a temporary folder before publishing them at the site root. Keep source paths such as `v2/assets/` in the repository. The build rejects collisions with other tools and shared assets. See `scripts/home_routes.py`.

GitHub Pages serves a small forwarding document at each former HTML address under `/v2/`. JavaScript preserves query strings and fragments. Without JavaScript the fallback goes to the section landing page. Feeds, downloads, buttons and other embeds keep a working copy at the earlier address. The separate postcard rendering step also creates these copies for generated cards. Keep both sets of addresses working when updating the build. Site News retains its historical counter ID across the move.

## Choose the opening visual

Open [Main homepage in Admin](https://coolcode.ca/admin/#main-home). Choose **Shuffle all visuals on each visit** or pin an individual opening visual. You can also select up to four shortcuts beside the main question and up to four browser tools below the opening section. Empty lists hide the corresponding section. The original homepage retains its separate four-tool lineup. Shared announcements, pinned links and the poll still apply to both layouts.

Saved selections take effect on the next visit without rebuilding Pages. Direct visual links keep their own selection. The default needs no network settings. The browser keeps a session-only list of opening IDs in `cc-visuals-seen`. Each ID appears once per cycle and consecutive cycles start on a different ID. With storage blocked, selection still works but a repeat is possible. Named visual addresses, query strings and section bookmarks bypass the draw. Back restores the original opening. The old default setting `shopfronts` now means shuffle. An explicit Halifax pin uses `fixed-shopfronts` in the editor. The public address stays `/shopfronts/`.

The Latest in the data section follows Field Notes. It gives three short headlines, with dates and links to the full edition. Subjects rotate between visits and the selector gives other tools in each subject a turn before repeating a source. The full feed, the RSS address and the 24-hour, 7-day and 30-day controls are unchanged.

The build writes `/visuals.json` from `EXHIBITS` for the editor. The homepage resolves the selected IDs against its own picker and tool catalogue. After changing those sources, rebuild the site, run the browser tests and publish through Pages.

## Astronomy Picture of the Day

The [astronomy section](https://coolcode.ca/#astronomy) displays the newest dated Astronomy Picture of the Day (APOD) with the supplied creator credit and a link to the same NASA entry. The APOD editors confirmed this use in the named, linked APOD context on December 8, 2026. Individual creators retain their rights. This does not grant independent use elsewhere.

The existing six-hour highlights job reads NASA’s APOD Basic feed in `scripts/apod_panel.py` and saves recent metadata in `data/latest.json`. The offline build renders the latest entry and a date picker. Still previews load from NASA on demand, using the credited hdurl and a smaller width for dynamic images. The HTML fragment may reference a different photo. Videos, missing credits and unavailable images keep the dated NASA link. A failed feed read retains the previous dated list. Test a still, a video and the image error path before release.

## Optional community features

The forum and webring are paused independently in `data/preview-features.json`. To restore either preview, set its boolean to `true`, rebuild, run the browser checks and publish through the normal hub workflow. The build omits disabled routes, navigation and related prompts. Source files and any previous browser-local choices remain intact. Enabling the forum restores a local demonstration. Public posting would require a separate moderation decision.

Keep optional HTML inside matching `<!-- optional:forum -->` or `<!-- optional:webring -->` and `<!-- endoptional -->` comments. An optional `<!-- otherwise -->` separates fallback content. Do not nest these blocks.

The Community directory opens the public directory. The expandable topic guides use the titles and routes from `data/topics.json`. Light is the first-visit default. A visitor’s saved choice takes precedence.

## Features shared with the original homepage

* [The original layout](https://coolcode.ca/v1/) keeps the Slackware monitor and full catalogue. See [maintenance notes](original-homepage.md) for edits to V1. The main homepage reserves `#workbench` for the directory, `#install` for installation links and `#run` for the terminal example. Old category fragments select the corresponding browser tools.
* **Start with a question** shares the collection at `/facts/questions/`. Each rotation shows one explanation from `facts/answers.json`, one fact with a reader question from `facts/prompts.json` and two direct tool examples from `data/preview-questions.json`. Each card says where it goes. The first four work without scripts. With scripts, the selection advances daily in UTC or when a reader asks for more.
* To add a direct example, enter its catalogue ID, an existing example or result directory path and the question. Assign the tool a subject in `scripts/public_questions.py` if the default “Everyday records” is too broad. The normal build updates the rotation, question index and site search. Link to `/facts/questions/?explore=1` for tool examples, `?answers=1` for sourced answers or `?try=1` for interactive explanations.
* The two latest Field Notes come from the existing public feed. Installable projects and their requirements come from the catalogue.
* The top fact bar on the homepage and exhibits shares the original curated selection from `facts/discovery-ids.json`, evidence in `facts/data/` and settings in `data/tool-layout.json`. It changes on load or on request. Dismissing it lasts for the current page.
* Both search boxes also search facts, Field Notes and community listings. The browser downloads the shared index on demand and matches locally. The tool filters and printed tool results remain independent.
* Run the normal hub build, integration checks and browser suite before publishing.

## Explorer sizing

The full exhibit opens in normal page flow. Reserve the previous height while
a new panel loads. Readers can choose **Use compact window** to keep a fixed
height across exhibits. Test both sizes with a delayed panel, keyboard navigation,
the arrows, the full picker and print preview. Keep native tab scrolling available
when JavaScript is disabled.

Roll down over the titles to browse right, or up to browse left. Roll over
the arrow buttons to change the open exhibit. At either end, the wheel scrolls
the page again. Keep horizontal gestures, browser zoom and the picker native.

## Early web features

Open [Classic mode](https://coolcode.ca/?mode=classic) to try the desktop styling.
Light, Dark and Classic share one browser preference across the homepage and its sections. Print visual
keeps the active selection and its sources. Print these tools prints the
current directory page. The searchable [site map](https://coolcode.ca/site-map/)
lists the full catalogue by subject and can print a filtered list. The public
homepage stays at its original address during the trial.

* [Latest in the data](latest.md) explains how the preview selects dated developments and refreshes its separate feed.
* [News and RSS](preview-news.md) covers the combined feed and release announcements.
* [Canadian Webring](webring.md) uses sample stops until external sites opt in.
* [Link to us](https://coolcode.ca/link/) offers 88×31 artwork. See
  `scripts/button_art.py` to regenerate it with Inkscape, Pillow and the Liberation fonts.
  The normal site build uses the checked-in files. Keep existing badge URLs working
  if the gallery moves. Use the shared vector leaf in `v2/assets/maple-leaf.svg`
  for Canadian artwork. Check the downloads at their actual display size,
  including the still fallback with reduced motion enabled. The wall plays GIFs
  by default unless the visitor prefers reduced motion. Clearing Play all GIFs
  pauses previews without changing the HTML visitors copy. The webring build
  includes the leaf directly in the copied HTML.
* The weekly pick cycles through the community directory one entry per subject
  at a time. The browser advances the selection on Monday at midnight UTC.
  Editing the directory can change the order. No scheduled job is needed.
* Both homepages share the question, tally, announcement and featured links from the visitor Worker. Manage them at [Homepage settings](https://coolcode.ca/admin/#homepage). Publishing a question closes the previous one and keeps its results. Record outside responses separately. No rebuild is needed for these edits. A visitor can change or withdraw a vote using a random key for that question. Browser storage can be cleared, so totals count responses and cannot establish unique people. The optional forum is a separate local preview. For interface changes edit `assets/community-poll.js` and its stylesheet, run the browser checks, rebuild and publish through Pages.
* [Counter setup](../services/preview-counter/README.md) describes how the VPS reviews suspicious bursts and distributed crawls across tools and site pages every 15 minutes. Admin keeps the original eligible opens alongside the reviewed homepage count and both pageview totals. Catalogue and fact totals come from
  each build.

## Maintaining the button wall

The homepage samples link directly to `/link/#button-<slug>`. Keep slugs
stable so saved links and existing embeds continue to work. For a new tool
illustration, add the drawing and its catalogue ID, accessible label and
frame timings in the appropriate `scripts/buttons_*.py` collection. Use an
empty ID for a homepage design. The generator looks up public destinations
in `data/tools.json`. Specific games and collections can override the
homepage destination through `SPECIAL` in `scripts/button_art.py`.

Run `python3 scripts/button_art.py` after changing artwork or destinations.
Commit the PNGs, GIFs and generated sections of `v2/link/index.html` together.
Review native-size lettering, the animation loop, the selected destination
and both hosted and self-hosted HTML. Check a direct link on a phone and
test the return to the wall. Use the normal build and preview checks below.

## What the twelve new exhibits cover

| Route under `/` | Source and scope |
| --- | --- |
| `shopfronts/` | Shopfront Diary transcriptions of McAlpine’s Halifax directories. Twenty-one printed Upper Water Street addresses or address ranges appear across the 1890–91 and 1899–1900 editions. A documented vacancy and an address missing from an edition have separate labels. Start at 70, 72 and 80 with the hat shop selected. Changing editions keeps the same doors in view. Let readers walk to the next listing themselves. Keep the hint and answer optional, including in print. The Hat shop stop resets the puzzle. The expandable story also links three intermediate editions reviewed separately in the scans. Recheck PDF pages 534 (1891–92), 120 (1895–96), 624 and 83 (1898–99), and 274 and 102 (1899–1900) when updating that story. Compare both directory transcriptions and open their scan pages. The street is an illustration in printed address order. |
| `lakes/` | Lake Profiles uses HRM LakeWatchers dissolved oxygen and temperature readings at measured depths. The saved edition covers 77 stations with at least two visits, including Lake Banook (five), Kearney Lake (six) and Bayers Lake (six). Each comparison uses two actual visits to the same station. |
| `moonshadow/` | Otherworld Names combines lunar crater coordinates with JPL Horizons ephemerides. A one-metre post stands on level ground at Copernicus, Plato or Tycho. The 14 evenings run from March 18–31, 2024, at 9 p.m. Pacific in Langley. |
| `lights/` | Lightkeeper supplies Canadian Coast Guard List of Lights signal colours and flash intervals for six Atlantic and Pacific lights. A shared starting time lets readers compare the published patterns over 30 seconds. Actual lights run on independent clocks. |
| `fountains/` | Last Refill combines its Vancouver route from English Bay to Second Beach with the City’s June 27, 2022 drinking-fountain inventory. The highlighted leg follows the bikeway to the nearest point beside the next matching fountain. Walking, running, cycling and adjustable speeds compare steady travel times along that geometry to the passing point and route end. The 50, 100 and 250 m filters measure straight-line offsets. Detours, path permissions and current operating status are unknown. The importer generates the initial table and map. After refreshing, check the initial minutes against the interactive view and move to the end to confirm there is no remaining travel time. |
| `compass/` | Magnetic North evaluates WMM2025 at the Langley and Halifax presets for November 28, 2026, at zero metres ellipsoid height. Compare the true courses and lateral distances from the intended line for a chosen bearing and distance. |
| `labels/` | Maple Label has product-level evidence for five examples, including OKA cheese and a block plane. Compare one layer across all five products or inspect the evidence behind each claim about ingredients, processing and ownership. |
| `patchbay/` | IX Ledger’s CAIDA/PeeringDB directory snapshots cover Halifax, Winnipeg and Vancouver on November 1 of 2018, 2020 and 2023, and November 30, 2026. Each socket tracks one listed autonomous system against the first edition. Its label uses the network’s last recorded name. |
| `desktop/` | Archive Shelf reproduces Table 5 of Statistics Canada’s 2003 Adult Literacy and Life Skills Survey. Compare six activities across Canada and all 13 provinces and territories. The denominator is internet users aged 16–65 reporting an activity in a typical month. Starred estimates retain the source’s sample-size flag. |
| `grain/` | Prairie Grain uses Canadian Grain Commission deliveries to shipping points. The saved records cover 20 crops and 19 crop years, 2006–07 through 2024–25, with points in Alberta, British Columbia, Manitoba, Ontario and Saskatchewan. The area of a cell shows the point’s share of reported tonnes for the selected province, crop and year. |
| `wikipedia/` | Canada Pulse uses Wikimedia’s daily top-per-country pageview reports for readers in Canada. Compare English and French articles around the 2024 solar eclipse, 2024 Paris Olympics, 2025 federal election or the latest saved week. Ranks keep their positions in the country-wide report across languages. Pageview counts are privacy-protected upper bounds. |
| `gifts/` | Charity Flows matches positive gifts to qualified donees in CRA charity filing data. Compare fiscal periods for 20 charities, including the Halifax Foundation, Canucks for Kids Fund, CanadaHelps and Yellowknife Community Foundation. Ribbon widths show each recipient’s share of the matched gift total in that filing. |

## Editing and refreshing the exhibits

Edit opening questions, exhibit order and picker groups in `scripts/home_preview.py`. Each new exhibit has a template in `templates/v2-<slug>.html` and a script and stylesheet in `v2/assets/`. The selected example is rendered in the page HTML, so its data and source are visible with JavaScript disabled. The build packages each of the twelve new exhibits separately. Switching to one fetches its panel, CSS and script on demand. Some panels also fetch a saved dataset when mounted. The build gives each panel bundle, script and stylesheet a content-based filename.

A download failure offers a retry in the panel and a direct page link.
Keep element IDs unique across the whole desk and query controls inside
their panel. Multiple visits can keep every panel in the document.
`check_all_visuals` in `tests/fresh_visuals_browser.py` exercises the full
picker at 320 pixels and checks widths, slider labels and duplicate IDs.

Run the following imports from the hub checkout when refreshing a source. Replace the example paths with reviewed local checkouts or build output. The ordinary hub build uses the committed extracts.

```sh
python3 scripts/import_preview_shopfronts.py /path/to/shopfrontdiary/web/data/edition.json
python3 scripts/import_preview_coastal.py /path/to/lightkeeper /path/to/lakeprofiles
node scripts/import_preview_sky_instruments.mjs /path/to/otherworldnames /path/to/magneticnorth
node scripts/import_preview_fountains.mjs /path/to/lastrefill
python3 scripts/import_preview_labels.py /path/to/maplelabel
python3 scripts/import_preview_patchbay_desktop.py /path/to/ix-ledger
python3 scripts/import_preview_grain_wikipedia.py --grain /path/to/prairiegrain --wikipedia /path/to/canadapulse
python3 scripts/import_preview_gifts.py /path/to/charityflows/dist
```

The patchbay and desktop importer reads the 2003 survey from the hub’s own `archive-shelf/records/internet-activities-2003/index.html`. The grain and Wikipedia imports can run independently using the corresponding option. The charity importer accepts a directory containing the published `manifest.json`, or `https://coolcode.ca/charityflows/`. Refresh both `templates/v2-gifts.html` and `v2/assets/records/gifts/` together. The panel starts with Halifax. Selecting another donor loads just that donor’s saved history. The importer uses the exact CRA gift file listed in the manifest for each annual package, preserving the original filing key even when it skips a return. Only periods with matched positive gifts appear. Gaps can reflect missing files or unmatched records. The complete filing history remains in Charity Flows.

## The ten existing exhibits

The lift locks use the Parks Canada navigation table linked below the chambers. The Toronto plates carry archive identifiers, crop coordinates and source hashes in `v2/assets/map-plates/sources.json`. See [station coverage and weather refresh instructions](preview-weather.md) for saved examples and on-demand ECCC observations.

The orbit clock uses the NASA Planetary Systems period and host columns in Planet Papers. Each system is drawn face-on at its own scale. The clock uses eccentricity when available in the same source solution and labels circular approximations. The year selector sets the slider to one revolution of Earth or the selected planet.

Grocery prices compare 110 complete monthly series in British Columbia and Nova Scotia. The largest dollar gap compares published package prices for the selected month, so package sizes matter. Download [table 18-10-0245-01](https://www150.statcan.gc.ca/n1/tbl/csv/18100245-eng.zip) and run `python3 scripts/import_preview_prices.py /path/to/18100245-eng.zip`. To advance the window, set twelve consecutive months in `v2/assets/desk.js`, repeat the import and refresh the static egg chart, links, dates and values in `templates/home-v2.html`. Compare the national product IDs and both provincial vectors with Price Atlas.

TransLink rush hour compares morning and afternoon loads on four Metro Vancouver bus routes in TransLink’s fall 2025 weekday data. Switch to Halifax Transit for a separate chart of half-hour boardings on one service day. The municipal Ind and Oud codes are displayed as inbound and outbound. These counts include multiple trips and cannot measure capacity. Missing intervals stay blank. After midnight the slider keeps the original service day.

Refresh the [municipal passenger counts](https://www.arcgis.com/home/item.html?id=7ed59c91a92941adb38cc9c8bfd0af80) with `python3 scripts/import_preview_halifax_bus.py 2026-11-25 1 4 5 90`. Substitute a date in the current municipal table and the desired route numbers. Check both directions, revise the opening example and update the dated browser assertions when advancing the snapshot. The saved JSON includes the query. Older dates may move to the municipal archive.

Gambling licences groups dated register entries by regulator and year. The final bar is the latest published end date in that snapshot.

The radio dial uses the Canadian Table of Frequency Allocations and a rescaling wavelength ruler from 50 MHz through 300 GHz. The salmon exhibit uses Fisheries and Oceans Canada’s natural adult spawner measure and distinguishes a numerical zero, a blank estimate and a year without a survey row. The winter road exhibit measures the overlap of three Highway 1 sections from Wrigley to Fort Good Hope. A conflicting section date leaves the overlap unknown for that season.

```sh
python3 scripts/import_preview_register_dates.py /path/to/gamblingregulatorwatch/sources
python3 scripts/import_preview_spectrum.py /path/to/spectrum-explorer
python3 scripts/import_preview_salmon.py /path/to/salmonlines/snapshot
python3 scripts/import_preview_winterroads.py /path/to/winterroadcalendar/web/data/history.json
```

## Verifying a change

For a numeric exhibit, place a visible `.dd-proof` block beside the reading.
Show the current record key (place, date, station, series, or filing period), its
unit, a link into the same selection in the CoolCode tool, and a link to the
original publisher. Explain the calculation when a number differs from the
source unit or combines several rows. When a source changes, refresh the
worked example, the interactive evidence and the data extract together.
For historical scans, identify the creator, collection, edition and scan page.

During review, follow the links after a non-default selection and reconstruct a
value from the source. For the grain elevator, choose Saskatchewan canola
in 2024–25 and Melfort. The linked provincial table lists the input rows for
both Melfort's tonnage and its share of the provincial crop. Check a missing
record or empty selection where the dataset allows one.

Run `python3 scripts/build.py` and `python3 tests/browser_smoke.py` from the hub checkout. Compare the selected exhibit’s initial values with and without JavaScript, use its controls on phone and desktop, and follow its source and tool links. Check both the direct route and switching from a different exhibit. A successful main build deploys through the existing Pages workflow.

## Picture club, postcards and the first web garden

The public homepage links to [The Picture Club](https://coolcode.ca/indie/), the postcard maker and the web garden. Keep the existing assignment links at `/indie/` working. Photo walk is its weekly activity. Web garden has its own workshop at `/garden/`. The club is a guide and
a personal photo challenge. It has no submission service, member list or
third-party image feed. Review external links periodically. The twelve
assignments live in reading order in `v2/indie/index.html`. Keep their IDs
stable for shared links. The weekly rotation uses Monday UTC and repeats
when it reaches the end. Changing the length changes the rotation. Check
a pinned assignment, the weekly choice and the printable sheet separately.

The two Niagara scans in `v2/postcards/` are copies of the Ephemera Atlas
Stereo Desk originals. The Library of Congress item IDs are 2017659422 and
2017659417. Preserve the catalogue links, crop explanation and individual
rights advisories. The six Toronto details use the same images and
`sources.json` as the maps exhibit. When updating them, check the plate,
edition, crop and source links in the saved PNG and on screen. The editor
renders a new image locally. Never put a personal picture, signature or
message in a URL, log or shared store. No card is sent automatically.

The small lighthouse in `/garden/light/` is a standalone 250 × 250 page.
It has its own styles and uses no shared navigation, storage or measurement.
Keep its six options in sync with `templates/v2-lights.html`. The browser
test compares their data and timings. Check the workshop embed on a separate
test page. Change the suggested embed address to a stable public URL before
inviting other sites to use it.

Run the regular build and browser tests above. Check the pages in Classic,
Light and Dark, with reduced motion and on a phone. Verify the absence of V2
URLs in the public directory and sitemaps. The existing Pages workflow
publishes these static files with the hub.

### Possible community pilot

Start with a single monthly theme and invite people to publish a photo on
their own site. Collect links by email. A useful submission includes a
permanent post URL, a display name, a caption, an approximate place, the
date, and a related CoolCode record where available. Offer link-only
participation. Obtain separate permission for a thumbnail, confirm credit,
record the terms privately and honour removals. Strip location metadata
from approved copies and check the visible image for identifying details.
Keep correspondence and email addresses out of the public repository.

Publish an edited roundup with source links, an RSS feed and an OPML list
of opt-in feeds. A webring stamp can link to a member’s site independently
of their participation in a particular challenge. If Webmention is added
later, review incoming links before displaying them.

## CoolCode Coast

The homepage links to the [lighthouse editor](https://coolcode.ca/beacons/). Keep its invented lights separate
from the published Canadian light records in the garden and Lightkeeper.
The editor and viewer share `scene.js`. After changing the starting artwork,
serialize the initial lit `#scene-art` SVG with XMLSerializer and refresh
`v2/beacons/sample.svg`. The thumbnail is an illustration.

The PEI examples (`?style=west-point`, `blockhouse`, `point-prim` and
`east-point`) change the architecture and paint only. Link to Lightkeeper
for recorded signals. Older designs default to the original tower and cottage.
Saving a light does not enrol a site in the webring or publish a gallery entry.

The [lighthouse service](../services/beacons/README.md) has a dedicated Worker
and D1 database. A save is an explicit action. There is no searchable directory
of user designs. Anyone with a viewing link can see the name and optional
keeper, play the pattern or make a separate copy. Only the private edit code
can change that saved design through the service. Names are display labels
and need not be unique. A design download contains the settings without the
code. Back up the edit code separately and keep it private. The browser keeps
codes in same-origin local storage. Forget them on shared devices.

Test the editor and viewer with the normal browser suite, which intercepts all
writes. Test the deployed service with a disposable design in two independent
browser profiles, then delete that test design. Keep individual saved designs and
private edit codes out of menus, sitemaps and test fixtures.

## Jeffrey’s desk

The [homepage](https://coolcode.ca/#jeffrey) introduces Jeffrey and links to public activities, including [the postcard maker](https://coolcode.ca/postcards/). Treat homepage text, reading trails and supporting files as public. Keep drafts, private correspondence, individual senders and internal identifiers out of the published files.

- Edit the tagline, short GitHub introduction, reasons for building tools, selected tools and dated workbench notes in `data/preview-personal.json`. Give the latest note a short optional `teaser`. Pick links use catalogue IDs and existing example paths. The homepage and exhibit introductions are text only. The workbench byline is text only. The builder omits the old portrait from the published assets.
- Edit the thank-you letter and technology credits in `templates/personal-thanks.html`. Describe concrete help and link to public work.
- Add a short, specific invitation by tool ID in `data/personal-tool-notes.json`. Other homepage cards use an opening from the existing guide or description. Expand **About this tool** for more context, available source dates, code and corrections. A recorded date alone does not guarantee that a feed is currently working.
- Choose trails and oddities in `scripts/personal_detours.py` using existing fact IDs. The random choice and `/fact-postcards/` use reviewed findings from the facts library. Keep the archival photo editor at `/postcards/` separate. “Send as a postcard” opens the current fact from the homepage fact bar. The illustrated card maker exports locally. Native file sharing, copying the image, saving and printing include the personal note. Link sharing, email and social composers carry only the public discovery and unsigned design. External composers open only on a visitor’s click. Exercise the browser tests with mocked share and clipboard APIs before publishing.
- Pages runs `python3 scripts/render_postcard_previews.py` after the ordinary build and Chromium installation. To reproduce locally, install `tests/browser-requirements.txt` and Playwright Chromium, start with a fresh `python3 scripts/build.py`, then run the renderer before `python3 tests/browser_smoke.py`. It uses the built illustrations and reviewed facts offline, generating a static HTML landing page and 1,200 × 630 JPEG per unsigned design under `dist/fact-postcards/share/`. Keep these generated files out of Git and the sitemap. Until rendering finishes, offline builds share direct editor links. Existing query links still open the editor.
- To check sharing without accounts, expand “What will Bluesky receive?” and compare the text with the decoded `text` parameter on the [Bluesky composer](https://docs.bsky.app/docs/advanced-guides/intent-links). Open the public card and check its image. Long facts fall back to the title or just the link. X budgets separately for its shortened URL. The preview checks what CoolCode supplies. A signed-in app still controls its final appearance.
- Email link uses `mailto:` with a subject, fact and public URL. For Gmail attachments use Share PNG when Gmail is a file target, or save the PNG and attach it. Copy image also allows pasting inline where supported. Verify the picture in the draft before sending.
- Facebook and other apps choose whether to display or cache the preview. The Facebook link opens a link composer. To share the signed image, save the PNG and attach it as a photo. The native Share PNG button offers only a prepared image file when supported. Quick Share on Windows can also accept the saved file directly. Notes never enter public preview files or link parameters.

Run the usual offline build and browser checks in AGENTS.md. Inspect the Main homepage in all three modes, follow the credits and record links, and save and print a sample card. The existing hub Pages workflow publishes these preview paths. Keep them out of public navigation, feeds and sitemaps until launch.

## Two windows and floppy disks

`/windows/` compares the same instant in two Canadian cities. The date and slider follow the first city. Each window calculates sunrise and sunset for its own local date. To extend the small set of city centres, add a name, coordinates, IANA zone and illustration key in `v2/assets/windows.js`. Check local clock rules and the GeoNames attribution in `templates/v2-windows.html`. The calculation currently expects both sunrise and sunset on each local date. Handle polar day and night before adding places farther north. Keep the static winter example accurate.

`/disks/` uses editable example sizes and line rates in `templates/v2-disks.html`. Edit the preset options there and keep the first example in sync with the static illustration. `v2/assets/disks.js` computes decimal file sizes, 1,457,664 usable bytes per blank FAT12 disk and ideal transfer times.

Run the ordinary build and browser checks, then verify both routes before publishing. The invitation beneath the Explorer uses the existing public address in `templates/home-v2.html`.

### Snow at the door and Classroom names

Both exhibits load a historical extract only when opened. The regular site build reads the checked-in JSON offline. After a refresh, inspect the new values and examples, run the browser checks and commit the reviewed extract. Update the static starting examples if the opening observations change.

- For `/snow/`, edit `MONTHS` in `scripts/import_preview_snow_names.py` to add a city label, climate ID and calendar month. Run `python3 scripts/import_preview_snow_names.py snow`. Each entry in `data/v2-snow.json` links to its Environment and Climate Change Canada daily records. To replay saved responses, pass `--cache DIRECTORY` containing files named `snow-ID-YYYY-MM.json`. Review new flags or values outside the illustrated scale before extending it. The drawn knob, slot and door top are fixed at 95, 110 and 200 cm.
- For `/classroom/`, run `python3 scripts/import_preview_snow_names.py classroom --web ../namewaves/web` against the reviewed Name Waves checkout. The initial extract used revision `0af339326c9afc2403f10c0c0283da7871718984`. The importer selects published ranks through five including ties, preserves years with absent ranks, and copies the source and licence links into `data/v2-classroom.json`. Review the population, ranking rules and source wording before adding another area to `AREAS`. Keep classroom gaps distinct from zero and the birth year distinct from school attendance.

### Harbour clock, Mail room 1874 and Classroom names

These are homepage explorer panels. Halifax shopfronts stays first in the tab order. Classroom names uses the selected birth year for both sets of desks. No school enrolment or grade is inferred.

- Harbour clock uses a saved Port Window capture, initially from revision `628fc945cbc9b331327b7945ffbc53289ccae54f`. Run `python3 scripts/import_preview_harbour_mail.py harbour ../portwindow/web/data/index.json` after reviewing a newer capture. Change `PORTS` in that script to include another published port. Check the local date, actual source check time, retained status, complete and partial calls, and any changes to overnight handling. The first minute of maximum overlap wins ties. The illustration uses a generic shoreline and clock colours.
- Mail room uses Postmark Places revision `c619e08e068d26d3fa75523e6611085d25baddb1`. Run `python3 scripts/import_preview_harbour_mail.py mail ../postmarkplaces/web/postal-directory-1874/edition.json` after reviewing transcription corrections. Repeated names qualify when every entry has a district, a distinct named postmaster and a distinct slot. Way offices share a group with the plain name. Review the Springfield opening letter, page link, province labels and non-script example if the source changes.
- Commit reviewed JSON with any related template changes. The normal offline build embeds it in the requested panel. Run `python3 scripts/build.py` and `python3 tests/browser_smoke.py` before publishing through the usual Pages workflow. Check both the Explorer menu and the direct routes `/harbour/`, `/mail/` and `/classroom/`.

### Quick lookups

The homepage and exhibit routes link to `#quick-lookups` from the masthead.
The first row makes no request while typing. The second row reads two small
same-site indexes from the independent tool builds. The headings and starter
choices work without scripts. Keep selected values when replacing the starters.

- Business Bench reads `/businessbench/records/#q=7225`.
- ATIP Records Explorer reads `/atip/#q=Shag+Harbour`.
- Inspection Trail reads `/inspectiontrail/?jurisdiction=NS&lookup=1&q=pizza`.
  Nova Scotia starts a public lookup. Toronto (`TO`) reads its saved edition.
- Event Radar supplies province groups in `/eventradar/regions.json`. The city
  opens a matching calendar, for example `/eventradar/?city=halifax#workbench`.
  The optional remember checkbox stores only the city slug in this browser.
  When a city is selected, the card reads Park Visits’ town and attendance files
  and uses its distance function to show the closest matched site. If there is
  no unique town match, the link opens the general nearby finder. Only Park
  Visits offers optional device location.
- Price Atlas supplies `/priceatlas/quick.json` with the month, area names and
  product prices. Missing prices stay unavailable. The full history opens with
  the same vector and areas, for example `?product=v1353834290&areas=CA,BC`.
- The speed card mounts `/lastmilepercentile/embed/` only when opened. That page
  owns the M-Lab disclosure, consent and measurement. The parent accepts height
  messages only from the active same-origin frame. Closing removes the frame.
  A known download speed goes in the URL fragment and opens a comparison without running a test.

Add a form and direct heading link in `templates/home-v2.html`. Use
`data-fragment` for tools that read the part after the hash. Match lengths,
field names and allowed choices to the receiving tool. Keep private inputs
out of these shareable addresses. Extend `tests/quick_lookups_browser.py`,
build and run the normal browser checks, then try a real search at phone
width against each changed destination. Publish through the usual Pages workflow.

### Tide clock and First freeze

The Tide clock comparison link saves two station codes, the window date and
the quarter-hour sample in `?tide=00270.07735.2026-06-15.88`. Keep previous
windows available when adding new dates so saved links still work. The two-coast
shortcut keeps the selected date and jumps to Burntcoat Head’s highest sample.
Playback advances one saved sample every 200 ms and stops at the end. Check
pause, resume, manual positioning and leaving the panel during playback.

Both panels load their own small historical extracts on selection. The site build stays offline.

- Run `python3 scripts/import_preview_coasts.py tides` to rebuild the three June 2026 comparisons. Review the [CHS licence](https://tides.gc.ca/en/licence-agreement) and service notices before updates. Clause 10 specifies the wording and prominent placement. Keep the full notice visible on screen and in print, outside the expandable chart guide. Preserve CHS rights and limit this illustration to noncommercial, non-navigation use. The extract stores rounded changes above each series minimum. The first actual sampled minimum and maximum set the jump buttons before rounding. If changing dates or ports, review the fixed summer offsets, June labels, 16 m scale and fallback example.
- Run `python3 scripts/import_preview_coasts.py freeze` for July through December station minima from Environment and Climate Change Canada. The selector uses the newest included year. Missing dates stay empty. Keep the Halifax fallback and tests aligned when changing the historical range.
- Review the JSON and source links, commit the selected extracts with the templates and run the normal build and browser checks. Publish through the existing Pages workflow. Neither view downloads a live forecast.

### Sunset race

The homepage loads the same exhibit as `/sunset/` on demand. It compares sunset at two city centres on one local date in 2026. The plane tracks elapsed distance while the illustrated sky follows the destination. The solver uses the NOAA equations from Two windows, a descending crossing at −0.833°, adapted GeoNames coordinates and a constant speed along a great circle. Source links and assumptions appear below the controls. No external requests are needed for the calculation.

To extend the routes, edit `cities` and `routes` in `v2/assets/sunset.js`. Check the local clock rules and confirm a sunset occurs each day between solar noon and solar midnight, with the destination setting later. The current solver assumes those conditions. Run `python scripts/build.py` to regenerate the preview. The browser smoke suite calls `tests/sunset_browser.py` for seasonal timing, midnight rollover, keyboard-compatible controls, layout and the static fallback.

### Shipwreck days

The chart at `/wrecks/` uses 12 selected dates from the Nova Scotia Marine Heritage Shipwrecks Database. Each date includes all matching NS rows in the saved Shipwreck Explorer snapshot, including records without a chart position. A numbered marker groups nearby positions for selection. The ring follows the individual recorded position. Dates and positions alone cannot establish a common cause.

To refresh, download [the Shipwreck Explorer snapshot](https://coolcode.ca/shipwrecks/data/wrecks.json) and [its Natural Earth shoreline](https://github.com/jsdyer/shipwrecks/blob/f4178c4fe00900ca6867841c5df6c8f8acf4a39f/web/shoreline.json). Run `python scripts/import_preview_wrecks.py wrecks.json shoreline.json`. Repeat `--day YYYY-MM-DD` to choose different dates, starting with the opening example. Review source dates, the saved CSV digest, licence notices, static Napier example and browser expectations. Run `python -m unittest discover -s tests -p test_preview_wrecks.py`, `python scripts/build.py` and `python tests/browser_smoke.py`. The preview uses its saved extract offline.

### Holiday calendars

At `/holidays/`, each total counts distinct dates in a provincial or territorial list. A shared date counts once even when the names differ. The observed option uses the collection’s supplied dates. Coverage and workplace rules vary. The opening February example and Nova Scotia note refer specifically to 2026.

To refresh the 2025–28 extract, run `python3 scripts/import_preview_holidays.py ../holidayclock/web/data/canada.json` against a reviewed [Holiday Clock snapshot](https://github.com/jsdyer/holidayclock/blob/38484c5d0fe275db59d13888ba6456a0864e1a51/web/data/canada.json). Check provincial links and recheck the 2026 example against the official lists. Update the opening year, fallback and browser checks together if coverage moves. Commit the regenerated extract and publish with the normal site build. Visitors compare the saved calendars locally.

## Canadian crude exports

Open `/oil/` or choose **100 barrels**. Pipe Pulse supplies selected annual
national export shares in its reviewed `web/export-examples.json`. A barrel
travelling to a port by domestic pipeline and then abroad by ship counts once
under ship. These are rounded shares at export. They cannot establish a change
in absolute volume or explain its cause.

To refresh, check each selected year in its linked Canada Energy Regulator
report. Add or correct rows and their source links in Pipe Pulse first. Keep the
older years and set the review date. From the hub root run
`python3 scripts/import_preview_oil.py ../pipepulse/web/export-examples.json`
and review the table in `templates/v2-oil.html`. Repeat with `--check` to verify
it matches. The importer stops if rounding leaves a year short of or above 100.
Review that year manually before including it. The same table supplies both
the no-script view and the interactive chart. The ordinary build runs offline
and needs no Pipe Pulse checkout. Run the hub tests, build and browser smoke
suite before the normal Pages release. No new refresh schedule is required.

## Popular records and gallery previews

The Popular records exhibit at `/copies/` compares two packages in the October 7, 2026 Treasury Board informal request file. Its bars share the largest of the two values as their full width for the selected measure. The calendars indicate presence only. The same package can appear in several months.

To review another edition, compare `data/v2-copies.json` with the published ATIP Popularity guide’s `web/examples.json`. Check both references, the month list, counts, peak dates and source links. Update the fixed example, introductory text, fallback, labels and tests together. Keep absent reporting months separate from months without a listed package count.

The three cards after Latest follow `featured` in `data/visual-gallery.json`. The preview build copies versioned images and preserves each example’s query and fragment. Update the two homepage shortcuts in `templates/home-v2.html` when choosing new desk exhibits.

### Year-round Holiday Workshop

The root, visual routes and original directory share the countdown in
`templates/christmas-strip.html`. Its next occasion comes from the visitor’s
local date, including today. The banner updates on load, when the tab becomes
visible and within 30 seconds of local midnight. On December 25 it gives a
Christmas greeting. On December 26 it offers the Boxing Day comparison. On
December 27 it counts down to New Year’s Day. This is a selection of Canadian
occasions, international observances and informal theme days. A smaller
occasion with another one following it also shows a link to the next major
holiday. For example, January 2 counts down to World Braille Day with
World Logic Day up next and Valentine’s Day available for planning. The
Christmas guide stays accessible during the late autumn activities.
Refer visitors to Holiday Clock for provincial and observed days off.

The [workshop](https://coolcode.ca/topics/holiday-workshop/#calendar) is a
static topic guide with one activity per occasion. All dates are calculated
in the browser. No yearly data import, service, credentials or scheduled job
are needed. A fragment such as `#christmas` opens a specific activity any
time. Form entries stay in memory as visitors switch activities. Reloading
starts over. Only the artwork or printable sheet goes into the saved copy.

To add an occasion, give it a stable fragment ID, name, annual date function,
activity title, introduction and colour in `assets/christmas-season.js`.
Use calendar dates represented by UTC midnight to avoid clock-change errors.
Add the corresponding symbol in `assets/holiday-stamps.svg` and a renderer
under that ID in `topics/holiday-workshop/activities.js`, `art.js` or
`occasions.js`. Add a related tool, Field Note or reading under that ID in
`topics/holiday-workshop/workshop.js`. Check that the selected activity and
its follow-up link both change with the picker and the fragment. For a
theme day include its reference link in the last
field of the calendar entry. This also marks it for the planning link.
Update the calendar notes, date fixtures in `tests/holiday-workshop.test.mjs`
and the interaction in `tests/christmas_browser.py`. Check same-day events,
year rollover, printing and the narrow screen layout.

Run `node --test tests/holiday-workshop.test.mjs` and the catalogue checks,
including `python3 scripts/check_integration.py`, `python3 scripts/build.py`
and `python3 scripts/check_integration.py --built`. Preview with
`python3 -m http.server 8000 --directory dist` and run
`python3 tests/browser_smoke.py` with Playwright Chromium installed.
Publish source changes to main using the regular Pages workflow. Check the
deployed root, `/v1/`, the workshop deep links, Topics and `/sitemap-pages.xml`.

### Christmas in Canada

The permanent guide remains in Topics and the sitemap all year. Link to the
dedicated calculator at `/parcelbench/christmas/` from the guide and the
Christmas banner. The old `/parcelbench/#christmas` shortcut still works.
The two WebP sizes use the same AI-generated coastal winter illustration.

Each autumn check Canada Post’s linked holiday sending guide. Review the table in
`templates/christmas.html` and Parcel Bench together. Only advance the year
after checking every service, destination and qualification. Update the dated
browser fixture too. Old dates disappear after Christmas, while the official
link and editable arrival calculator remain available. The browser smoke suite
checks the seasonal boundaries and gift tag printing.

## How Canada Works covers

The [experiment index](../topics/how-canada-works/index.html) uses the complete
diagram from each lesson. After changing the default inputs or artwork, run
`python scripts/build.py`, then `python scripts/render_lesson_previews.py`.
Review the four SVGs under `assets/how-canada-works/previews/`. The second
group uses individual diagrams from five related tools. To refresh them, build
the corresponding sibling checkouts and run `python scripts/render_related_previews.py`.
Both commands use Playwright Chromium. Rebuild and check the cards at desktop
and phone widths before publishing. Keep the source aspect ratio and leave
room for all labels. The wider social sharing images are separate.

## New to explore

The four short links beside the question use the “New to explore” picker group. They work as regular links without scripts, and switch the open panel in place when scripts load. The existing Admin shortcuts and opening selection remain separate. When rotating examples, move each outgoing slug to another picker group so it remains available by name and bookmark.

The first four of these ten have illustrated links in `v2/assets/sampler.svg`.
The full group is listed in `PICKER_GROUPS` in `scripts/home_preview.py`.
The questions there introduce each experiment. Each uses a matching
`templates/v2-SLUG.html` and CSS and JS in `v2/assets/`. Load a second
panel from the same page to check the lazy-loaded version as well as the
direct route.

| Route | Source and a useful check |
| --- | --- |
| /buoytrail/ | Drift Tracks. DFO 1990 positions at three-hour intervals. Find a day with a long path and a decrease in distance from the first position. |
| /lastinning/ | Ballpark Diary. Replay the Retrosheet scores a half inning at a time. A final x means the home side did not bat. |
| /instantfilm/ | Camera Cabinet. Keep the image height fixed and compare the Mini and Wide picture areas on a fictional scene. |
| /tapedeck/ | Analog Bench. Check the exact recording and player pair against the compatibility table and the Sony links, including exceptions. |
| /icebalance/ | Glacier Ledger. Compare the WGMS 2026-02-10 edition for sites 57 and 41 and check both missing and positive years. |
| /starlines/ | Plaskett Plates. Fold the 19 published measurements in the Davidge tables and check both lines at 14.39625 days. Keep the panel’s attribution and licence with the data. |
| /chargecurve/ | Circuit Bench. A 5 V step with 10 kΩ and 100 µF takes 2.303 s to reach 90%. |
| /sortlunch/ | Which Bin. Recheck the six Toronto examples against the linked collection rules when those rules change. |
| /fastclock/ | Clock Drift. A clock running one part per million slow loses 31.536 seconds over 365 days. |
| /wordgrid/ | Puzzle Press. Select the first and last letters of three communities from the observatory list. Check both directions, diacritics, keyboard movement and hints. |

Four data extracts are frozen so that a catalogue build works offline. To
reproduce them, save the following published files under a local directory,
keeping each path relative to https://coolcode.ca/ intact.

- `drifttracks/data/status.json` and each adjacent file in its `files` list
- `ballparkdiary/games.json`
- `glacierledger/editions/2026-02-10.json`
- `sciencearcade/plaskettplates/plates.csv`

Run `python3 scripts/import_sampler.py /path/to/saved` and review the four
`data/v2-*.json` diffs. To change examples, edit the selected IDs or edition
in the importer and the associated controls, source links, credits and test
expectations together. Check plain links and fragments against the published
tools. For the other six panels review the examples in their JS and templates.
No additional worker, secrets or refresh job are needed.

Run `python3 scripts/check_integration.py`, `python3 scripts/build.py`,
`python3 scripts/check_integration.py --built`, `python3 -m unittest discover -s tests -v`
and `python3 tests/browser_smoke.py` with the usual Chromium setup. The latter
includes `tests/sampler_browser.py` and `tests/tail_browser.py`. Publish the
sources to main via the existing Pages workflow and check the root picker,
direct routes, comparison links and workshop on the deployed site.

### Vancouver web archive

The [homepage comparison](https://coolcode.ca/archiveweight/) uses only
`responseFormats` and `responseBlockBytesByFormat` from the same fixed
[January 2019 edition](../facts/inputs/vancouver-web-2019.json) as the
[Vancouver facts](https://coolcode.ca/facts/vancouver-web/). Each pair of bars
starts at zero and scales to its larger value. The average divides total
response block bytes before compression by the number of responses of that
format. Round only the displayed values.

To review the edition, compare those fields against [Web History’s crawl totals](https://coolcode.ca/webhistory/vancouver-crawl.json).
Check 32 video responses against 8,852 HTML responses, then switch to bytes
and confirm the 30.6% difference. A new edition requires reviewing the date,
intro, format options, static fallback and checks in `tests/test_home_preview.py`
and `tests/fresh_visuals_browser.py`. Follow the build and Pages steps above.
Verify both the direct route and the homepage picker. Keep the WARC files and
replay outside the repository.

### Quick experiments

- **Dial-up ’95** (`/phoneline/`) uses the three files and two rates in [Decade Box settings](https://github.com/jsdyer/decadebox/blob/main/web/settings.json). It rounds transfer time up to whole seconds. The existing postcard at `/dialup/` is independent.
- **One more bowl** (`/ricebowls/`) reproduces [Meal Receipt’s October 2026 example](https://github.com/jsdyer/mealreceipt#readme) with the Canadian rice, egg and vegetable vectors v1458869937, v1353834290 and v1353834324. If updating the example, check the pack sizes, prices, source date, portions, static amounts and tests together. The link passes portions and leaves pantry stock local.
- **Gate deadline** (`/gatewalk/`) starts with the long end of [Gate Clock’s YHZ example](https://github.com/jsdyer/gateclock/blob/main/web/canada.json). All times and waits are illustrative. The line marks the 09:40 deadline on the 120-minute scale.
- **Render race** (`/renderlab/`) uses [Hardware Bench’s fictional render](https://github.com/jsdyer/hardwarebench/blob/main/web/config.mjs). Adjusting watts holds the time per frame constant.

The earlier experiments remain available in the Everyday experiments picker group.

- **Lighthouse trick** uses the Illusion Lab projection model. The scene hands both distances to the full tool through its reviewed setup fragment.
- **Rain barrel** starts with ECCC station 1102912 on July 8, 2025. The companion link keeps the selected barrel and roof settings. A custom amount is a simulation.
- **Fridge repair** starts with Repair Receipt’s refrigerator example with the quote changed to $400. The full calculator opens with its own $240 default.
- **Border standards** uses a byte-for-byte copy of [Border Pulse’s monthly file](https://github.com/jsdyer/borderpulse/blob/main/web/patterns/standards.json), 26 ports × 79 months from April 2019 through October 2025. Values are hundredths of a percentage point. [Source ID, licence, publication and checksum](https://github.com/jsdyer/borderpulse/blob/main/web/patterns/wait-sources.json) are under `standards.csv`. Replace `data/v2-crossingclock.json` only after reviewing the corresponding Border Pulse revision, coverage dates, units and fallback example. No live waits are fetched.

### River Section tracer race

The [ten-metre race](https://coolcode.ca/topics/how-canada-works/riversection/#float-course)
uses the same `flow` result as the lesson diagram. Each marker travels at
its strip mean speed until it reaches ten metres. The cumulative volume
keeps increasing across all strips. A zero centre speed leaves the central
marker at the line. At 0.4 m/s all three finish in 25 seconds, even when
changing the centre depth alters the discharge.

Maintain the course in `assets/how-canada-works/drift.mjs` and `drift.css`.
The controls and shared link stay with the original lesson. Rebuild with
`python3 scripts/build.py`, check the mobile and desktop race in
`python3 tests/browser_smoke.py` and publish through main. Verify a tie,
a stopped centre and the shared experiment after deployment.

## Buried in the reports

The [homepage explorer](https://coolcode.ca/buried/) and [illustrated guide](https://coolcode.ca/topics/buried-in-the-reports/) open the same 43 examples. The dated extracts in `data/v2-buried.json` work offline. Each comparison has its own link to the tool and the original publication. A change to the underlying edition needs a new review of the chart values, captions, record links and gallery captures.

For the December 2026 selection, check CRTC Individuals rows 2671 and 5640, Surrey PDF pages 129 (2024) and 132 (2025), the 50 USB charger samples from 2023–24 and Public Accounts CSV rows 11475 and 12391. For Crown Claims, check the 417 personal property rows and two Federal Indian Boarding Homes Class Action rows against the signed amounts in the 2025–26 file. The dashboard compares cumulative recoveries across reports. Never sum them. Preserve the distinction between an alert and a recall. Use the projects’ reviewed snapshots and run the homepage browser checks at phone width after editing.

For the auction comparison, check records 3926 and 3037 in the July–December 2025 ZIP, with separate columns for minimum bid and sold amount. For the two shows, use Heritage rows 16568 and 16570 in the July 2026 list and rows 2354 and 2355 in the older list. For the two EVAP models, group requests in the November 2026 CSV by recipient region and published model string. The values count requests. Only monetary examples take a dollar sign.

For the fresh fruit comparison, use the May 28, 2026 edition of Statistics Canada table 32-10-0054-01, vectors v108963 and v109592, before loss adjustments. For CIRA, check both columns on printed page 4 of the audited 2026 statements. Keep other income separate from revenue and count the sale gain only once.

Use Statistics Canada tables 11-10-0216-01, 98-10-0504-01 and 35-10-0193-01 for the household, arrival and fire examples. The Banff file uses both header lines when counting CSV records. Its two sites cover different observation windows. Preserve the comparison within each window. Each chart carries its record numbers, original file and selected view.

For Junk Drawer, compare only households with the indicated device to dispose of (38-10-0154-01). For Day Budget, multiply each daily population average in hours by 60 (45-10-0104-01). Dial Back uses shares of listening time in the provincial and national audience tables (22-10-0099-01 and 22-10-0100-01). Keep ages and geographies separate. The chart notes give the original CSV rows or vectors. Test both buttons and their deep links when updating any of these examples.
