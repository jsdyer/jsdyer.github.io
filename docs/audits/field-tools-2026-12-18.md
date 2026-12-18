# Four field tools · December 18, 2026

Run these examples on a phone and a desktop. The [daily visitor checks](../data-integrity.md#checking-the-answer-a-visitor-sees) use the saved editions so a publisher outage does not change the answers. Repeat a check with `python3 scripts/replay_litmus.py --tool glacierledger` or substitute another tool ID from the links.

## Compare two glacier records

Open [Peyto and Place, 2014–2023](https://coolcode.ca/glacierledger/?site=57&compare=41&from=2014&to=2023&year=2023&edition=2026-02-10). At 2023 the readings are −2.760 for Peyto and −3.721 for Place in metres of water equivalent. The source notes describe how the Peyto value was estimated. Download the CSV and find 2014. Place has a blank balance that year. Both sites exclude 2014 from the paired summary. The export keeps all 20 rows, one per site per year.

For the [Peyto question](https://coolcode.ca/facts/glaciers/#glaciers-peyto), filter the [WGMS February 2026 edition](https://doi.org/10.5904/wgms-fog-2026-02-10) in `data/mass_balance.csv` to Canada and glacier ID 57. Eight of its 60 annual balances are positive. The last positive year is 2000. The 2025 balance is preliminary. The [three-question quiz](https://coolcode.ca/facts/quiz/?topic=glaciers) uses a separate, reproducible [extract](../../facts/inputs/glaciers-2026-02-10.json).

## Identify a survey tablet

Start in [Vancouver](https://coolcode.ca/benchmarkwalk/?gcm=813733), then search for **88H4682**. It should select [GCM 415133](https://coolcode.ca/benchmarkwalk/?gcm=415133) in Langley Township. The nearby names link should carry latitude 49.185609, longitude −122.675335 and a 10 km radius. Compare the marking and coordinates with the [BC record](https://openmaps.gov.bc.ca/geo/pub/wfs?service=WFS&version=1.0.0&request=GetFeature&typeName=pub:WHSE_REFERENCE.MASCOT_GEODETIC_CONTROL&outputFormat=json&srsName=EPSG:4326&CQL_FILTER=GCM_NUMBER=415133).

Set a 500 m radius. The December 18 edition contains four records including the centre. Tablet 88H4641 is about 147 m away in a straight line. Check the GPS waypoint export separately. Record locations say nothing about safe access, condition or the path to take.

## Build a clock for Vancouver

Open [Vancouver station 07735 at 10:00 UTC](https://coolcode.ca/tidedial/?station=07735&at=2026-12-18T10:00Z). The [Canadian Hydrographic Service](https://tides.gc.ca/en/stations/07735) predicted a high at 08:33, a low at 13:06 and a high at 19:52 UTC. The first half-turn takes 273 minutes and the next 406. After 87 minutes the pointer has travelled 180 × 87 ÷ 273 = 57.4 degrees clockwise from high.

Download the controller. The visitor check reads the embedded plan and confirms those two intervals without executing the download. The project tests check a simulated motor. The paper dial and powered mechanism still need a physical test. A hand past its last prediction can be stationary. This clock must never be used for navigation.

## Check a reported time across midnight

In the [Manitoba example](https://coolcode.ca/explainthelight/?example=manitoba), September 10 at 8:12 pm in The Pas becomes September 11 at 01:12 UTC. The first three-hour interval of that UTC day has a planetary Kp of 1 in the [GFZ series](https://doi.org/10.5880/Kp.0001). The [JPL record](https://ssd-api.jpl.nasa.gov/fireball.api?date-min=2026-09-11&date-max=2026-09-12) at 01:12:11 gives a peak position of 54.4° N, 100.1° W.

The link to [Fireball Ledger](https://coolcode.ca/fireballledger/?day=2026-09-11) passes the UTC date. Check the time as well. The same day contains another entry at 10:18:03 UTC. The example is a hypothetical sighting near a recorded event. A time and position match alone cannot identify what a person saw.
