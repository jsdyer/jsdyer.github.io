# [Old Web Explorer](https://coolcode.ca/topics/what-happened-to-old-websites/)

This is the interactive version of CoolCode’s old-web guide. It keeps the original URL, page registration, structured questions, illustrated anchors and links to each participating project. The explorer has no separate account, backend or visitor database. The field guide also works with JavaScript off.

## Try it

- [An Evening Online](https://coolcode.ca/topics/what-happened-to-old-websites/#evening=1999) puts you at a Canadian keyboard at 7 pm. [Sources, design and maintenance](old-web-evening.md).

- [Canada by Year](https://coolcode.ca/topics/what-happened-to-old-websites/#canada=2002) pairs dated Canadian accounts with series, local directories and hands-on comparisons. [Sources and maintenance](old-web-canada.md).

- [GeoCities](https://coolcode.ca/topics/what-happened-to-old-websites/#q=GeoCities) brings together an acquisition record, a service closure outside Japan and a directory of neighbourhoods. Select **Earliest first** to put the dated records in order.
- [Winamp](https://coolcode.ca/topics/what-happened-to-old-websites/#q=Winamp) connects Nullsoft’s acquisition, Tucows packages and days in the Winamp archive. Clip two results, run another search and save the combined CSV. Clippings are in memory only. A shared search contains the filters but never the clippings.
- [1999](https://coolcode.ca/topics/what-happened-to-old-websites/#year=1999) returns records with that year. Changing the year can reveal a different Usenet directory observation of the same group. Clear the year to include undated references.

## What search means

All words must occur in the indexed fields of the same entry, in any order. Accents, case and emoji presentation selectors are ignored. Partial text can match inside a longer word. A four-digit search with no filters selects a year. Search totals count hits, including distinct observations about the same subject. They cannot measure popularity, people, total software releases or the size of the historical internet.

Best from each interleaves the highest-ranked available entry of each matching collection before showing the second entries. Exact names, reviewed examples and standout observations can rank higher. Earliest and latest retain the date precision of each source and put undated records last. Each collection returns at most 120 rows in the chosen order while counting every match. Narrow the words, collection or year to see more. The **Show** menu filters the current results. **Copy link** turns the selected view into a reproducible collection search.

Links go to the source view in each project or a public archive. No historical programs, untrusted scripts, images or music files are served by the explorer. A community title or an outside site can still contain mature material. The search worker reads fixed same-site JSON URLs only. Visitor terms live in the URL fragment and stay out of the worker’s fetch requests. A failed file marks its collection unavailable, leaving other results usable. Retry will fetch failed files again.

## Coverage

See **Collections & sources** in the explorer for the individual date definitions. The 15 connected projects maintain their own imports and source notes. Searches cover selected fields, rather than every datum in every project. In particular:

- Directory Days exposes grouped branches, example hosts and Canadian places from March 2015. Use its hostname lookup for the much larger domain index.
- Skin Parade groups general Winamp and date searches by archive publication day. Specific title words search individual titles. Follow a result to the dated mix. A publication date does not establish the year of creation.
- Shareware Shelf uses the December 24, 2026 item dates and package file list. Timing is ceiling of bytes × 8 ÷ (53,200 × 0.9), in seconds. A package can differ from the version described by an item date.
- Plugin Era searches Flashpoint aggregates by release year, primary platform and publisher bucket. Generic platform queries combine publishers. Unknown years are excluded. BBS Atlas counts ordinary directory entries. A zero is not presented as an observed listing.
- A snapshot, survey year, quota announcement, company reporting year, revocation report and shutdown notice each describe their own event. Follow the project link for its definitions and primary sources.

The five additional references share the same search interface. See [the snapshot notes](old-web-reference.md) for Modland, OoCities and Unicode sources and regeneration. The byte comparison uses the browser’s [WHATWG text decoders](https://encoding.spec.whatwg.org/) for 13 single-byte encodings. Search for a hex byte such as 0x80 or a character. Control bytes below 32 and DEL are excluded. No introduction year is inferred for formats, neighbourhoods, codes or emoji.

## Maintain and publish

The guide lives in `templates/old-web.html` and `data/topics.json`. `scripts/build.py` supplies catalogue names from the guide’s participating tools. The search groups, example links and limits are in `assets/old-web/config.mjs`. Each source in the modules registered by `engine.mjs` defines a list of fixed files, a coverage statement and a function that emits a dated or undated record with a working destination. For another connected project add a question to the guide, add its key to the configuration and register its reader. Check the original project's URL handling and add a fixture in `tests/old-web-*.test.mjs`. Update the finder examples in `scripts/tool_finder.py` where useful. Existing project IDs, schedules, probes and watchdog access do not change for this guide.

For ANSI art, save the [16colo.rs](https://16colo.rs/api.php) year counts at `https://api.16colo.rs/v0/year` as `INPUT/packs`. For each listed year save the JSON pages of `https://api.16colo.rs/v1/year/YEAR?page=PAGE` as `INPUT/ansi_years/YEAR-PAGE.json`. Start at 1 and stop at the reported page count. Use the paginated v1 results because the older year-detail endpoint can omit entries. The checked December 25, 2026 snapshot contains 5,495 pack-year pairs. A name can occur in more than one year. Only metadata and gallery links are included.

Run `python3 scripts/old_web/prepare_ansi.py INPUT assets/old-web/data/ansi.json YYYY-MM-DD` with the review date. A mismatch stops conversion. Review the result and update the date on the page when changing the snapshot.

Before publishing run the following from the catalogue root.

```sh
python3 scripts/check_integration.py --deployment
python3 scripts/sync_readme.py --check
python3 -m unittest discover -s tests
python3 scripts/build.py
python3 scripts/check_integration.py --built --deployment
node --test tests/*.test.mjs services/provider-apis/*.test.mjs
python3 tests/old-web-browser.py
```

The optional browser smoke test needs Playwright with Chromium and the public project indexes. It serves the new guide and archive assets locally. For an offline pass set OLD_WEB_INDEX_DIR to a mirror of the public indexes, with paths such as brandtrail/data/events.json. Push reviewed sources to main and verify the Pages workflow, the guide, its examples and the finder on desktop and mobile. Never publish the staging directory or source downloads.

## Measuring the three experiences

[Data Drawer → Old Web](https://coolcode.ca/admin/#dd-old-web) is available only to the signed-in site owner. Choose 7, 30, 90 or 365 UTC days, including the partial current day. Select an experience to narrow both rankings. The first day of collection is December 26, 2026. Earlier page loads contain no recoverable choices.

A passive visit to the guide adds no experience use. Searching, opening a collection or using the field guide can register an Explorer use. Canada by Year and An Evening Online register on opening a valid edition. A direct link to a named year or city registers its explicit choices. The counter ignores passive reloads, suggested cities, automatic playback, area codes and place-filter typing. If the visitor connects to a filtered result, only its public city ID is eligible. The structured year range is 1948–2026, with evenings starting in 1984. The browser waits for a selection to settle for 450 ms.

One document can register each experience once, each year once per experience and each city once per experience. A visitor who opens Halifax in 1999, tries Toronto, returns to Halifax, then changes to 2000 in the same evening view contributes one activity use, one selection for each of the two cities and one for each of the two years. The existing pageview counter still receives one load. Comparing two experiences can count the same year in both. The rankings measure choices. They cannot identify people, reconstruct sessions or determine the most popular year in a specific city.

[Collector setup and verification](../services/cloudflare-visitor/README.md#old-web-choices) covers the isolated totals and the admin API. When the selectable places change, regenerate the name dictionary and Worker, then verify both before release.

```sh
node scripts/old_web/choice-cities.mjs
python scripts/sync_operations.py
node scripts/old_web/choice-cities.mjs --check
node --test tests/old-web-choices.test.mjs tests/cloudflare-old-web.test.mjs tests/drawer-old-web.test.mjs
python scripts/build.py
python tests/old-web-choices-browser.py
python tests/old-web-counter-browser.py
python tests/drawer-old-web-browser.py
```
