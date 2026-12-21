# World Bank revisions in Data Drawer

The December 16, 2026 World Development Indicators release left 102 formerly numeric cells blank. On December 21 UTC the published [Data Drawer revision](https://github.com/jsdyer/datadrawer/commit/cf0870484fdae6190cf9da6b06318bf8012d814b) was checked against the World Bank CSV downloads and its JSON API. The two formats represent the same publisher. They agree on all 30,994 imported economy and year combinations, including 30,892 numeric values and the 102 explicit blanks. The earlier editions remain available. A missing value cannot be interpreted as zero.

| Indicator | Period | Imported rows | Newly blank |
| --- | --- | ---: | ---: |
| [Annual inflation](https://data.worldbank.org/indicator/FP.CPI.TOTL.ZG) | 1960–2025 | 11,557 | 12 |
| [Manufacturing share of GDP](https://data.worldbank.org/indicator/NV.IND.MANF.ZS) | 1960–2025 | 10,159 | 86 |
| [Personal remittances received](https://data.worldbank.org/indicator/BX.TRF.PWKR.DT.GD.ZS) | 1970–2025 | 9,278 | 4 |

## Rechecking a revision

Download the indicator CSV from the feed in [the status file](https://coolcode.ca/datadrawer/data/status.json). Match the economy code and calendar year against the World Bank's [source 2 JSON data](https://api.worldbank.org/v2/country/all/indicator/FP.CPI.TOTL.ZG?source=2&format=json&per_page=20000&date=1960:2025), substituting each indicator code. Match numbers with rounding tolerance. Require a present, empty CSV field and an explicit JSON null for each revised blank. A later release can differ.

The [collector](https://github.com/jsdyer/datadrawer/blob/cf0870484fdae6190cf9da6b06318bf8012d814b/scripts/drawers/historical.py) lists the reviewed cells and the three original CSV hashes. The dashboard separately matches each published archive hash, series, publisher, feed, unit, period range and counts. Its note names the reviewed series. Any new blanks outside those exact releases require review. Missing rows and incomplete archives retain their existing checks.
