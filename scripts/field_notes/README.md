# Rechecking the December 20, 2026 Field Notes

By Jeffrey Dyer

These are dated editorial comparisons. The catalogue build does not access the network for the research. Keep the source HTML and reviewed aggregate CSVs in the five article folders under `field-notes/`. The individual project sites keep their own schedules.

Use Python 3.11 or later with a time zone database. Run each calculation in its own empty working directory, using the absolute path to the script. They cache inputs or overwrite same-named outputs in the working directory. Compare outputs to the published tables before changing a story.

* `game7.py` downloads the Toronto annual archive (allow 250 MB), pinned CoolCode inputs and the MLB feed. Compare `game7.csv`, `midnights.csv`, the station count after the final play, weekday baselines and the top midnight hours. Use the play end in UTC with the offset in effect at the play.
* `lost_villages.py` prints JSON. Compare the events against offices.csv and local_names against decisions.csv. Check the original Library and Archives Canada office links from the CSV, the society’s village list, the 1983 newspaper scan (front page) and both 2009 BNA Topics issues separately. Read the bottom envelope in volume 66(3), Figure 13, printed p. 15 (PDF p. 17), alongside Corrections 2 in 66(4), PDF p. 8. The December 26 postmark belongs to Wales. Keep the reported first day of service at Ingleside separate from its establishment date and retain the LAC dates in the CSV. The office labels are reviewed matches. To cross-check the geography independently, use the [Ontario CGNDB extract](https://ftp.maps.canada.ca/pub/nrcan_rncan/vector/geobase_cgn_toponyme/prov_csv_eng/cgn_on_csv_eng.zip).
* `verify_1927.py` retrieves the provincial register, the North Atlantic basin file and the CoolCode snapshots. Read pages 29, 33 and 35 of the scanned report by eye. The script checks the transcription against the register and calculates distances only at recorded times. For the interpolated distance select Sable Island in Storm Tracks and compare the summary with the nearest fix.
* `check_eclipse.py hydro.csv` compares 420 local-time values with the [Hydro-Québec export](https://donnees.hydroquebec.com/api/explore/v2.1/catalog/datasets/historique-demande-electricite-quebec/exports/csv). Omit the argument to use the pinned Grid Pulse capture alone. For the contact times use the [Eclipse Atlas model](https://github.com/jsdyer/eclipseatlas/tree/8393648133be2fc4b836ed59c7167f1c6fcdf4dd/web) with the Montréal preset. In that web directory run the following with Node.

  ```sh
  node --input-type=module <<'JS'
  import {readFileSync} from 'node:fs'
  import {local, observer, iso, ut} from './model.mjs'
  const e = JSON.parse(readFileSync('events.json')).find(e=>e.date==='2024-04-08')
  const r = local(e,observer(45.5017,-73.5673))
  console.log(r.inside.map(t=>iso(ut(e,t))),3600*(r.inside[1]-r.inside[0]))
  JS
  ```

  Subtract four hours from UT for the local display. The time bar runs from 15:00 to 16:00 EDT.
* `corn.py grain.csv 32100359-eng.zip` needs the [CGC 2024–25 edition](https://www.canada.ca/content/dam/cgc-ccg/documents/statistiques-statistics/grain-deliveries-prairie-points/2024-25-grain-deliv-prairie-points.csv) and [Statistics Canada download](https://www150.statcan.gc.ca/n1/tbl/csv/32100359-eng.zip). Pass a third argument with the parent folder of the [Prairie Grain](https://github.com/jsdyer/prairiegrain/tree/0870761243f8509b2925f858675af30f4070f263) and [Harvest Compare](https://github.com/jsdyer/harvestcompare/tree/fca0f1a41e24e151c0b906067babed97a610df38) checkouts to compare every value to the two tools.

For corrections update visible text, extracts, tables, captions, metadata, corresponding feed and index entries and topic links together. Retain source credits and the canonical URLs. Install the catalogue browser test requirements and Playwright Chromium. Run `python3 scripts/field_notes/render_cards.py` to refresh the 1200 × 630 social previews from the static figures. Check the results on mobile with the selectors and the details expanded.

Run the catalogue integration check, unit tests, build and built integration check described in AGENTS.md. Publish the reviewed source on main. The Pages workflow builds the sitemap, discovery index and site news. Check each canonical URL, image, CSV, topic, feed and sitemap on coolcode.ca. No new credentials, scheduled jobs or watchdog changes are required.

## Second set of comparisons

These five stories are independent of the first set. Preserve each article’s dated extracts, including missing observations, source flags and time conventions. The calculations use Python 3.11+ with the standard library and a system time zone database (install tzdata if absent). Copy each verifier into a separate empty directory. Run it there. Normalize newlines when comparing CSVs. Retain the credits at the foot of each page and in the script headers.

* For Aklavik run `python3 aklavik.py`. If the live history has changed, supply the [reviewed Winter Road Calendar JSON](https://raw.githubusercontent.com/jsdyer/winterroadcalendar/4ff661573ae67a4f843682d4aa864ab9e7aeb32a/web/data/history.json) as a local filename. The checksum pins the edition. Compare all 32 seasons and both endpoints. If changing the dates, regenerate the daily strokes from the script’s daylight function for each half-open interval, with a common 150-day width and 24-hour height.
* For CBC Kids run `python3 two-clocks.py --crtc`. This checks four station files against the CRTC archives (about 175 MB extra). Omit the flag to use the pinned Aircheck Diary and Clock Changes inputs alone. Compare both CSVs, including the order of repeated entries.
* For Toronto copy both article CSVs beside `verify-elevators.py` and run `python3 verify-elevators.py`. It fetches the two fixed CoolCode releases, then checks the matching rules and table. Add `--city` to compare against current municipal data. Check any revised match against the original TSSA report before editing. The two groups overlap.
* For Sackville copy the three article CSVs beside `check-sackville.py`. Run `python3 check-sackville.py` offline, then add `--live` to check the extracts against ECCC and DFO. Review the operator’s notes separately. Preserve the missing July 22 daily readings and the estimated high flag.
* For Plaskett’s Star run `python3 check-plate-dates.py --paper` with Poppler’s pdftotext installed. This checks the NRC copy as well as the tool records. Omit the flag for the date comparison alone. Compare the 83-row extract before changing either time window.

For this set use `python3 scripts/field_notes/render_comparisons.py` in the catalogue checkout for the share images, then follow the same checks and main-branch publication steps above. The build has no network dependency on these calculations. Run `python3 -m unittest discover -s tests -p test_record_pairs.py` for the local story checks.

## December 21 printable activities

These five stories are dated snapshots. There is no scheduled collection or new watchdog job. The publication build copies reviewed articles, data and print materials. Each project keeps its usual refresh schedule.

Use Python 3.11+ and the standard library. Keep each research script in a separate working directory with network access. They write or check local files. The script headers list the inputs and reuse terms.

* Run `halifax-fungi.py --live` to compare 276 dates with ECCC and recheck the September project matches by observation ID. Keep only aggregate counts and distinguish the month-only record.
* Place the published `crossing-points.csv` beside `check-crossings.py`. Run it offline first, then with `--live`. Compare both the number of pins per crossing and the number of crossings per pin.
* Run `check-model100.py --scans` to check monthly CPI values and verify both Newfoundland issues. Inspect PDF pages 41 and 25 respectively for model numbers, prices and fine print.
* Run `anne-murray.py --sources` to verify the chart scans, CRTC edition and two catalogue codes. Check ranks against the scans by eye. Keep the March 24 and 31 discrepancy visible and retain the CC BY-SA credit for the comparison index.
* Run `beaubien.py --live` to check the toponym file and map pins. Verify the film notice and address against the linked sources before revising the bilingual quiz.

If a source changes, compare the new output with the published CSV before revising the article and answer key. For new print files install ReportLab and set `FIELD_FONTS` to a directory with static TrueType files `dm-sans/DMSans_400Regular.ttf`, `dm-sans/DMSans_700Bold.ttf` and `lora/Lora_400Regular.ttf`. For cards use Playwright with Chromium. From the repository root run these commands after editorial review.

```sh
python3 scripts/field_notes/print_activities.py
python3 scripts/field_notes/render_activities.py
python3 -m unittest discover -s tests
python3 scripts/check_integration.py
python3 scripts/build.py
python3 scripts/check_integration.py --built
```

Review both sides at letter size and scan both QR codes for each activity. Check the chart controls on narrow screens. Keep each article’s print link, structured data, CSVs, social card, topic, index and feed in sync. After publishing to main, verify the live files, news and Field Notes feeds, search and sitemap.

## Specialist group activities

By Jeffrey Dyer

These are edited snapshots from December 21, 2026. The five source checks run manually in separate empty directories. They do not add a scheduled job, change the watchdog, or fetch remote data in the publication build. Use Python 3.11+ and an internet connection. Run each script from its own working directory using an absolute script path. Check changes against the dated extracts by hand.

* Run `staebler.py --sources` to compare the two Stamp Shelf and Collector Catalogue editions, price lists and meeting reprint. Confirm packet numbers against the January and March scans. Test the example JSON only in a fresh, empty browser profile.
* Run `comox-herring.py --sources` to compare the DFO file, Project Watershed lines, BC name records and the sailing directions. Check PAC 201 paragraph 248. The survey signs and DFO start dates describe different observations.
* Run `wilmot-polaris.py --scans --erfa` with Node 18+ and pyerfa installed. Check the handwritten D bearing on page two of the 1874 report. The model samples bearings across each October 15 and the ERFA check estimates the daily range for the full period. Keep unrounded angles for the published CSV.
* Run `healey-falls.py --live` for two scanned map sheets and the lock records. Verify the labelled elevations, survey year and print dates by eye. Preserve Department of National Defence and OCUL attribution with the map detail.
* Run `flippins.py --live` to check the published machine list and manual editions. Compare each part number to the printed pages. Load the eight-game CSV into Pinball Years and check that ties are excluded. The lists document titles and original parts tables.

For PDF and share image revisions use the fonts and Python packages described under December 21 printable activities. Review the text in `specialist_sheets.py` and `render_specialist.py` when updating the CSVs. The former uses the 1933 map crop in the article folder. Run from the repository root.

```sh
python3 scripts/field_notes/specialist_sheets.py
python3 scripts/field_notes/render_specialist.py
python3 -m unittest discover -s tests
python3 scripts/check_integration.py
python3 scripts/build.py
python3 scripts/check_integration.py --built
```

Review the duplex sheets and QR links, phone layouts, answers and charts. Keep the ten print downloads on the index accessible without scripts. Publish reviewed updates on main, then verify the public articles, PDFs, CSVs, map, sample JSON, share images, search, topics, feeds and dated sitemap.

## Finding and trying stories

The archive enhances each `article.entry` in `field-notes/index.html`.
Keep the heading link, summary and entry metadata. The activity filter
associates each local download in `#activities` with its article directory.
Check `/field-notes/?sheets=1` and `/field-notes/?find=Shubenacadie`.
The random button chooses among the current results. Search stays local.

The optional `data-try-note` sections use `field-notes/try.js` and
`field-notes/try.css`. The egg calculator uses whole cartons at entered
prices. The weather example reads the four rows of its 42-day comparison.
The stamp and plate activities load the existing sibling CSV files with
plain unquoted fields. After editing a source, check the schema and article
totals. At 100 cents compare the best exact order with orders costing up
to 100 cents. Check plate 6953 against all three date conventions. The
original tables and downloads remain available without JavaScript.

Build with `python3 scripts/build.py` and run `python3 tests/browser_smoke.py`
from the repository root. See `tests/tail_browser.py` for the browser checks.
Publish through main and verify the archive, both CSV requests and each
interactive story after Pages deploys.

## Six interactive records

The Field Notes shelf recognizes an interactive article by its direct
`a.try-this` link to `#experiment`. Keep the original text, download links
and sources intact. Check `/field-notes/?interactive=1` together with the
printable filter. For a new activity use a matching section and module
beside the article. The shared `field-notes/experiments.js` loader expects
non-empty, unquoted CSV rows with the published header. Keep additions
compatible or update the reader before changing those files.

| Article | Local source | Check after an edit |
| --- | --- | --- |
| The 1927 gale | storm-1927-08.csv | The storm bearing and the published radius use the same Sable Island reference. The nearest recorded centre is 364 km away. |
| Two Model 100s | radio-shack.csv, computer-budgets.csv | The two-portable purchase leaves one dollar before adjustment. Vary the CPI period with the third computer in the basket. |
| Game 7 | game7.csv | Compare November 2 and 9 at 01:00 for the city and the station independently. |
| Comox herring | comox-seasons.csv | Only complete seasons appear. Check 2012 against a three-way tie and open the site record. |
| Montréal eclipse | april.csv | Rank by absolute change, retaining the signed reading. The optional rectangular pulse is a hypothetical time average. |
| Halifax fungi | halifax-fungi.csv | Calendar dates come from the nine complete months. The toggle removes matching records, keeping the same days. |

Keep the original article reproduction procedures and frozen editions.
Refresh each CSV and its visible figures together. Run
`python3 scripts/check_integration.py`, `python3 scripts/build.py`,
`python3 scripts/check_integration.py --built` and the catalogue unit and
browser suites. Publish sources on main and check each experiment and
download on CoolCode after the Pages workflow finishes. No scheduled job,
credentials, new public tool or registry entry is involved.

## Vancouver’s January 2019 web crawl

[The April 2017 comparison](https://coolcode.ca/field-notes/vancouver-web-archive-april-2017/) uses the same fixed aggregate edition as the [Vancouver quiz](https://coolcode.ca/facts/vancouver-web/). The two views count the same two UTC dates, first against all revisits and then against the references to 2017. For the file exercise, count matching record IDs from the row for file 04. A calendar date alone cannot identify a particular file.

To revise the comparison, check the [Web History aggregate](https://coolcode.ca/webhistory/vancouver-crawl.json) against `facts/inputs/vancouver-web-2019.json`, then update the article, bar lengths, preview text and feed together. Keep archive files, captured pages, individual URLs and identifiers out of this repository. With Python 3 and Playwright’s Chromium installed, run these commands from the hub root.

```sh
python3 scripts/field_notes/render_vancouver.py
python3 -m unittest discover -s tests -p test_vancouver_note.py
```

Check both comparison views and the file exercise on a phone and desktop. Follow the normal hub test and publication steps above. Verify the article, its share image, the Field Notes feed and the link from Anatomy of a web page. This is a fixed historical example with no scheduled refresh.

## Where did the ChatGPT referrals go? · December 30, 2026

This is a fixed publication snapshot. From the English and French downloads of Canada.ca web analytics dataset 477da0bc-a3f8-4054-b7be-3a27a575f413 ending November 2026, align the 36 dates in the header, total visits and chatgpt.com rows. Verify both languages agree. Join the French file’s Conversational AI tools row by month. Use the English referring domain rows excluding Typed/Bookmarked for the ranks and median change. Keep the two dimensions separate.

For daily-shares.csv use Cloudflare Radar’s worldwide web crawler time series with metric REFERER, percentage normalization, limit 25 and UTC 1-day buckets for September 1 through December 28 inclusive. Keep the six provider columns in the CSV header without rescaling. Compare medians of unrounded daily observations and use a trailing window of up to seven readings for the chart. Run python3 -m unittest discover -s tests -p test_chatgpt_referral_note.py. After building, try all six choices and both links at /field-notes/where-did-chatgpt-referrals-go/. Verify the demo tag remains with both policies and the second referrer is blank. Keep any correction, chart, preview, RSS and article dates aligned and publish from main.

## Eleven data stories · December 30, 2026

These articles use fixed public snapshots. Each note lists the sources and the calculation beneath the chart. Every comparison starts with ordinary HTML and uses records.js to switch between locally stored views. Keep the defaults and alternate views in sync. Shared styles are in records.css.

* For Vancouver group by street, block and status, ranking full years with and without the IS filter. Compare both leader lists. Retain unknown seizure dates in the Quebec coin lots as empty fields. Compare the sum with the RCMP table without assuming a link between the records.
* For advertising keep the totals in figure 5 even where printed platform sums differ. For payphones divide annual per-phone revenue by actual calendar days before rounding. For FreeNets use the public opening milestones and the Toronto directory’s guest modem speed.
* For Toronto use both the dated web reports and the program file. Never interpolate admissions or overflow. For Willoughby follow the six linked snapshots by folder and keep observation dates separate from decision dates.
* For transit compare the New Year’s Eve section of Service Changes, The Buzzer and the news release. Recheck the five destination and time pairs against the reader table and confirmed_departure_pt in data.csv. Keep the three historical comparison columns from December 30 intact. Record each correction with the check time in Pacific time, ISO offset included, in verified_at, the article and its metadata. Keep the dates attached to the tap example. Rank the fall weekday buses using unrounded loads, keeping only direction reversals for the two-way ranking.
* For Dettah read opening and closing pairs in column P of the territorial workbook. For fireballs sort all peak times before checking coordinate completeness.

From the repository root, use Python 3.11 or later. For the share cards install the browser requirements in tests/browser-requirements.txt and Playwright Chromium or set CHROMIUM_PATH to the installed executable.

```sh
python3 scripts/field_notes/render_dec30.py
python3 -m unittest discover -s tests -p 'test_dec30*.py'
```

For edits, update the chart options, CSVs, preview, article dates, feed, topic and index together. Check the controls with a keyboard, at phone widths and on desktop. Follow the catalogue build and publication process above. Check canonical pages, linked tools, downloads, RSS and sitemap after Pages publishes main. These articles add no separate refresh job.

### Ontario on April 8, 2024

Download the [IESO demand CSV](https://reports-public.ieso.ca/public/Demand/PUB_Demand_2024.csv)
and [generator output XML](https://reports-public.ieso.ca/public/GenOutputbyFuelHourly/PUB_GenOutputbyFuelHourly_2024.xml)
as `demand.csv` and `hourly.xml`. Run the comparison from the repository root.

```sh
python3 scripts/field_notes/ontario_eclipse.py demand.csv hourly.xml > /tmp/ontario-eclipse.csv
diff -u field-notes/quebec-electricity-montreal-eclipse/ontario.csv /tmp/ontario-eclipse.csv
```

The two sources join on date and hour ending in fixed EST. For a full hour the
numerical MWh value also gives the hourly mean in MW. The generator report only
covers grid generation. The data cannot isolate how much of the Ontario demand
change came from local solar panels. The original Québec ranking uses only Québec data.

### Saskatoon and Nutana postmarks

For the January 1, 2027 puzzle, check the scans linked in
`field-notes/saskatoon-postmarks-1902/data.csv` against the three dates.
Turn the washout card 180 degrees to read Stratford. Keep the caption-only
transit evidence on the Isle of Man card separate. Check the office names
in Postmark Places against LAC IDs 20331 and 11250 (west), 11370 and 20064
(east). The marks in the puzzle are illustrations. Edit the inline drawing
and the one in `share.svg` together. Rebuild the social preview with
Inkscape and run the offline checks from the repository root.

```sh
(cd field-notes/saskatoon-postmarks-1902 && inkscape share.svg --export-filename=share.png)
python3 -m unittest discover -s tests -p 'test_saskatoon_postmarks.py'
```

Before publishing through the catalogue process above, check all three
choices by keyboard and confirm the office table is readable without
JavaScript. This historical comparison needs no automated refresh.
