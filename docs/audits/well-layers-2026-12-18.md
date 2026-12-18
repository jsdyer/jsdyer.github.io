# Reading two Alberta drilling reports

Checked on 18 December 2026 using the [Alberta Water Well Information Database](https://www.alberta.ca/alberta-water-well-information-database) (AWWID) snapshot retrieved on 17 December 2026. Contains information licensed under the [Open Government Licence – Alberta](https://open.alberta.ca/licence).

## What changes between 5 m and 10 m?

Open the [Alberta map](https://coolcode.ca/welllayers/?view=ab) or the [comparison at 10 m](https://coolcode.ca/welllayers/?view=ab&wells=40000,257312&metres=10). Change the depth to 5 m. Each column starts at its own ground surface.

| GIC well ID | Drilling completed | Drilled depth | At 5 m | At 10 m |
| --- | --- | --- | --- | --- |
| 40000 | 13 September 2001 | 195 ft | Shale, 14–24 ft | Shale, 27–45 ft |
| 257312 | 1 September 1981 | 220 ft | Till, 14–30 ft | Shale, 30–38 ft |

In [Alberta’s download](https://groundwater.alberta.ca/WaterWells/d/), use `Well_Reports.zip`. Find each `GIC_Well_ID` in `Wells`, join `Well_Reports` on `Well_ID` and find the matching `Lithologies` rows by `Well_Report_ID`. The province gives material bottoms in feet. Multiply by 0.3048 for metres. An interval ends just before its reported bottom. The next one starts there. Similar descriptions at two sites cannot establish a continuous geological layer.

## What does the median represent?

The [edition metadata](https://coolcode.ca/welllayers/data/ab/edition.json) lists 454,365 GIC IDs, 459,342 drilling reports and 2,634,497 material entries with usable bottoms. Of those IDs, 292,244 have at least one material entry and 422,732 have a positive drilled depth. AWWID also includes test holes and springs.

Using the rounded position of GIC 40000 as the centre, 343 IDs fall within 10 km. Of these, 326 have a positive drilled depth. Take the largest positive drilled depth for each ID, sort those 326 values and average the two middle entries. The median is 100 ft, or 30.48 m. A coordinate can represent the centre of a quarter-section. The radius and distances are approximate.

## What runs again?

The visitor check opens the map from the Well Layers homepage, checks the summary, reads both columns and reopens the shared pair at 5 m. It verifies the destination of each provincial report link without downloading those reports. The public extract omits owner names, addresses, legal land descriptions and free-text comments. Shared comparisons identify wells, reports and depth. The visitor’s search coordinates stay in the browser.

Run the check at 360 and 1280 CSS pixels with Playwright and Chromium installed.

```sh
python3 scripts/replay_litmus.py --tool welllayers --report /tmp/well-layers-check.json
```

The Alberta edition has its own catalogue date and count. A refresh of the other provincial samples does not update Alberta. When replacing the Alberta snapshot, recheck the two reports and the 10 km calculation before changing the expected figures.
