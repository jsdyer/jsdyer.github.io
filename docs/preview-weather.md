# Station weather

The weather exhibit compares daily observations at two specific stations. Its original examples were individual months from Weather Archive. November 2024 was a saved Halifax example. The selectable dates now depend on the two station identifiers.

* The dated **Saved** buttons restore a bundled comparison. The Atlantic and Prairie pairs also have a second saved month. These snapshots work without contacting ECCC.
* **Load month** and **This month** request one month per station from [ECCC daily observations](https://api.weather.gc.ca/collections/climate-daily) in the visitor’s browser. No account, location or key is needed. ECCC receives the requests, including the visitor’s IP address. The page makes no automatic ECCC requests. On failure the previous chart stays visible.
* Daily coverage boundaries come from the [station inventory](https://api.weather.gc.ca/collections/climate-stations), using DLY_FIRST_DATE and DLY_LAST_DATE for historic records. The modern Toronto and Montréal airport identifiers differ from those in 2007. The modern northern pair uses Whitehorse Auto, which still reports snow depth, and Yellowknife A. These are separate choices so a change of instrument or site is visible.
* The status line gives the latest usable reading **in the requested month** at each station. Reports may lag, be revised or lack the selected measurement. A trace is distinct from a measured zero. A cross marks an absent or otherwise unplottable value. The day slider exposes flags. ECCC links point to individual archive records, which may be unavailable for missing dates.

## Maintenance

Keep the original examples and their Weather Archive comparison links together in the wx-data JSON block of templates/v2-weather.html. Configure current station IDs, names, start dates, measure and field in wx-recent there. Match the original slug only when the stations and measure are unchanged. Give a replacement pair a new slug. Set last to null for active stations. Verify the inventory periodically and close retired pairs explicitly.

From the hub root run `python3 scripts/refresh_preview_weather.py 2026-11`, substituting any completed YYYY-MM. The script retrieves the configured pairs and replaces only wx-recent after every station returns measurements. Check the chosen focus days and labels. No scheduled refresh is required to load current observations. Build with `python3 scripts/build.py`, preview dist locally, and check /weather/ on desktop and mobile. Publish via the usual hub Pages workflow. The build stays offline.
