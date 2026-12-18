# Checking Camp Calendar against Nova Scotia’s reservation records

On 18 December 2026, two independent calculations reproduced every grouped result in [Camp Calendar’s corrected edition](https://github.com/jsdyer/campcalendar/tree/68d438475f4d76bc3349164af65c29ad948d7ba1). The [July RV field note](https://coolcode.ca/field-notes/booking-july-rv-campsites-in-nova-scotia/) explains the correction.

## What changed the answer?

The [provincial export](https://data.novascotia.ca/datasets/4zt7-x443) includes both a detailed equipment description and a broad tent or RV flag. The [grouped source query](https://data.novascotia.ca/resource/4zt7-x443.json?%24select=arrivalyear%2Ctentorrv%2Ccount%28%2A%29+as+reservations&%24where=bookingtype%3D%27Campsite%27+AND+equipment%3D%272+or+more+Tents%27+AND+bookingstartdate%3E%3Dcreatedate+AND+night+%3E%3D+1&%24group=arrivalyear%2Ctentorrv&%24order=arrivalyear) shows that during 2011–2023, 50,081 qualifying reservations for two or more tents had the broad RV flag. In 2024, all 5,703 qualifying multi-tent bookings carried the tent flag. Using the same detailed field every year puts both types of tent in the tent group and the four RV sizes in the RV group.

We checked the 523,822 source records against the [official row count](https://data.novascotia.ca/resource/4zt7-x443.json?$select=count(*)). We excluded 16,236 records for other booking categories, one with unclassified equipment and 658 created after arrival. The remaining 506,927 overnight campsite reservations across 20 parks comprise 259,893 tents and 247,034 RVs. We calculate the arrival month and weekday from the actual date. For example, 44 records with October arrival dates say June in the text field. The departure dates and lengths of stay agreed for every included record.

## What does a reader see?

For [July RV arrivals](https://coolcode.ca/campcalendar/?park=Rissers+Beach&compare=Graves+Island&month=7&type=RV&day=weekend), each reservation counts once. We sort the number of days from creation to arrival and take the first value reaching each percentile. For an even count the median is the lower middle observation.

| Park and arrival days | Reservations | 25th percentile | Median | 75th percentile | Booked 91+ days ahead |
| --- | ---: | ---: | ---: | ---: | ---: |
| Rissers Beach, Fri–Sat | 2,351 | 15 | 97 | 108 | 1,449 (61.6%) |
| Graves Island, Fri–Sat | 2,576 | 6 | 53 | 101 | 1,077 (41.8%) |
| Rissers Beach, Sun–Thu | 5,362 | 5 | 76 | 103 | 2,348 (43.8%) |
| Graves Island, Sun–Thu | 4,449 | 1 | 20 | 92 | 1,154 (25.9%) |

The 44-day Friday/Saturday gap pools the 2011–2024 records. In [2024 alone](https://coolcode.ca/campcalendar/?park=Rissers+Beach&compare=Graves+Island&month=7&type=RV&day=weekend#annual), Rissers Beach had 109 stays with a median of 93 days and Graves Island had 165 with a median of 92 days. The records cannot establish a sellout date, current availability or an optimal day to book. Check [Nova Scotia Parks](https://parks.novascotia.ca/make-reservation) for current dates.

## How to reproduce the check

Use a local copy of the [provincial CSV](https://data.novascotia.ca/api/v3/views/4zt7-x443/export.csv) and the matching Camp Calendar checkout. The December 18 export had SHA-256 digest `af9567a67b3d922d0c4b7964f0d10cacd3189b64e2db7af8e97cb64be1dc69b2`. If the export changes, review its coverage and match it to the appropriate release before comparing results. Keep individual source rows out of public repositories.

The [independent checker](check_camp_calendar.py) uses only Python’s standard library. It reads the local CSV directly and never invokes the site’s importer. Run these commands from the catalogue repository.

```sh
python3 docs/audits/check_camp_calendar.py /path/to/export.csv ../campcalendar/web/data
python3 facts/miners/try_camping.py --check --checkout ../campcalendar
```

- All 1,087 pooled selections agreed on the sample count, quartiles, median and five lead-time bands.
- All 14,211 annual groups agreed, including 257 groups with one to four reservations. Their count and median are withheld. An absent group means no matching records. Zero days is a valid result.
- All 1,662 holiday groups agreed on the holiday, previous weekend, following weekend and pooled neighbours where available. At Rissers Beach on Labour Day weekend 2024, 69 bookings had a 52-day median, against 12 days for the 91 bookings across both nearby weekends.
- The [camping quiz](https://coolcode.ca/facts/try/camping/) uses 1,578 park summaries in 84 groups, giving 14,040 possible pairs. Data Drawer has 1,457 measured holiday comparisons. Twelve older RV readings now fall below the publication threshold on at least one weekend and are marked as gaps. Prior editions remain available.

## Visitor and calendar checks

Run `python3 scripts/replay_litmus.py --tool campcalendar --width 360` and repeat at 1280. The test follows the article into the comparison, checks 2024, switches arrival days, carries the filters through the park guide to August, then finds Kejimkujik and compares its calendar file to the displayed date. Camp Calendar’s browser suite also exercises failed requests, retries, duplicate park selections, saved links, a 1920 × 1200 PNG and guide pages without JavaScript.

At 320 pixels wide we also cycled through 20 parks, nine month settings, three equipment settings and three day settings. All 1,620 combinations displayed the expected result or empty state. We checked the five bars, each annual cell and the chart download threshold. No page was wider than the viewport.

An axe-core 4.10.3 scan initially flagged two narrow controls in the Rissers Beach booking season. On small screens, larger month controls now sit below the proportional columns. The repeat scan at 360 and 1280 pixels reported no automated violations on the comparison, July guide, long weekends, federal schedule or field note. We also used keyboard navigation and inspected the layouts and downloads. Automated scans cannot certify accessibility on every device.

The [Parks Canada schedule](https://parks.canada.ca/voyage-travel/reserve#dates) covers a separate federal reservation system. We reconciled 48 entries for 2027, including 47 calendar files and one pending opening at Red Deer. Five entries use the agency’s MDT/ABT label. Calendar events cover the date and retain the original clock label in the description. We checked the booking link against the official schedule. The reservation service blocked automated access, so checkout was outside the test.

Contains information licensed under the [Open Government Licence – Nova Scotia](https://support.novascotia.ca/services/open-data-portal-licence).
