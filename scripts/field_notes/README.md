# Rechecking the December 20, 2026 Field Notes

By Jeffrey Dyer

These are dated editorial comparisons. The catalogue build does not access the network for the research. Keep the source HTML and reviewed aggregate CSVs in the five article folders under `field-notes/`. The individual project sites keep their own schedules.

Use Python 3.11 or later with a time zone database. Run each calculation in its own empty working directory, using the absolute path to the script. They cache inputs or overwrite same-named outputs in the working directory. Compare outputs to the published tables before changing a story.

* `game7.py` downloads the Toronto annual archive (allow 250 MB), pinned CoolCode inputs and the MLB feed. Compare `game7.csv`, `midnights.csv`, the station count after the final play, weekday baselines and the top midnight hours. Use the play end in UTC with the offset in effect at the play.
* `lost_villages.py` prints JSON. Compare the events against offices.csv and local_names against decisions.csv. Check the original Library and Archives Canada office links from the CSV, the society’s village list, the 1983 newspaper scan and the 2009 BNA Topics correction separately. The office labels are reviewed matches. To cross-check the geography independently, use the [Ontario CGNDB extract](https://ftp.maps.canada.ca/pub/nrcan_rncan/vector/geobase_cgn_toponyme/prov_csv_eng/cgn_on_csv_eng.zip).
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
