# Latest in the data

[Latest in the data](https://coolcode.ca/latest/) collects dated developments from public records already held by CoolCode tools. Each card opens an explorer and links to the publisher. Where an explorer cannot open an individual record, the link opens the relevant controls or a filtered list. Some publisher links show a rolling feed. Use the reported date, place or reference to compare the saved observation.

The homepage starts with three highlights from the past seven UTC calendar dates, giving different subjects a turn. The full page includes the other selections, search, subject filters and a report on each source. The page stays out of public navigation and sitemaps during the preview.

## Reading the dates

* `when` is the event named on the card, such as a vote, publication, observation or resolution. A deadline comparison uses the first observation of the changed edition. Routine downloads cannot advance it.
* A timestamp carries an offset and is stored in UTC. A date supplied without a reliable time stays a calendar date. The 24-hour filter needs an exact time. Seven and 30 days count calendar dates including the current UTC date.
* `first` is when the collector first included this item in the retained edition. RSS uses it for delivery and gives the event date in the description. Corrections under the same identifier preserve the original delivery time.
* `checked` dates the collection run. A successful read means the tool snapshot was readable. The underlying publisher can be older, and a quiet source can have no qualifying items.

## What qualifies

These rules select examples from the available snapshots. Coverage varies by tool. Counts and comparisons can change as records arrive. Always check the publisher before relying on a deadline, recall, service status or current condition.

| Tool | Selection |
| --- | --- |
| Vote Record | The Commons division with the narrowest yea–nay margin that day. Paired MPs are shown separately. |
| BankRate Lab | A policy rate change or a new high or low for USD in Canadian dollars or the five-year yield. Each chart uses 20 available readings and excludes missing values. Ties do not set a new extreme. |
| Dock Diary | The largest qualifying shift per network and local day. A station gains or loses at least ten bikes or return spaces to or from zero, with a corresponding move in the other count. Both readings must be usable and within two hours. Redistribution can change availability. |
| Road Pulse | The largest qualifying change per province and UTC day in Alberta, BC, Manitoba, New Brunswick or Ontario. Consecutive nonempty snapshots must cover the same scope within nine hours, with a net difference of at least ten listings and at least 10% of the previous count. Provincial feeds cover different types of work. |
| Border Pulse | The longest exact traveller wait reported entering Canada each UTC day, starting at 30 minutes. Ranges are excluded. |
| Buoy Bench | The largest qualifying significant wave height per station and UTC day. It must reach 1 m and exceed the preceding 24-hour median by at least 50% and 0.5 m. At least 12 earlier readings are required. The newest revision wins at each observation time. |
| Flight Weather | The largest Vancouver–Halifax airport temperature gap that UTC day, starting at 10 °C. Both routine METAR observations must have the same timestamp. |
| Hotspot Ledger | The largest valid single species count of at least 100 per site and local date in the latest eBird reports. Ambiguous local times retain only the date. Checklist counts do not estimate the population. |
| NASA Overhead | The closest listed Earth approach on the matching UTC date when asteroid data are available in the last three captures. Distances are orbit estimates. |
| Recall Radar | An example per issuer and update date among unarchived notices with official Canadian links. An update may concern an older recall. |
| Consultation Watch | The opening date of a consultation listed as accepting input with a closing date. Participation can close while the card remains visible. |
| Exploit Graveyard | Canadian Cyber Centre notice updates grouped by day, with distinct vulnerability identifiers and matches in the US exploited vulnerabilities catalogue. |
| Patch Signal | Additions to the US CISA catalogue grouped by listing date. The example favours known ransomware use and vendor clusters. Listing dates can follow discovery by years. |
| PIPEDA Findings | Dated publications from the Privacy Commissioner, grouped by publication date. A case may concern much earlier events. |
| Order in Council Diary | An example from the day's approved orders, favouring regulatory changes. The explorer opens the saved edition. |
| Status Ledger | Provider incidents in the latest capture, dated by resolution when available or by the reported start. The interval between those timestamps can include periods of normal service. Scheduled maintenance is excluded. |
| Bid Window | A published opportunity from the open file and, when available, a comparison of changed closing times across editions. Both closing times must be present and different. Times use the file's fixed UTC−05:00. The observation time cannot establish when a buyer amended a notice. |

The collector keeps at most two items per tool and UTC date. Within that group a higher editorial weight wins, followed by event time and a stable identifier. Weights range from one to five and only guide selection. The full list orders dates newest first. Future events are excluded.

## Refresh and troubleshoot

The catalogue workflow checks these feeds at 01:23, 07:23, 13:23 and 19:23 UTC, subject to runner delays. It saves the edition and requests a Pages build. The watchdog reads the published check time with an 18-hour maximum age. Check individual source results on the page if only one tool appears quiet.

Run from the repository root with Python and an up-to-date time zone database. The tests and site build use local files. Collection needs network access to the published CoolCode snapshots.

```sh
python3 -m unittest discover -s tests -p 'test_latest*.py'
python3 scripts/collect_latest.py
python3 scripts/build.py
```

Keep `data/latest.json` between runs. It supplies stable first-seen times and retains selected stories from rolling snapshots for up to 30 UTC dates, subject to the daily limit. A later observation with the same key replaces the text and evidence. An omitted record can remain until expiry. For a retraction, correct the upstream selection and remove any obsolete retained item before rebuilding.

A failed adapter discards its partial output. Older eligible items remain, and the per-tool report keeps the last successful read. Inspect the warning in the collection log and compare the tool's published schema and dates before retrying. If every adapter fails, the command exits with an error and leaves the previous file intact. A successful collection replaces the file atomically.

The build writes these files under `dist/latest/` alongside the page.

* `items.json` contains dated cards with catalogue names and topics.
* `status.json` gives the check time, read counts and story count. The page and retained file give individual source results.
* `feed.xml` is the separate RSS feed for data highlights. Field Notes and release announcements continue in [News and RSS](preview-news.md).

To add coverage, register a reader in the collector, assign the catalogue ID a subject in `scripts/latest_preview.py` and add offline fixtures for selection, dates and evidence links. Use a stable source key, an explicit event label, a path under that tool and an HTTPS publisher URL. Keep tunable comparisons in `data/latest-settings.json`. Check a fresh run against the source and update the table above.
