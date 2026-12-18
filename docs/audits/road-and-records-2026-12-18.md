# Visitor checks for roads, municipal work and public records

These are reproducible examples for the [December 18, 2026 releases](../data-integrity.md#checking-the-answer-a-visitor-sees). The five checks below run on 360 and 1280 pixel screens with a fresh profile. The results on the admin page include the task, check time and outcome. They exclude downloaded files and browser storage.

## Automated comparisons

| Start here | What to try | What to check |
| --- | --- | --- |
| [Road Pulse · Highway 3](https://coolcode.ca/roadpulse/?view=history&year=2017&road=route%3AHighway+3&kind=closed) | Download the annual counts for closure mentions. | In 2017 there are 77 dates and 98 distinct IDs. A single date can contain multiple reports. The CSV also links to the original annual files. |
| [Streetwork Diary · Vancouver](https://coolcode.ca/streetworkdiary/?city=vancouver) | Filter potholes to **Service provided**. In [Toronto](https://coolcode.ca/streetworkdiary/?city=toronto) filter to **Completed**. Download each selection. | Match each CSV to its visible rows. Vancouver publishes a closure reason and dates. Toronto supplies a status but no completion date. Its export omits time to closure. |
| [Project Impact](https://coolcode.ca/projectimpact/) | Save an assessment to the shortlist and reload the page. | The saved Registry ID survives. Removing the only entry leaves a count of zero. Comparing notices on a later visit uses the last opened shortlist as its baseline. |
| [Data Drawer · Nova Scotia](https://coolcode.ca/datadrawer/?drawer=localcpi&id=CA-NS&from=2025-10&to=2026-10#explore) | Follow the October 2026 reading into Release Receipt and return. | The outgoing link carries Statistics Canada vector 41691513, the month and a capture time. The receiving page selects October 2026. The return trip restores the October 2025 to October 2026 window. |
| [Science Arcade · Vancouver](https://coolcode.ca/sciencearcade/field-lab/?gauge=07735#tide) | Move the guess up by 1 cm and reveal the third day. | The forecast is 4.688 m. The guess becomes 4.698 m. The highest hourly reading in the hidden 24 hours was 4.831 m. The link goes to Tide Receipt station 07735. |

The Vancouver tide challenge uses 72 paired hourly readings from December 12 at 09:00 UTC through December 15 at 08:00 UTC. It scores the highest **sampled hour** on day three. The water may have peaked between readings. Use the game as a learning exercise. It cannot support navigation.

## Road records checked against the source

For the [May 21 DriveBC edition](https://catalogue.data.gov.bc.ca/dataset/historical-drivebc-events), the four recovered CSVs contain 611,887 rows. Each has provincial updates on 365 dates. We compared the date and ID pairs with the earlier Coquihalla and Fraser Canyon extracts. We also checked the province-wide Highway 3 results against the raw closure wording and traffic pattern. The archive has 20 editions and 3,409,518 source rows including revisions. The first year has 231 days of provincial updates.

| File year | Rows in the province-wide file | Highway 3 dates with a closure mention | Distinct IDs mentioning a closure |
| --- | ---: | ---: | ---: |
| 2009 | 142,458 | 31 | 36 |
| 2010 | 112,550 | 36 | 36 |
| 2013 | 201,802 | 45 | 44 |
| 2017 | 155,077 | 77 | 98 |

A mention can describe a planned closure. The annual counts cannot establish how long a road was closed.

## Other release checks

- [Care Compass](https://coolcode.ca/carecompass/?province=MB) keeps dates visible when a source returns fewer providers. On December 18, all 636 Manitoba results were present in the saved 1,239. The Northwest Territories unfiltered results included 97 distinct profile links. Community filters found 103, with 85 in common. Neither listing established that a provider had closed. Separate directory checks found 76 Yukon listings and 55 Nunavut entries.
- [Port Window](https://coolcode.ca/portwindow/?port=HAL) and [Harbour Now](https://coolcode.ca/harbournow/) separate dated release notices from an unsuccessful check. The Halifax access check failed. Saint John gave a January 2027 release window. Charlottetown had an earlier notice and a later unsuccessful retrieval. An unavailable table leaves the call count unknown.
- [Spectrum Atlas · Halifax](https://coolcode.ca/spectrumatlas/?province=NS&lowKHz=3500000&highKHz=3650000&city=halifax&km=25#changes) compares the September 1 and December 1 terrestrial files by licence and record ID. Within 25 km, in the range from 3,500 MHz up to but excluding 3,650 MHz, 574 groups appeared, 281 changed and 454 disappeared. An ID change alone cannot establish that a tower opened or closed.
- [Transit Receipt · Halifax](https://coolcode.ca/transitreceipt/?agency=halifax&line=1&stop=6107#bus-guide) separates the wider bus timetable and forecast sample from the longer seven-stop archive. An eligible trip has usable GPS evidence. A match requires an in-window reading near the stop. Actual boarding time remains unknown.
- [ATIP Records Explorer](https://coolcode.ca/atip/) stores dates, references and filenames for a saved record. Export outstanding requests by institution and check that finished requests are excluded. The log and Project Impact shortlist use unencrypted browser storage. Neither service submits a request.
