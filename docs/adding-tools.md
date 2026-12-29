# Adding a tool

Apply the [public page search convention](shared-layout.md#search-on-public-pages) to generated subpages as well as the tool homepage.

Follow the mandatory [tool lifecycle checklist](tool-lifecycle.md) for additions, updates, renames and removals. Repository creation alone is not completion.

The catalogue is curated in `data/tools.json`. Category IDs, titles, icons and order
are in `data/categories.json`. Array order controls listing order within each category.
The [main homepage](homepage-preview.md#choose-the-opening-visual) uses the owner dashboard for its opening visual, shortcuts and featured tools.
The [original homepage](original-homepage.md) uses `data/featured.json` for its four cards.
Use four distinct browser tool IDs in each lineup. Fixed mode displays `a`. In `ab` mode each browser tab receives
one of the two lineups for its session. Set a fresh experiment ID when changing the lineups to keep results interpretable.

Check the [first screen on tools and records](shared-layout.md#first-screen-on-tools-and-records) before publishing.

## Design for a return visit

Choose a question someone can explore years from now. Lead with the comparison,
calculation or history. Date each observation or edition, link to the evidence
and keep examples reproducible with stable filters. Show changes in definitions,
gaps in coverage and differences in reporting periods beside the results.
Keep the source check date separate from the period the figures describe.
A scheduled refresh can add observations while the explanation stays useful.

## Give the tool its own look

Keep the home link, commitments, sources and controls easy to find. Let the main
activity shape the layout. A full-width nautical chart, a film shelf and a monthly
traffic report serve different purposes. Compare the first screen with related tools
in the visual gallery. If several start with the same cream panels or white dashboard,
try a stronger background, change the typography or put the working visual first.

The browser starter accepts `--theme clay`, `orchid`, `cobalt`, `lagoon` or `forest`
in its initialization command. These are optional starting points. Keep useful light
designs and respect existing contrast or night settings. Check real results at phone
and desktop widths, including empty states, charts, keyboard focus and native form
controls. Update any gallery preview that no longer resembles the tool.

### Make the tool recognizable in a tab

Give the tool a simple mark that reads at 16 pixels on both light and dark tab bars.
Use it in the working page and as its favicon. Simplify the small version if the
full mark loses detail. Include the icon in generated directories and individual
records so opening a deep link keeps the same identity. Keep CoolCode navigation
and attribution visible.

For builds that use the same project-relative icons throughout, run
`python3 scripts/audit_favicons.py ../my-tool/dist` from this repository. It checks
all generated HTML against the landing page and catches broken nested paths.
Also open a published record and check that the icon loads and remains legible.

For older projects that load the shared layout, `assets/tool-marks/<tool-id>.svg`
provides a fallback. Use a 64 × 64 viewBox and solid six-digit hex fills for the
first two shapes. The layout uses the background and contrasting foreground
for navigation. It adds a decorative mark on the landing page and a tab icon
on pages that load the script. A project-specific icon takes precedence.
When moving the design into a project, include static icons on all record pages
before retiring its shared mark.

## Choose a home

| Tool | Source location | Hosting value |
| --- | --- | --- |
| Small HTML/JS utility without a special build or refresh | Top-level directory here | `local` |
| Independent browser application or data explorer | Its own repository | `project` |
| Installation guide or other external destination | Explicit HTTPS link | `external` |

Tools with their own source imports, schedule checks or data transformations
belong in their own repository. Keep that work and its tests with the tool. The
homepage reads the tool’s published dates and counts.

Existing projects keep their locations. New substantial installable apps get their
own repository. Don't move a project just to reduce the repository count.

For a new standalone browser app, use
[coolcode-tool-template](https://github.com/jsdyer/coolcode-tool-template).
Select a unique lowercase repository name, implement and test the tool, enable
**Settings → Pages → Source → GitHub Actions**, and check its live destination.
Project repositories inherit the account site's domain: `coolcode.ca/<repo>/`.
Do not set `coolcode.ca` as the individual project's custom domain or copy the hub's CNAME.

## Register it

Append a record to the appropriate place in `data/tools.json`, for example:

```json
{
  "id": "my-tool",
  "title": "My Tool",
  "description": "Explain the task someone can accomplish.",
  "category": "security",
  "tags": ["headers", "http"],
  "icon": "scan-search",
  "url": "/my-tool/",
  "source": "https://github.com/jsdyer/my-tool",
  "hosting": "project",
  "access": "browser",
  "sync_manifest": true,
  "data_info": {
    "mode": "local",
    "detail": "The selected header file is processed in the browser."
  }
}
```

Use `sync_manifest` for a new standalone tool whose repository maintains a root
`tool.json`. The flag is optional and belongs in the hub record. The catalogue
ID, repository name and Pages route must share the same slug. Every six hours
the hub reads the project’s default branch and imports its title, description,
data-source sentence (`data_info.detail`) and scheduled check cadence. Omit
`cadence` in the project manifest when scheduled checks end. A failed import
keeps the previous card copy and flags that project for review.

Use an existing `data-icon` value
from `assets/coolcode.css`; new icons need a corresponding sprite/CSS update.
`source` links to the repository or directory containing the code; `url` is where
the catalogue sends the visitor. They are deliberately independent.

`access` describes what the visitor needs to do, independently of where code is
hosted. Set it explicitly to `browser` for an immediately usable web tool or `install`
for a project that must be installed. Do not use language names, "Local file", or
"Browser demo" as access labels. File selection does not mean installation.

An installable project also requires a `requirements` string, such as `Python 3 and
SQLite`; its `url` should open the installation guide. If a browser tool also has a
separate installable version, keep one record with `access: "browser"`, add an HTTPS
`install_url` and state the `requirements`. The build puts it in both sections with
the correct destination. Search counts it as one tool, even when both versions match.

Each entry describes its inputs in `data_info`. Choose `live` for on-demand
lookups, `local` for user inputs or calculations, `installed` for self-hosted
data, `reference` for authored or reviewed material, `snapshot` for imported
datasets, and `mixed` for tools combining methods. For dual-mode tools use
`install_detail` when the locally installed version uses different data.

For a snapshot, select dates from a small JSON file published with the tool.
Give each field its actual meaning, such as “Data retrieved”, “Source published”
or “Data through”. Record `cadence` only after checking the producer workflow.
A source can remain unchanged across several checks. For example:

```json
{
  "mode": "snapshot",
  "detail": "Annual observations from the publisher's register.",
  "cadence": "Weekly",
  "probes": [{
    "label": "Data retrieved",
    "url": "https://coolcode.ca/my-tool/data/status.json",
    "path": ["retrieved_at"],
    "count_at": {"path": ["records"], "unit": "records"}
  }]
}
```

The catalogue reads these public date fields every six hours via GitHub Actions.
`python3 scripts/refresh_dates.py` updates the cached values. The homepage
build itself works offline. A failed date check retains the last known value
and displays a notice. When a source explicitly serves a bundled fallback,
a `notice_if` rule can surface that condition. Each project owns its upstream
data acquisition. Menu entries for live queries and local files describe when
and where the query runs.

A project-hosted browser tool with a data snapshot can set `"data_date_badge": true`.
Serve `data-date.svg` alongside the app, with a visible retrieval date and an
accessible title generated from the snapshot metadata. The homepage and README
display this image. Add a probe for the same SVG URL with `"path": ["retrieved"]`
to include its date in the alternative text. Refreshing the tool updates the visible
badge independently of the catalogue. A JSON probe can report an integer count
or use `"measure": "length"` in `count_at` to count an array or keyed collection.
Use `"measure": "sum"` with a `field` to add validated nonnegative counts across
regional shards. An `end_path` pairs dates of the same precision into a coverage
range. A subdaily feed can set `"precision": "minute"` to display a timezone-aware
timestamp in UTC. With `"allow_unknown": true`, an explicit null source date
clears the previous edition's date. A failed network check preserves the prior value.

For `local`, create `<slug>/index.html` and its assets here and use `/<slug>/` as
the URL. The build includes this directory automatically. A directory cannot reuse
the route of a separately published project. For `external`, supply an HTTPS URL,
such as the installation guide for a command-line application.

```sh
python3 scripts/sync_guides.py --with-manifests --tool my-tool
python3 scripts/sync_readme.py
python3 -m unittest discover -s tests -v
python3 scripts/build.py
python3 -m http.server 8000 --directory dist
```

The scheduled importer uses `--batch-github` with GitHub CLI. It reads public
README and tool.json files in groups of 20 projects. It checks repository
identity, visibility, file type, size and completeness before applying the
same guide and manifest validation as a local import. Private or renamed
projects require review. Missing responses fall back to individual downloads.

Individual downloads start at most eight times per second, with a
shared two-minute pause budget. A GitHub HTTP 502, 503 or 504 triggers a
retry after five seconds and a final attempt after another 20 seconds. If GitHub
requests a longer wait than remains, the importer defers further downloads.
It keeps the saved copy for each failed or deferred item and reports the
affected IDs. The next scheduled refresh checks them again.

If main advances during a data refresh, the publisher can replay its generated
commit on top of the newer catalogue. It validates the directory and catalogue
again and allows up to three ordinary pushes. An overlapping edit stops the
publication. Review that edit and run Catalogue · Refresh data dates again
from current main. The refresh journal still records the observation.

Open `http://localhost:8000/`, search for the tool and check its category. External
project routes are deployed independently and will return 404 on this local server;
check those at `https://coolcode.ca/<repo>/`. The homepage contains the complete
catalogue even with JavaScript disabled.

Each tool's own README explains how to try it, where inputs come from, what the
results mean and when the source is refreshed, wherever those details apply.
When changing the tool, update the affected explanation there. The homepage
shows the task, one source sentence, and any applicable date and count.
The catalogue README also includes one practical note from the tool's own guide.
Wrap one or two plain-text sentences in these markers in that guide:

```markdown
<!-- coolcode:guide -->
A missing estimate leaves a gap in the chart. A reported zero stays visible in the CSV.
<!-- /coolcode:guide -->
```

After adding the catalogue record or adjusting a guide, run
`python3 scripts/sync_guides.py --with-manifests --tool my-tool`, then `python3 scripts/sync_readme.py`.
The first command fills the required cached `readme.note` from the tool's README.
Older guides use a short sentence prefix in `readme.lead`. Adding the markers
supersedes the prefix. The six-hour refresh re-reads guides, keeps the last good
note when a source is unavailable or ambiguous, and flags it for review.
Local guide changes are checked on pull requests. Builds use the cached notes offline.

`scripts/sync_readme.py` regenerates only its marked browser/install tables; keep
detailed usage instructions in each tool's own guide. Do not edit the generated
tables manually.

Commit the metadata, regenerated `README.md` and any actual source changes together;
never commit `dist/` or edit a generated homepage. PR checks run
`python3 scripts/sync_readme.py --check` and reject missing or stale README entries
before building the site. Only `main` publishes.
For an opted-in project, update the short listing copy in its own `tool.json` and
the practical note in its README. Edit the hub when registering or moving a tool,
changing its data mode, or changing a date or count probe. The hub manages the
destination, category, probe definitions and cached measurements.

## Shared conventions

See [Customize your CoolCode tools](customizing-tools.md) for current configuration
paths and refresh examples.

- Make collections expandable. Keep default entities, queries, sources and request
  limits in a small documented configuration file rather than scattered UI code.
  Accept custom visitor inputs wherever the upstream API supports them; presets
  are conveniences, not the only inputs the tool can process. Separate safety or
  provider limits from the number of starter examples, and explain those limits.
- Derive displayed counts, filters and validation from actual data. Validate item
  structure and unique identifiers without requiring a fixed list length. Test a
  configuration with one additional item, and preserve valid older captures even
  when their coverage differs from the current watchlist.
- Include an **Expand or customize** section in each README: exact config path,
  example entry, accepted fields, whether a normal push refreshes data, and the
  workflow/input or command needed to collect and publish the expanded coverage.
  Make the selected capture date visible; a code deployment and a data refresh
  are distinct operations when the tool uses retained snapshots.
- Keep asset URLs relative to the application directory.
- Link home to `https://coolcode.ca/` and document source/API attribution.
- Namespace storage as `coolcode:<tool-id>:<key>`; different paths share an origin.
- Explain which inputs stay local and which are sent to an API. Never embed secrets.
- Enable scheduled data refresh only when the app needs it. Check source structure
  and completeness before deploying; a failed refresh should leave the last good
  deployment available. Display the source date separately from the build date.
- GitHub can disable public-repository schedules after 60 days without activity.
  Check the weekly schedule guard’s allowlist and the [VPS watchdog target](../services/refresh-watchdog/README.md#check-a-missed-refresh). Verify that the GitHub App can reach the repository. Check both the run and the published retrieval date in [Tool outcomes](https://coolcode.ca/admin/#outcomes).

The catalogue build is offline. The separate link-audit workflow reports network
failures without blocking catalogue deployment. HTTP success alone does not verify
that an application or its data is correct.

## Enable usage counts and private issue reports

Use the catalogue ID as the first path segment for a browser tool (for example, `/nightfinder/`). The standalone template build adds the shared `/assets/tool-metrics.js` script and the `/report/?tool=ID` link. For a custom build, include the script once with `defer` and add the issue link to the published HTML. The counter reads the ID from the URL. Check the deployed page as well as its catalogue entry.

The same include supplies the [shared header, fact strip and footer](shared-layout.md). Check generated record pages too. The layout guide covers the interface-only include for pages without measurement.

The production `coolcode-visitor-api` Worker accepts the generated catalogue ID list. Run `scripts/sync_operations.py`, deploy `services/cloudflare-visitor/worker.js` using its documented content-only deployment, and verify `scripts/check_live_registry.py`. Do not edit a second array in the dashboard. The same IDs validate visits and private issues. Install-only listings can receive issues; external installation guides do not produce CoolCode pageviews.

For a participating tool, use the [pageview audit](site-administration.md#read-the-traffic-report) to check the event locally without adding test traffic. Its pageview payload should contain only the event type, tool ID and a reduced referring site or navigation category. The bridge supplies the source locally. Keep searches, paths, addresses, identifiers for individual visitors and tool inputs out of the payload. Check that Global Privacy Control and Do Not Track suppress counting. The Worker calculates short-lived per-tool IP estimates from aggregate counters. No extra browser code or storage is needed for estimates. See [what the site counts](https://coolcode.ca/about/#site-statistics).

For delivery evidence, check a normal `POST /event` response and look up the tool under [Stats & reports](https://coolcode.ca/admin/#statistics) after the UTC minute ends. Check recorded opens and estimate coverage separately. An uncovered view can still count toward opens.

## Verify the first visit

Open the public entry point in a clean browser. A visitor should be able to investigate an identifiable public record, request a real reading or supply their own supported input. Exercise that path before updating the listing. Give dated excerpts and reduced datasets an original source, coverage and units. Treat missing observations, empty results and failed requests as distinct states. Synthetic fixtures belong in tests. Where an optional tutorial is relevant, keep the primary workflow and catalogue description focused on the visitor’s actual task.

## Publish a downloadable dataset

For a tool with a downloadable original compilation, put the source, units, geographic and time coverage, update date and upstream reuse terms on its public page. Include static schema.org `Dataset` JSON-LD with its canonical URL, a meaningful name and description, creator, and a `DataDownload` with the actual file URL and format. Generate changing coverage and dates from the same snapshot. Multiple-source compilations should identify each publisher’s terms. Test the published landing page and download from a clean browser.

Register the download in the tool’s hub entry. For example, Metro Economy uses `"dataset": {"title":"Canadian metropolitan labour market estimates","file":"data/metro-economy.csv","format":"CSV"}`. The build links the tool and its download from [/datasets/](https://coolcode.ca/datasets/). Both the directory and the public tool pages appear in the [sitemap](https://coolcode.ca/sitemap.xml). Use [Google’s Rich Results Test](https://search.google.com/test/rich-results) and your domain’s Search Console URL Inspection to check individual pages. Crawling and inclusion are controlled by Google.

For an immutable, citable edition, follow the [Release Receipt example](https://github.com/jsdyer/releasereceipt). Commit the actual dataset, its licence and source information into the release tag, include a dataset-specific `.zenodo.json`, and check the release package. Link the owner’s GitHub account on [Zenodo](https://zenodo.org/account/settings/github/), enable that individual repo, then publish a versioned GitHub release containing the intended data. Verify the data, metadata and DOI on Zenodo before adding that DOI to the tool. Later editions should be releases of the same dataset so a reader can cite a specific version.

## Check for missing repositories

Run `python3 scripts/audit_repositories.py` to compare the complete public GitHub
repository inventory against catalogue source links. Review the report before
adding tools; a repository or a successful HTTP response alone is not proof of
a working application. See [Repository coverage audit](repository-audit.md) for
reviewed exclusions, report interpretation and offline inventory input.

The homepage search includes each tool ID as well as its title and tags, so both
`wordweave` and `Word Weave` find the same listing. Installation projects appear
under **Install yourself** or **All tools**.

For search titles, app/dataset JSON-LD and worked examples, follow
[Search discovery](search-discovery.md). A dataset with several files or an upstream
download may register a `dataset` entry containing `title` and `section` only;
the dataset directory then links to that page's source/download section. If a
single local download is provided, include both `file` and `format`.

### Direct links from catalogue search

The two homepage search fields reuse the visible tool and worked-example links.
For a useful landing page, add its stable relative path and a descriptive title
to the owning tool’s `use_cases` in `data/tools.json`. Check the page, canonical
URL, filters and source links before including it. The build adds the URL to the
page sitemap. Search matches words in titles and paths locally and shows up to
four direct links. The full tool list remains usable without JavaScript.

The About page lives in `about/index.html` and `assets/about.css`. Preserve its
section IDs when editing, especially the commitments, counting and diagnostics
links used across tools. FunApps links are ordinary outbound links. Keep game
assets and scripts on the destination site and verify any new game link there.

When moving a listed tool with a dataset, retain its dataset object and source
detail under its section ID in `data/merged-datasets.json`. Paths stay relative
to the moved page. The dataset directory uses the parent from the measurement
registry. A featured toolbar question may also target the section ID. Supply
the section label and keep its selection relative to the section.

### Product totals and optional traffic sections

The listed tool owns the total. Its existing counter covers the main section,
including every page without a more specific assignment. A page load sends
one approved ID, even when an old URL redirects to a nested page. An embedded
frame or an in-page tab change does not add a second pageview. The admin tool
rankings and Data Drawer group those counts when you read a report. Expand the
section count for the split or choose **Individual sections** to compare and
export the underlying counters. The Community Directory remains a site page
and Doctor Compass retains its separate tool counter.

A merged tool keeps its existing ID and its parent in `data/unlisted-tools.json`.
Do not register the same path a second time. To split an ordinary tool, add an
entry to `data/traffic-sections.json`. No repository or extra catalogue entry
is needed. This illustrative configuration would give one part of Border Pulse
a separate count.

```json
[
  {
    "parent": "borderpulse",
    "id": "border-daily",
    "title": "Daily crossings",
    "path": "crossings/daily/"
  }
]
```

Use a unique, stable lowercase ID and a relative directory ending in a slash.
The match covers that directory and its descendants. Overlaps, private tools,
install-only projects, and visitor-provided query strings are excluded. Keep the
standard shared include on the section pages. Do not send a second counter or
attach a visitor's URL. Leave the registry empty for ordinary single-section tools.

Run `python3 scripts/sync_operations.py`, build the site and run the integration
checks. For any new ID, publish the generated visitor Worker through the usual
deployment and receipt process before exposing the route. Confirm the deployed
allowlist with `python3 scripts/check_live_registry.py`. In a browser with a
mock counter bridge, check one main page, the section and a neighbouring path.
Confirm that tool and section views give the same total for each traffic filter.

Grouping does not rewrite history. A merged ID contributes its earlier counts
to the current product. A newly instrumented section can only be separated from
the day its own counter starts. Keep past IDs stable. Do not attribute old main
traffic to newly named sections. Saved comparisons require matching observation
windows. Distinct addresses, active dates and separate peak counts cannot be
added. A dash means the value is unavailable. Hourly peaks can be recomputed
when the full minute counts for each active section are present.
