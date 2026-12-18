# Four questions to try on CoolCode

By Jeffrey Dyer · 18 December 2026

## Would a second barrel have helped in July 2025?

In [Rain Barrel](https://coolcode.ca/rainbarrel/#edition=2026-12-18&a=1102912&b=8202251&month=2025-07&day=8&roof=50&draw=20&capacity=200&rate=80), start empty and collect 80% of the rain on 50 m². Each millimetre supplies 40 L before overflow. Draw up to 20 L each evening. At [Fort Langley](https://api.weather.gc.ca/collections/climate-daily/items?f=json&CLIMATE_IDENTIFIER=1102912&LOCAL_YEAR=2025&LOCAL_MONTH=7&limit=31), 12.8 mm on July 8 alone supplies 512 L. A second 200 L barrel raises the month’s modelled water use from 268 to 468 L.

At [Halifax Stanfield](https://api.weather.gc.ca/collections/climate-daily/items?f=json&CLIMATE_IDENTIFIER=8202251&LOCAL_YEAR=2025&LOCAL_MONTH=7&limit=31), both systems supply 600 L. Raise evening use to 25 L. The same rainfall now supplies 703 L with one barrel and 750 L with two. Select July 30. One barrel supplies just 3 L that evening. Two supply all 25 L.

## How much changed in eight days at the Victoria observatory?

Open [plate 7282](https://coolcode.ca/plaskettplates/?view=trial&plate=7282&line=he&period=14.55000) from March 10, 1922. Its helium line gives +200.8 km/s at orbital phase 0.219. Advance to March 18. Plate 7301 gives −182.6 km/s. Shorten the trial period from 14.55 to 14.4 days. The trial phase moves from 0.713 to 0.769, close to the published 0.771. Choose **Published phases** and switch to [hydrogen on the same plate](https://coolcode.ca/plaskettplates/?view=published&plate=7301&line=h&period=14.40000). The phase stays at 0.771 while the measured velocity changes to −221.8 km/s. See [T. J. Davidge, Table A2](https://nrc-publications.canada.ca/eng/view/ft/?id=a38f0dcb-b0fd-45cd-a3f8-34470ec1a8f2#page=23) for the two line measurements.

## How can a moving buoy get closer to its starting point?

Open [buoy 0358188 at 18:00 UTC on February 8, 1990](https://coolcode.ca/drifttracks/?buoy=0358188&at=1990-02-08T18). Select **+1 day**. The sum of three-hour track segments rises from 1,799 to 1,837 km. Distance from the first point in the file falls from 1,271 to 1,239 km. Look up ARGOS 0358188 in the [1990 Kiel drifter file](https://api-proxy.edh-cde.dfo-mpo.gc.ca/catalogue/records/8d3bf523-098a-4811-8054-d012861669f5/attachments/1990-eng.csv). Its longitude column counts west as positive. The February 9 reading of 42.092 corresponds to 42.092° W.

## Where were the two trackballs?

Start with [Arcade Chronicle](https://coolcode.ca/arcadechronicle/). A trackball and a vertical picture fit both Centipede and Millipede. Switch to [horizontal with two people playing together](https://coolcode.ca/arcadechronicle/#control=trackball&screen=horizontal&players=2&a=atarifb&b=marble). [Atari Football, figure 1-1](https://arcarc.xmission.com/PDF_Arcade_Atari_Kee/Football/Football_TM-126_3rd_Printing.pdf#page=10) shows the controls at opposite ends of the table. Type **side by side** to find [Marble Madness, figure 5-1](https://arcarc.xmission.com/PDF_Arcade_Atari_Kee/Marble_Madness/Marble_Madness_TM-276_1st_Printing.pdf#page=33). Open the comparison link again. It carries machine IDs and menu selections. The search words stay in the original tab.

## Repeat the checks

With Playwright and Chromium installed, run the [visitor checks](../data-integrity.md#checking-the-answer-a-visitor-sees) at 360 and 1280 CSS pixels. Review external references separately.

```sh
python3 scripts/replay_litmus.py --tool rainbarrel --tool plaskettplates \
  --tool drifttracks --tool arcadechronicle --report /tmp/four-experiments.json
```
