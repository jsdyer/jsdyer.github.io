# Crawl study

The first comparison uses the existing Flight Weather airport directory and its sitemap. The remaining five use a bounded set of HTTP lessons built by `scripts/crawl_study.py`. The study lives at [coolcode.ca/crawl-study/](https://coolcode.ca/crawl-study/). Robot Watch and Observatory present delayed results. This directory has no per-request Worker, page counter, prefetch or tracking script. It loads the ordinary site search. Proxied requests can still appear in Cloudflare statistics.

## What is held constant

Each group has 24 public records numbered 01 through 24. The same ordinal refers to the same status, from 200 through 504. These are reference cards, so the code on a card is an example. The server serves them as ordinary files. No simulated errors, generated query strings or additional paths are needed.

- Discovery compares `links` (HTML link only), `map` (only in `sitemap-pages.xml`) and `both`. The three decks use a definition, an example or a field note on the same topic. Only the two sitemap sets and the directory are offered for indexing. Search the pages sitemap for `crawl-study/map` to consult the examples. Do not add direct links to those records.
- The `forward` and `reverse` quizzes have opposite link order in the HTML. There are no next-card links.
- The `stable` and `changing` cards use corresponding hours on Monday to illustrate the HTTP Date header and Unix time. Card 01 is 00:00 UTC. Card 24 is 23:00 UTC. The fixed Monday is 2026-12-14. The other Monday is the start of the UTC week at build time. The first normal site build in a new week updates that deck. A late or skipped build delays the new edition. Read `/crawl-study/edition.json` to find the actual published dates, version and recordsPerGroup. A date is the example day, not the exact deployment time. Cache validators can change even on identical files when GitHub Pages redeploys.
- The `html` and `json` groups have the same facts and sources in two formats.
- The `allowed` and `excluded` groups are equally public. The only new robots exclusion is `/crawl-study/excluded/`. The more specific rule is a request to crawlers. It offers no confidentiality or enforcement. See [RFC 9309](https://www.rfc-editor.org/rfc/rfc9309.html).

For all side-by-side pairs, the first link alternates with each row. A shared address, guessed URL, older crawl, cache, sampling, deduplication or queue order can alter the results. A request alone cannot identify a discovery route or prove a rule was ignored deliberately. The public names are visitor-supplied signals. Verify a crawler independently before attributing requests.

## Build and publish

1. Keep v1 assignments and URL shapes stable. The tuples in `CARDS` supply the wording and individual standards references. Check edits against the [IANA status registry](https://www.iana.org/assignments/http-status-codes/). Record any change to the experiment design as a new version in the collector and readers as well. Preserve prior observations.
2. Run `python3 scripts/check_integration.py`, `python3 -m unittest discover -s tests -p 'test_crawl_study.py'`, `python3 -m unittest discover -s tests -p 'test_search_files.py'`, `python3 scripts/build.py` and `python3 scripts/check_integration.py --built --deployment`. Preview with `python3 -m http.server 8000 --directory dist`. The shared search bar runs on the production host.
3. Publish the source through the regular hub Pages workflow. No separate job or DNS change is needed. The robots rule is emitted even when the directory is absent, so it can ship in an earlier build if needed.
4. Before announcing the directory, verify the proxied `/robots.txt` contains the scoped exclusion, `/crawl-study/edition.json` matches the deployed edition, the first page renders and the pages sitemap contains exactly 49 study locations. Do not poll the individual record URLs. Allow for launch-day partial coverage and cached robots rules when interpreting the first results.
