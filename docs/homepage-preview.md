# Editing the unlisted homepage

The hub build generates the alternate homepage at `/v2/`. Its directory uses the same catalogue as the main homepage. Keep the preview out of public navigation, tool listings and sitemaps while it is under review.

Edit the opening questions and exhibit order in `scripts/home_preview.py`. Each visual names the place, period or source that it covers. Keep narrowly scoped studies tied to the relevant comparison. The weather exhibit, for example, links the Halifax winter study when the visitor has selected the Atlantic rainfall comparison.

The Toronto plates include their archive identifiers, crop coordinates and source hashes in `v2/assets/map-plates/sources.json`. The weather exhibit uses the saved daily records in Weather Archive's `data/station-examples.json`. Lock heights come from the Parks Canada navigation table linked below the two chambers. The orbit clocks use the NASA Planetary Systems period and host columns in Planet Papers. To refresh the dated register counts from a reviewed Gambling Regulator Watch checkout, run `python3 scripts/import_preview_register_dates.py /path/to/gamblingregulatorwatch/sources`. The normal hub build and all exhibits work from the saved data.

The opening radio dial uses the Canadian Table of Frequency Allocations and draws the wavelength in free space on a six-metre ruler. The salmon exhibit uses the DFO natural adult spawner measure throughout. A numerical zero, a blank estimate and a year with no survey row have distinct markings. The winter road exhibit follows the three Highway 1 sections from Wrigley to Fort Good Hope and counts the days their recorded intervals overlap. A conflicting date in one section leaves the corridor overlap unknown for that winter.

Refresh those exhibits from reviewed checkouts of the corresponding tools:

```sh
python3 scripts/import_preview_spectrum.py /path/to/spectrum-explorer
python3 scripts/import_preview_salmon.py /path/to/salmonlines/snapshot
python3 scripts/import_preview_winterroads.py /path/to/winterroadcalendar/web/data/history.json
```

After a refresh, compare the default readings with and without JavaScript. Select a different frequency, run and season, then follow the exhibit links to the full records.

Share the exhibit's own address, such as `/v2/orbit/` or `/v2/weather/`. Each address opens with that exhibit already selected in the HTML. Existing links such as `/v2/?view=orbit` redirect to the corresponding exhibit in browsers with JavaScript. The build gives each preview script and stylesheet a content-based filename so visitors receive the version that matches the page.

The orbit clock measures elapsed time from a shared starting mark. Each system is drawn face-on at its own scale. Planet Papers supplies the period and, when available in the same source solution, the eccentricity. A planet without a published eccentricity in that solution gets a labelled circular approximation. The year selector sets the slider's span to one complete revolution of Earth or the selected planet.

Run `python3 scripts/build.py` and `python3 tests/browser_smoke.py` to exercise the preview on desktop and phone. A successful main build deploys through the existing Pages workflow.
