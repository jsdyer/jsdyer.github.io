# The Feed

[The Feed](https://coolcode.ca/feed/) is a browse page in the homepage repository. Data Drawer owns its archive, charts and chart-only scroll. The homepage gives each a separate section. The alternate spelling /feeed/ forwards to /feed/ and keeps shared selections with JavaScript enabled. Only /feed/ appears in search, counts and the sitemap. No extra account, API key, scheduled job, Worker code or VPS configuration is needed.

## What appears

* Every catalogue entry gets a tool card, including projects that require installation. Add worked destinations in the tool's existing use_cases. The card links to code, source notes where available and recorded changes. The changes date describes code.
* Site news combines releases and Field Notes. Latest in the data uses dated observations and their source links. Neither the shuffle nor a rebuild changes those dates.
* The visual gallery supplies reviewed previews, captions and credits. Each links to its original view. Cabinet exhibits link to the full experiences. The lake and broadband controls reuse their published arrays and source links.
* Facts use the same questions, options, evidence links and answers as the facts library.
* The NASA panel uses the homepage's dated APOD selection. Only credited stills from the existing selection can display inline. Videos open at NASA. Keep the creator credit, APOD name and dated link together. Never substitute a different image.
* Science Arcade illustrations link to the original demonstrations and retain their evidence labels. The clocks preview computes elapsed time for constant relative speed, with the assumptions and reference on the card.
* The browser reads the current Data Drawer chart index from the same site. Only explicitly reviewed public-source groups qualify. One chart file supplies each visible graph, with the date, units, publisher and original tool link. The optional Data Drawer module adds its own checks, dated links and matching images or tables. Those extra views live in The Feed. From a Data Drawer chart, expand the details for a link to the matching view at the selected date. A temporary outage leaves the rest of the feed usable. The homepage build needs no live imports.

## Expand or customize

Edit the normal catalogue, gallery, latest, news, Cabinet or facts inputs and run the ordinary homepage build. Existing publication workflows pick up their own changes. For a new Science Arcade experiment, add its published slug, question and evidence label to data/feed-experiments.json. Check /sciencearcade/SLUG/ and /sciencearcade/pictures/SLUG.svg. This small selection is reviewed manually when the experiments change. Add optional inline demonstrations to assets/feed/cards.mjs with their source, limits and an ordinary link. For an additional content kind, supply stable IDs in scripts/site_feed.py, register the label and turns in assets/feed/mix.mjs and exercise the new kind in the tests. Keep private pages, drafts, raw user input and credentials out of the public JSON.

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
