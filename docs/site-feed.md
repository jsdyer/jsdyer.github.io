# The Feed

[The Feed](https://coolcode.ca/feed/) is an experiment in exploring the whole site one discovery at a time. Build from the original record outward. Publish the useful tool, question, experiment or visualization first. Keep its own address and direct browsing route. The Feed draws from those collections so a visitor can stop at a card, check the evidence or go deeper. Lead with something a reader can see, try or answer. Preserve units, dates, credits, uncertainty and distinctions between observations, estimates and models. Avoid teasers that withhold the finding.

Data Drawer is a home for miscellaneous series. A collection can eventually grow into a separate tool. Keep its old chart links working if that happens. Data Drawer owns its archive, charts and chart-only scroll. The homepage gives each a separate section. The alternate spelling /feeed/ forwards to /feed/ and keeps shared selections with JavaScript enabled. Only /feed/ appears in search, counts and the sitemap. No extra account, API key, scheduled job, Worker code or VPS configuration is needed.

## What appears

* Every catalogue entry gets a tool card, including projects that require installation. Add worked destinations in the tool's existing use_cases. The card links to code, source notes where available and recorded changes. The changes date describes code.
* Site news combines releases and Field Notes. Latest in the data uses dated observations and their source links. Neither the shuffle nor a rebuild changes those dates.
* The visual gallery supplies reviewed previews, captions and credits. Each links to its original view. Cabinet exhibits link to the full experiences. The lake and broadband controls reuse their published arrays and source links.
* Facts use the same questions, options, evidence links and answers as the facts library. Opening the evidence loads the figures, method and input link for that edition. The filename includes a digest of those details. If that copy becomes unavailable, the full facts page remains linked.
* A tool or gallery card can link to a separate worked question from the same project when one qualifies for the public filter. The question supplies evidence for its own answer. The project retains its own sources and credits.
* The NASA panel uses the homepage's dated APOD selection. Only credited stills from the existing selection can display inline. Videos open at NASA. Keep the creator credit, APOD name and dated link together. Never substitute a different image.
* Science Arcade illustrations link to the original demonstrations and retain their evidence labels. The clocks preview computes elapsed time for constant relative speed, with the assumptions and reference on the card.
* The browser reads the current Data Drawer chart index from the same site. The general mix accepts reviewed public groups and explicitly reviewed independent groups. Data Drawer matches each group ID and publisher URL against separate lists. Only the public list qualifies for Public sources only. The survey clock, solar comparison, ground movement, elevation profiles and telescope weeks load an archived edition by hash. Both sites use the same controls. An archive capture date is separate from the period being illustrated. One chart file supplies each visible graph, with the date, units, publisher and original tool link. The optional Data Drawer module adds its own checks, dated links and matching images or tables. Those extra views live in The Feed. From a Data Drawer chart, expand the details for a link to the matching view at the selected date. A temporary outage leaves the rest of the feed usable. The homepage build needs no live imports.

## Which cards come from public sources?

The full mix includes site news, independent projects and models. [Public sources only](https://coolcode.ca/feed/?sources=public) narrows it to the reviewed Data Drawer groups, NASA entries and qualifying questions and observations. A public institution supplies the underlying material. CoolCode may compute a result, process an image or write a question. Some links lead to a series, archive or publisher landing page. Use the date, table, saved input and method to identify a particular result. Sources can be wrong or revised.

For questions and observations review both the publisher label and the exact HTTPS host in data/feed-public-publishers.json. Check the material and any intermediary before adding a pair. Leave uncertain or mixed publishers in the general collection. This is a selection rule. It cannot independently verify every claim or guarantee that an external link still works. Never infer eligibility from a domain suffix or the existence of a GitHub link.

## How new material arrives

* Register each published project in the catalogue as usual. A repository alone stays outside the mix. Every site build collects the catalogue, published facts, visual gallery, news, observations, Cabinet and astronomy selection. Add a worked example in its own collection for anything that deserves more than a project preview. Editorial decisions, reuse checks and new kinds of cards still need people.
* Data Drawer runs its own due checks and publishes its own chart index. The Feed reads it when opened. New eligible charts and updates can appear without waiting for another homepage deployment. Keep the Data Drawer scroll focused on its own series.
* Science Arcade builds /sciencearcade/feed.json from the same models and reading links as the demos. The existing catalogue Action checks four times a day. It runs python scripts/sync_feed.py, checks the published format and sitemap, saves changes to data/feed-experiments.json and requests a Pages build when the catalogue changes. The homepage can build offline. A failed import leaves the previous copy in place and fails the refresh visibly. For a deliberate removal, preserve old links and review the saved list before syncing again. Check /sciencearcade/SLUG/ and /sciencearcade/pictures/SLUG.svg on release.
* A build or shuffle alone says nothing about when a source changed. Use the observation or edition date on the card. Keep earlier captures and disclose incomplete checks.

## Expand or customize

Add optional inline demonstrations to assets/feed/cards.mjs with their source, limits and an ordinary link. For an additional content kind, supply stable IDs in scripts/site_feed.py, register the label and turns in assets/feed/mix.mjs and exercise the new kind in the tests. Keep private pages, drafts, raw user input and credentials out of the public JSON.

The first round varies kinds. Later rounds use the turns list and rotate subjects within collections. Smaller groups can reappear after other cards have passed. Narrow selections end with a shuffle button. The page loads nearby previews and releases distant ones. Change pageSize and the observation margins in assets/feed/page.mjs to tune that behaviour. Pause makes loading manual. Saves contain only item IDs in this browser under coolcode:feed:saved. The tab history retains the order and nearby selections for Back. Sharing a card carries the selected date or slider step where supported. Answers stay out of shared links. The site counts the page using its usual public page ID. NASA serves its images directly with referrers disabled.

## Check and publish

Run these commands at the repository root with the usual browser test dependencies installed.

```sh
python scripts/sync_readme.py
python scripts/check_integration.py --deployment
python -m unittest discover -s tests -v
node --test tests/*.test.mjs
python scripts/build.py
python scripts/check_integration.py --built --deployment
python tests/browser_smoke.py
python -m http.server 8000 --directory dist
```

Preview /feed/ at phone and desktop widths. The browser tests substitute project assets where the local server has no sibling project. Commit the reviewed sources on main using the documented noreply identities. Pages builds the catalogue, feed, site search and sitemap together. The public page registry updates through the existing Worker cache. Verify the homepage link, /feed/?item=science-clocks, /feed/?item=chart-radar, source links, Back and the filters on the live domain. Run python scripts/check_live_registry.py once the page registry refreshes.

### Looking inside a chart

Data Drawer owns the date controls and the calculations for Moon size, Ontario births and marriages, Seattle bridge hours and US banknotes. The Feed loads the same chart file and renderer. Moving a date updates the comparison and its source together. To add another interactive breakdown, keep the values on the original dated edition and test the same date in both places. A chart can appear as soon as Data Drawer publishes it. Reviewed quiz answers use a fixed edition so they stay reproducible when the chart changes. See the Inside the charts instructions in `facts/README.md`.

## Card counts and page visits

The menu counts cards matching the search and public-source switch before any further breakdown. Select a kind, then open the breakdown above the first card. Tools use catalogue subjects. Data Drawer supports exact publisher labels, source websites, collection names, time scales and the World Tour selection. A publisher can label different datasets separately. Website groups combine records sharing a host. Other kinds offer their own subjects, dates, media or evidence labels. Bars show each group's share under the other active filters. Select another value to replace one filter, or combine different fields. The URL preserves selections. Switching kinds clears that kind's breakdown. Sharing an individual card keeps its own clean link.

For another grouping, define its value and label in assets/feed/breakdown.mjs and include its key in byKind. Keep each card in one group per field. Counts update from the current records and the separately loaded Data Drawer index. Run node --test tests/site_feed.test.mjs, python scripts/build.py and python tests/browser_smoke.py before publishing main.

Admin statistics list reported Feed page loads in Site pages. The summary includes The Feed even for zero recorded views. The tool subject selector totals tool pageviews using current catalogue categories. The private counts cannot identify a chart someone scrolled past or the source they selected. No extra request is made when filtering.
