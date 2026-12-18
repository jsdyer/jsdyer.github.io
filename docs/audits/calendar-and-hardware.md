# Calendar and hardware checks

Each of these tasks runs at 360 and 1280 pixels in the [public browser checks](../data-integrity.md#checking-the-answer-a-visitor-sees). They use synthetic records or public examples. The monitor only records a result code for each screen, the task and the check time.

| Tool | Visitor task | Evidence to check |
| --- | --- | --- |
| [Return Ledger](https://coolcode.ca/returnledger/) | Look up the example refund and export deadlines. Open the downloaded ICS file in [Calendar Repair](https://coolcode.ca/calendarrepair/). | The example shows $74.50 pending. The file contains three different all-day dates and omits the store name. Check the trail shoes in the receiving tool. |
| [Calendar Repair](https://coolcode.ca/calendarrepair/) | Import two exact copies of a March 14, 2027 appointment. Remove the extra copy and save a new calendar. | One event remains. Its original identifier and date survive, including on the day the clocks change in Halifax. |
| [Clock Drift](https://coolcode.ca/clockdrift/) | Import hourly offsets of 0, 7.2 and 14.4 milliseconds and inspect the last reading. | A gain of 7.2 milliseconds over 3,600,000 milliseconds is +2 parts per million. The final network delay is 11 milliseconds. |
| [Station Kit](https://coolcode.ca/stationkit/) | Search for Halifax Dockyard, choose MSC ID 8202240 and download both programs. | Each file names the selected station in the GeoMet query. One download supplies Python and the other an Arduino sketch. |

## Checks outside the monitor

For an end-to-end file test, open Return Ledger with a fresh profile. Export the examples, then open the file locally in Calendar Repair. Check the dates in the two views. Switching the viewer between Atlantic and Pacific time should preserve all-day dates. The [connection guide](https://coolcode.ca/connections/#pass-return-deadlines) uses a manual file choice. Neither app transfers the file in a link.

For a weather check, use **Check latest** and compare the station ID, timestamp, units and provider with the source report. A saved observation or an offline demo cannot establish that ECCC is reachable. The release checks included a live Sable Island lookup, a Halifax Dockyard console reading, a comparison of the Python and browser display pixels, and compilation of both demo and network modes for the generic ESP32 Dev Module. They did not include physical boards, wiring or display tests.

The clock test uses known offsets so a slow or missing time server cannot affect the arithmetic. The downloadable logger has separate packet tests. Confirming a particular computer's behaviour requires collecting its own readings. The logger leaves the system clock unchanged.

## Earlier coverage

[Breach Ledger](https://coolcode.ca/breachledger/) was added after the [427-tool review](litmus-2026-12-17.md). Its regular browser check compares two PowerSchool notices and opens the preparedness checklist. A separate release check filtered [Nova Scotia reports for MOVEit](https://coolcode.ca/breachledger/?region=Nova+Scotia&q=MOVEit), followed the [provincial affected groups link](https://novascotia.ca/privacy-breach/moveit-impacted-individuals/) and exercised the checklist offline. The checklist printed on two pages at both Letter and A4 sizes. These are individual tasks. The original review counts remain historical.
