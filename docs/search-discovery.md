# Search discovery and Field Notes

Keep search metadata in the app's own static build. This must not add a network
requirement to the hub build or require a new service.

- Use a concise descriptive task in the page title and one ` · CoolCode` suffix.
  Keep the creative app name visible. Match the actual geography, data coverage and
  task; historical passenger-load data must not be advertised as live crowding.
- The browser-tool starter supports `init.py --search-title`. Its build emits
  `WebApplication` (a SoftwareApplication subtype), a free CAD offer, social metadata
  and the canonical URL for initialized CoolCode tools. Review the category. Do not
  fabricate reviews/ratings to qualify for a Google rich result.
- Add Dataset JSON-LD only to a page that actually describes an accessible dataset.
  Include its source, licence, coverage and real downloads, and expose matching
  information as static page text. Counts and dates must come from the same snapshot
  as the app. Preserve existing Dataset markup rather than duplicating it.
- A source edition, successful retrieval and page build are separate dates.
  Salmon Lines uses the DFO edition for `dateModified`; ATIP uses `dateCreated` for
  preparation of its transformed snapshot and omits an unknown upstream modification
  date. Never advance a source date just because the page was redeployed.
- Register useful dataset landing sections in the existing `data/tools.json`
  `dataset` field. Multi-file/upstream downloads can omit `file` and `format`, so the
  directory points to their explanatory download section. Never label a provenance
  manifest as the complete dataset.
- Give Field Notes useful, reproducible subjects: the question, exact steps, evidence,
  interpretation and limitations. Add a new note when there is something worth
  showing; no publishing quota or date-only refresh. A handful of substantial guides
  is more useful than splitting every short example into a thin page.
- A note belongs at `field-notes/<slug>/index.html` with a canonical URL, descriptive
  title, publication date and links to the tool and original evidence. Link back from
  the tool, update the notes index/RSS and homepage feature, and preserve old URLs.
  `scripts/build.py` discovers note routes for the sitemap automatically.
- To update a developing note such as [the NEXCOL breach timeline](../field-notes/canada-federal-cyberattack-nexcol/index.html),
  add the dated change and its source to the existing article. After a substantive
  edit, align its visible verification time, JSON-LD `dateModified` and Open Graph
  `article:modified_time`. The build copies the declared modification time into
  `sitemap-pages.xml`. Keep the original publication time and RSS GUID. The top
  homepage link and Field Notes feature can rotate when a newer story takes their place.
- Keep old examples' original dates. If adding navigation to them, do not imply the
  underlying data was re-researched. The 35-example guide has stable example anchors.

Validate the app build/tests, parse its emitted JSON-LD, and compare the dates,
counts, canonical URL and downloads against the built inputs. Run the hub's normal
integration checks/tests/build and verify live HTML and sitemap after deployment.
Changes to search copy do not alter app IDs, workflow cadence or watchdog probes;
no Worker redeployment is needed when its source and accepted IDs are unchanged.

Google's documentation: [titles](https://developers.google.com/search/docs/appearance/title-link),
[software apps](https://developers.google.com/search/docs/appearance/structured-data/software-app),
[datasets](https://developers.google.com/search/docs/appearance/structured-data/dataset).
Dataset markup assists Dataset Search; structured data is not a ranking guarantee.

## Ask the Record

Maintain the public question guide in `ask/index.html`. Give each question a stable section ID so a tool can link directly to its answer. Link to the saved result and primary source, name the reporting period or measurement, and explain one limit that changes how a visitor should read it. When a question needs a calculation or a comparison across editions, link to a Field Note with the steps. The site build includes the guide in the page sitemap.

## Common tasks and configured examples

The V2 homepage keeps its four opening cards. Readers can append another 12,
switch to a compact A–Z list of every match, or jump straight to
[Browse the full collection](https://coolcode.ca/#browse-all). That section
uses native HTML disclosure controls. Every link is in the original response
even with the sections closed and scripting disabled. The separate installation
list covers install-only projects and optional companions.

Edit tool names and task labels in `data/tools.json`, subject names in
`data/categories.json`, activities in `data/experiences.json` and topic guides
in `data/topics.json`. The build generates the grouped links and counts.
For the small editorial selection of examples, edit `STARTING_POINTS` in
`scripts/home_preview.py`. Each pair is the tool ID and an existing use-case
path. Titles and destinations come from the catalogue. Retiring a case removes
its link on the next build. The selection uses no private visitor data.

The homepage wordmark remains the page heading when the featured question
changes. A bookmarked visual keeps its own heading, links back to the main
index and stays out of the sitemap.

Run `python3 scripts/check_integration.py`, `python3 -m unittest discover -s tests -v`,
`python3 scripts/build.py` and `python3 scripts/check_integration.py --built`.
Use `python3 -m http.server 8000 --directory dist` to check the mobile view
both with and without JavaScript. Push to main for the Pages build, then
verify the initial HTML at `https://coolcode.ca/` and check `/v1/`. No separate
refresh job is needed. Compare the same pages and queries in Search Console over
complete weeks after Google recrawls the homepage. Track impressions, clicks
and position separately.

Use the hub's optional `task_label` to give a card a descriptive link while keeping its app name searchable. Add a `use_cases` array to a public browser tool's hub record after checking the deployed pages. Each item has a human-readable `title` and a relative `path` ending in a slash or `.html`. For example, a path of `usd-to-cad/` on FX Receipt points to `/fxreceipt/usd-to-cad/`. Use an ordinary HTML page with a self-referencing canonical, an example/result in the initial HTML and the calculator or lookup already configured. Keep personal searches and saved reports out of the list.

The builder adds those URLs to the tool's catalogue card, its applicable topic guides and the public sitemap. The link audit checks them alongside tool roots. Edit `data/topics.json` for the curated task guides. Independent app repos own the working examples and their metadata. Test the generated links and the deployed page before adding a preset.

Maintain the [visual gallery](visual-gallery.md) in `data/visual-gallery.json`. The build generates its links, structured list and image sitemap entries together. The topic directory includes the gallery and every guide in `data/topics.json`.

A topic task can also link to a worked Field Note using `field_note` with a `slug` and descriptive `label`. The build checks that the article exists. Link the article to the particular record or prefilled calculator that reproduces its example.

## Topic lists and sharing previews

The topic directory and regular guides use the visible headings and links for their
structured lists. A guide's breadcrumb ends at its canonical page. An individual
task link can still take a reader to a selected example or a specific record.

After a fresh `python3 scripts/build.py`, the Pages job runs
`python3 scripts/render_postcard_previews.py` with its existing Chromium install.
This step also adds 1200 × 630 share cards to public facts, questions, quizzes,
topic guides, connections and The Feed. The renderer reads the built page inventory
and skips custom artwork. For guides, check the first linked example as well as
the title. For questions, check that the card leaves the answer for the reader.
These images have content-based filenames under `dist/assets/guide-previews/`.
Keep them out of source control.

## Review production search metadata

The [November 30 popular-tool review](audits/popular-tools-2026-11-30.md) covers 32 public tool homepages, their existing examples and the new saved-result pages.

The [November 28 first-visit review](audits/first-use-2026-11-28.md) screens 298 tool roots and records five completed first-visit upgrades with nine worked examples.

The [November 28 production review](audits/search-discovery-2026-11-28.md) covers the current root metadata, sampled result sitemaps and the next group of result collections.

The [November 26, 2026 production baseline](audits/search-inventory-2026-11-26.md) records the catalogue revision, observation window and page-by-page results. Run `python3 scripts/audit_search.py` for the initial HTML of public browser tools on coolcode.ca. For a small sample, use `python3 scripts/audit_search.py --tool fxreceipt --tool dnslens --candidate-budget 4`. The JSON report records the observation time, HTTP status, titles, descriptions, canonical targets, headings and indexing directives. It also identifies titles and headings that match the tool ID or recorded brand. A separate review flag identifies an exact match with the legacy catalogue title when a different task label or brand label is recorded. A short existing name can still be a good task label. Search Console and Bing Webmaster Tools provide separate evidence about indexing and traffic.

The manual **Catalogue · Link audit** workflow can save this report as the **catalogue-search-inventory** artifact by selecting the **search_inventory** input. The regular link audit covers registered preset canonicals. The search inventory checks up to 32 additional native HTML links discovered directly on tool homepages. Eligible pages have a title, H1 and self-canonical URL. Review their working inputs, example and usefulness before registering them. Results apply to the fetched initial HTML and up to 384 KiB per page. Dynamic pages can expose additional material after JavaScript executes.

The inventory reads the public catalogue and robots.txt, requests only the CoolCode origin, and skips redirects, query inputs, install repositories, private tools and known data/report paths. Blocked, missing and unreadable responses are reported as unknown. Origin rate limiting stops further requests. All results are advisory and the report runs independently of publication, source downloads and the watchdog.

## Publishing result collections

The root sitemap is an index. The hub generates `/sitemap-pages.xml` for the catalogue, guides and individually registered presets. Independently refreshed tools can publish their own `/<tool>/sitemap.xml`. Generate that file from the HTML pages successfully written by the same offline build. The results, their observation dates and any coverage caveats should be readable with JavaScript disabled. Link each result back to its configured explorer and the original source. A collection directory must link to every included result.

After verifying a collection on the public site, register its directory in that tool’s catalogue record, for example `"result_directory": {"path": "places/", "title": "Parks Canada attendance by park and historic site"}`. The hub adds the directory to the tool card and the public results directory and includes the project sitemap in the root index. New records enter search discovery on the next successful project deployment without any hub edits. Keep query permutations, missing records and personal selections outside the sitemap.

A project with standalone guides or sections can use `"project_sitemap": true` after its deployed sitemap and canonical pages have been verified. This includes its sitemap in the hub index without requiring a separate directory. Register the most useful examples in `use_cases` for the homepage.

When the directory links to results in sibling folders, list those folders in its `additional_paths` array, for example `["places/", "investigations/"]`. Each path is a single folder under the same project. The link audit checks the directory and samples pages from each populated folder.

## Alternate spellings and topic links

GitHub Pages serves `/rackrecipes/` as a minimal, immediate HTML redirect
to `/rack-recipes/`. Keep the canonical and fallback link aligned with the
catalogue URL. Only the destination belongs in the sitemap. The browser check
follows the redirect with JavaScript disabled. This static redirect does not
change the HTTP status to 301.

Maintain the coastal guide and other task links in `data/topics.json`.
Use a named record when the question concerns one observation or place.
Check external project destinations after a build because the hub only
validates the local catalogue, path format and Field Note references.

## Exploring results

The homepage links to the public record picker. The former
homepage fraud comparison is retired. The full FraudPulse tool remains
in the catalogue and the results directory links to its loss comparison.

The picker at /results/#discover draws from the existing crawlable example
links and comparison questions. It rotates through matching tools and
does not repeat a link until the selection is exhausted. Add maintained
examples to the catalogue or follow connections/README.md. Test a keyword,
an empty result and reset at phone width. The normal Pages build publishes
the picker, including static links for visitors without JavaScript.

## Auditing child sitemaps

The weekly catalogue link audit runs `python3 scripts/audit_links.py` independently of the offline build. Its `link-audit.json` report includes a result for each registered child sitemap. Open a failed map’s samples to identify redirects, missing pages or mismatched canonical links.

GitHub source links share a limit of four request starts per second. A 429 pauses those checks until the requested retry time, with a one-minute default. The audit retries each link at most once and allows two minutes of shared pauses. A longer wait leaves affected links visibly deferred in the report. Public tool and canonical checks run independently of this limit.

For a project with `project_sitemap: true`, publish a standard XML URL set at the project’s `sitemap.xml`. Include its home, each registered example and any other public pages within that project. Use distinct absolute CoolCode URLs with directory paths or HTML filenames. The audit rejects redirected maps, files over 50 MiB and sets over 50,000 entries. It checks the home and the first and last child in URL order against their HTML canonical links. The catalogue also checks every registered example and reuses those results.

If all records share one directory page and open as interactive selections, set `single_page: true` inside `result_directory`. The audit requires the project home, that directory and any registered examples. It checks every canonical and flags unexpected pages. Remove the flag when separate record pages become available. For multiple collections such as Law Delta, register additional top-level directories in `additional_paths`.

Other projects with `result_directory` keep their separate rules for named records and additional directories. Their audit samples the declared scopes. Both checks cover selected HTML pages and cannot establish search engine indexing. Run `python3 -m unittest discover -s tests -p 'test_project_sitemaps.py'` for offline fixtures.

For a topic task that opens an interactive example, an optional `selection` appends the reviewed query or fragment to the tool or example URL. Verify the selected state in the browser. Keep the canonical page in the sitemap and leave the filter variants out.

## Public directory and paired examples

The HTML site map at /site-map/ keeps its own noindex setting and allows crawlers
to follow the public catalogue links. Edit the public directory in
templates/preview-map.html. The /v2/site-map/ bookmark forwards to it.
Keep the separate community and preview restrictions intact.

To add a worked pair to a standard topic, verify both public examples in a browser.
Use their existing entry in connections/handoffs.json or add one there. Set the
topic’s handoff in data/topics.json to that entry’s ID. Both tools must already
appear in the guide. The build emits both links in HTML alongside the question.
Use ordinary public paths and examples that work without personal data.

Run the integration check, unit tests, build and built integration check described
above. Publish on main through the catalogue Pages workflow. Verify the site map
and each changed topic with scripting disabled as well as on a narrow screen.
