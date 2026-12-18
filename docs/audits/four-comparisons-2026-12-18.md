# Four comparisons to try on CoolCode

By Jeffrey Dyer · 18 December 2026

## How much warmer was the next Saturday in Halifax?

Open [Decade Box on Canada Day 1995](https://coolcode.ca/decadebox/#date=1995-07-01&station=1108447). [Vancouver International Airport](https://api.weather.gc.ca/collections/climate-daily/items?f=json&CLIMATE_IDENTIFIER=1108447&LOCAL_YEAR=1995&LOCAL_MONTH=7&limit=31) recorded a high of 24.6 °C. Switch to [Halifax Stanfield](https://api.weather.gc.ca/collections/climate-daily/items?f=json&CLIMATE_IDENTIFIER=8202250&LOCAL_YEAR=1995&LOCAL_MONTH=7&limit=31). The high drops to 16.0 °C. Bryan Adams still tops the national chart.

Advance to [July 8 in Halifax](https://coolcode.ca/decadebox/#date=1995-07-08&station=8202250). The high reached 25.3 °C, up 9.3 °C in a week. On the [July 3 RPM chart](https://www.worldradiohistory.com/Archive-All-Music/RPM/90s/1995/RPM-1995-07-03.pdf#page=6), Rod Stewart’s “Leave Virginia Alone” rose from fifth to first.

Both dates use the July Canadian averages from [Statistics Canada’s retail price table](https://www150.statcan.gc.ca/t1/tbl1/en/tv.action?pid=1810000201). The four groceries total $5.59. Compare December’s $5.43. Milk, bread and eggs went up by a combined 10¢, but a kilogram of bananas fell from $1.43 to $1.17.

In the modem simulator, [halving the rate to 14.4 kbit/s](https://coolcode.ca/decadebox/#date=1995-07-08&station=8202250&kb=1440&bps=14400) doubles the ideal time for 1,440 kB from 6 min 40 s to 13 min 20 s.

## Can the faster computer use more energy per frame?

[Hardware Bench’s fictional render](https://coolcode.ca/hardwarebench/#example=render) takes 12 seconds on A and 8 seconds on B. At those rates A could finish 300 frames an hour and B could finish 450. That gives B a 50% lead on speed.

Multiply seconds by average watts for each job. A uses 12 × 80 = 960 joules and B uses 8 × 150 = 1,200 joules. One watt-hour is 3,600 joules. A completes 3.75 frames per watt-hour and B completes 3, a 20% drop.

Slide B’s power down to 120 W. Its eight-second frame now uses 960 joules, matching A. Choose [Thread mismatch](https://coolcode.ca/hardwarebench/#example=threads) to see why the tool withholds the comparison when B runs 16 threads against A’s eight.

Try two local CSV files with header `workload,settings,seconds`. Give one the row `Frame 42,8 threads,10` and the other `Frame 42,8 threads,8`. Confirm that the settings match. B now completes 25% more jobs an hour. With no power readings the efficiency graph stays hidden.

## Which of these cinemas still has a calendar?

Open [two B.C. drive-ins](https://coolcode.ca/cinematrail/?a=twilight&b=starlight). Langley’s [Twilight Drive-In](https://dailyhive.com/vancouver/twilight-drive-in-closed-final-goodbye) closed in 2024. The [Starlight Drive-In](https://www.starlightdrivein.ca/index.html) in Enderby publishes season updates. Check the operator’s dates before travelling.

Search for **Halifax**, set Oxford Theatre to A and pick Valley Drive-In for B. Reopen the [Nova Scotia pair](https://coolcode.ca/cinematrail/?a=oxford&b=valley). Halifax’s [Oxford Theatre](https://mediafiles.cineplex.com/press-releases/Cineplex%20Oxford%20Closure%20Release%20FINAL_20170831125632_0.PDF) closed in 2017. The [Valley Drive-In](https://www.valleydrivein.com/about) is in Cambridge.

## How can a year in the black include a short month?

Start with [Money Playground’s fictional bike repair](https://coolcode.ca/moneyplayground/?scene=bike). Each month two $1,125 paycheques cover $2,110 in other costs and $100 in subscriptions, leaving $40. By May the opening $100 and five monthly surpluses total $300. The $420 repair leaves a $120 shortfall, even though December ends at $160.

Reduce subscriptions to $76 starting in January. May closes at $0 and December at $448. Try $76.01. An extra cent each month puts May five cents short.

The savings lab runs a separate experiment. Put in $24 at the end of each month for ten years. At a fictional annual rate of 4% compounded monthly, the balance reaches $3,534.00. With prices rising 2% a year, that would buy what $2,899.11 buys at the start.

## Repeat the checks

With Playwright and Chromium installed, run these [visitor checks](../data-integrity.md#checking-the-answer-a-visitor-sees) at 360 and 1280 CSS pixels. The browser checks use CoolCode’s own pages. Review publisher records and cinema calendars separately. The timing files in the automated comparison are two small CSV examples created in memory.

```sh
python3 scripts/replay_litmus.py --tool decadebox --tool hardwarebench \
  --tool cinematrail --tool moneyplayground --report /tmp/four-comparisons.json
```
