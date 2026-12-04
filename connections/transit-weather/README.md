# Transit and weather

The page reads the published Transit Receipt browse index and the ECCC climate-daily API when opened. No scheduled copy is needed. The presets at the top of app.js are conveniences. Visitors can enter other seven-character climate IDs. The window covers the latest 90 calendar days for each stop and stays within one API page. A shared link follows the latest window. Use the Weather Archive link for the exact dates.

Follow the parent README to build and publish. Check a Halifax day against the corresponding stop summary, including the median conversion from seconds. Change the measure and check the station query. Try a climate ID outside the presets, a stop with no matched visits, and an unavailable weather API. Missing weather must never enter the zero group. Compare group totals with the sum of matched visits across the daily rows.
