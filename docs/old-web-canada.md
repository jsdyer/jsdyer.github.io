# [Canada by Year](https://coolcode.ca/topics/what-happened-to-old-websites/#canada=2002)

A view inside [Old Web Explorer](old-web.md). Visit [the 1948 proposal](https://coolcode.ca/topics/what-happened-to-old-websites/#canada=1948), [Saskatoon in 1955](https://coolcode.ca/topics/what-happened-to-old-websites/#canada=1955), [Langley in 1993](https://coolcode.ca/topics/what-happened-to-old-websites/#canada=1993&place=citylangleybc) or [the change in dial-up subscriptions from 2001 to 2002](https://coolcode.ca/topics/what-happened-to-old-websites/#canada=2002&series=dial-up-2001&vs=2001).

## What a year means

The edition covers 1948–2026. The opening years cover digital communication and its precursors. The dates are dates of events, demonstrations, recollections, offers and observations, which can precede publication of their sources. A proposal or announced project cannot establish that a service was available. The accounts are examples, and a connection in one community tells us little about access elsewhere. Some Government of Canada publications display an archive notice before the scanned document.

The browser reads three same-site files when the year view opens. It keeps choices in the URL fragment. No address, account, modem, software download or permission to read local files is needed. The CSV contains the selected year's stories and national figures with sources, excluding separate local, price and simulator controls. The timeline and graphics use no generated estimates to fill gaps.

- [canada-stories.json](../assets/old-web/data/canada-stories.json) contains editorial selections with source and date. The other Canadian cultural milestones are selected from Streaming History.
- [canada-stats.json](../assets/old-web/data/canada-stats.json) contains transcribed statistics. Keep each edition and definition under its own key. The chart and comparison picker use only the records for that key. Some measures have only one observation.
- [canada.json](../assets/old-web/data/canada.json) contains the other public extracts below. It includes unrounded national values, source URLs and revision dates for the four ITU series. The latest record date differs by source. The 2026 edition includes partial-year observations.

## World Development Indicators

Adapted from ITU, via World Bank, World Development Indicators, under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). We selected Canadian observations, omitted missing values and pre-1985 mobile placeholders and rounded values for display. The API returned a December 16, 2026 revision. Historical estimates may change. Percentages may differ from national surveys because the reference populations, periods and definitions differ.

- [Individuals using the internet](https://data.worldbank.org/indicator/IT.NET.USER.ZS?locations=CA), 1990–2024. This is an estimated share of people using the internet at any location.
- [Fixed broadband subscriptions per 100 people](https://data.worldbank.org/indicator/IT.NET.BBND.P2?locations=CA), 1998–2025.
- [Mobile cellular subscriptions per 100 people](https://data.worldbank.org/indicator/IT.CEL.SETS.P2?locations=CA), 1985–2025.
- [Fixed telephone subscriptions per 100 people](https://data.worldbank.org/indicator/IT.MLT.MAIN.P2?locations=CA), 1960–2025.

## Linked collections

- [BBS Atlas](https://github.com/jsdyer/bbsatlas) supplies one dated FidoNet nodelist per year for 1986–2026. We keep the 23 reviewed Canadian telephone prefixes and 117 city labels with Canadian province or territory suffixes. Locations reflect directory labels and area codes of their day. A listing can be one of several on a board. The highest sampled value uses the first year in case of a tie. Never add the city and area rows.
- [First Online](https://github.com/jsdyer/firstonline) supplies Statistics Canada estimates for purchases among households classified by speed and use, 2001–03. The full study and footnotes are linked there.
- [Shareware Shelf](https://github.com/jsdyer/sharewareshelf) supplies one dated Tucows record per year for 1993–2004. The filename and byte count come from the Internet Archive file manifest. The catalogue date need not match the file version. [Web History](https://github.com/jsdyer/webhistory) supplies the last available global HTTP Archive median desktop page weight per calendar year from 2010 through November 2026. We follow Web History's convention of 1,024 bytes per KB.
- The timer simulates a transfer of those bytes at 90% of the selected decimal rate. Seconds are rounded up. It omits call setup, latency, compression, server delays and individual requests. Try [Slow Web](https://coolcode.ca/slowweb/) for the separate ideal line-rate model. Download times and browser releases are illustrative international context. They do not establish what Canadians used.
- [Browser Wars](https://github.com/jsdyer/browserwars) supplies the last listed MDN release per family and year. Follow the links for feature support. [Streaming History](https://github.com/jsdyer/streaminghistory) supplies Canadian events with individual publisher citations.
- [Internet Bills](https://github.com/jsdyer/internetbills) supplies the nominal Canadian averages for every available level from ISED's 2023 historical study through 2023, then the 2025 edition for 2024–25. Speed bands differ by study. The individual Bell ad and JUCE offer are separate examples. [Retro Computer Store](https://github.com/jsdyer/retrocomputerstore) supplies Canadian price records for selected models with links to advertisements and announcements.

## Updating the edition

Use Python 3.11 or later. The [importer](../scripts/old_web/prepare_canada.py) pins CoolCode source commits. It reuses the supplied cache, fetching missing inputs from those commits and the public World Bank API. To reproduce an existing World Bank vintage, retain its four API responses. To refresh, use a new cache directory and review the diff before publishing. Routine site builds read the committed JSON offline.

```sh
python3 scripts/old_web/prepare_canada.py --cache /tmp/old-web-canada
node --test tests/old-web-canada.test.mjs
python3 scripts/build.py
```

For another year, revise the edition bounds, national data and dated accounts, then update the year options and tick links in the template and the coverage checks. The app checks the selected year against the evidence and only looks up known identifiers for local places, speeds and series. Review each new series for denominator, gaps, territory coverage and units.


# Canadian household and subscription data

The numbers in `canada-stats.json` are published estimates. Every series includes the source URL. Years refer to the observations, even when a source was published much later. Missing years remain absent. The percentage base matters. For example, in 2002, 54.5% of households reported using the Internet from home. Dial-up accounted for 46.1% of residential subscriptions that year. Those two numbers answer different questions.

## Statistics Canada

Adapted from Statistics Canada, *Household Facilities and Equipment* (selected years from 1986 to 1996), *Survey of Household Spending* (1997–2009 and 2010–2023) and *Household Internet Use Survey* (1997–2003). This does not constitute an endorsement by Statistics Canada of this product. See the [Statistics Canada Open Licence](https://www.statcan.gc.ca/en/reference/licence).

### Before the spending survey

Use the Canada percentages in catalogue 64-202, linked from the records. These May surveys distinguish home computers, modems and Internet access. A computer could be entirely offline. A modem could connect to another computer independently of an Internet subscription.

* The 1996 edition, Text Table I, printed page 17, supplies home computers for 1986, 1991 and 1994–96, modems for 1994–96 and Internet use in 1996. Table 5.6, page 51, also provides 1996 counts and exclusions. It excludes systems limited to playing games or used solely for business. It counts internal and external modems.
* The 1988 edition reports 12.6% in its discussion of computers. The 1992 edition, Text Table 1, supplies 1990 and 1992. The 1993 edition reports 23.3% in its discussion of household equipment.
* Older tables can differ by a tenth of a percentage point. We used the 1996 retrospective for 1986 and 1991. The 1992 retrospective put those years at 10.4% and 18.6%. Keep each edition identifiable.
* The picker uses the spending survey starting in 1997. The May 1997 facilities survey has a different reference period.

### Refreshing the four CSV tables

For each link, unpack the ZIP, read the main CSV as UTF-8 with an optional byte order mark, and check the notes in the metadata CSV. Select `GEO = Canada`. Use `REF_DATE` as the year and numeric `VALUE` as published. The current selection uses only nonempty values with blank `STATUS`. Review any new flags before adding observations.

| CSV | Selection |
| --- | --- |
| [11-10-0216-01](https://www150.statcan.gc.ca/n1/tbl/csv/11100216-eng.zip) | Select “Percent of households reporting” and the rows for a home computer and Internet use from home. |
| [11-10-0228-01](https://www150.statcan.gc.ca/n1/tbl/csv/11100228-eng.zip) | Use the same statistic after the spending survey redesign. Add the cable, high-speed telephone and fibre-optic connection rows. |
| [22-10-0038-01](https://www150.statcan.gc.ca/n1/tbl/csv/22100038-eng.zip) | Select “All households” and the purposes E-mail, Playing games, Chat groups, Obtain and save music, Listen to the radio and Electronic banking. |
| [22-10-0034-01](https://www150.statcan.gc.ca/n1/tbl/csv/22100034-eng.zip) | Select “Public library” for regular Internet use by location. |

Table 11-10-0216-01 includes territories in the Canada figure for 1998, 1999 and odd years starting in 2001. Other years use the ten provinces. The 2010 redesign has separate keys. Table 11-10-0228-01 became biennial after 2017 and contains changing connection categories. A household can report more than one type. The computer series ends here in 2019.

The Internet use survey records household activities in a typical month. Each percentage covers all households, including those without home Internet. Respondents could report several activities or locations. The [survey analysis](https://www150.statcan.gc.ca/n1/pub/88f0006x/2008003/part-partie1-eng.htm) describes the 2003 endpoint and the change to an individual survey in 2005.

## Canadian Radio-television and Telecommunications Commission

The linked reports supply selected figures from CRTC data collection. This independent compilation is unofficial. The original reports remain subject to the [CRTC terms](https://crtc.gc.ca/eng/copyright.htm). The software licence does not relicense the source publications.

To check dial-up, read the national share of residential Internet subscriptions. Use the total row across providers and the published percentage. Rounded counts can give slightly different results.

| Years shown | Source in the corresponding record |
| --- | --- |
| 1998–2000 | 2002 report to the Governor in Council, PDF page 54, residential dial-up subscriptions, whole percentages |
| 2001–05 | 2006 Telecommunications Monitoring Report, table 4.4.9 |
| 2006–10 | 2011 Communications Monitoring Report, table 5.3.2 |
| 2011–13 | 2014 Communications Monitoring Report, table 5.3.4 |

The 2026 Canadian Telecommunications Market Report supplies the 2020–24 observations. Figure 23 gives the Canada and rural percentages of households with access to an unlimited plan of at least 50 Mbps downstream and 10 Mbps upstream. Figure 24 gives national gigabit availability. Coverage measures which services could be ordered. Figure 29 gives monthly residential use in GB, including uploads and downloads. It measures traffic, independent of advertised speed.
