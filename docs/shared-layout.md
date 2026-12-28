# Change the shared CoolCode header and footer

## First screen on tools and records

Design for a visitor arriving directly from a search result, a saved link or the
toolbar. Lead with one short question and a useful answer or a clearly labelled
control. Keep the input, action and first result together. Preserve each tool's
visual identity.

- A lookup starts with one field. Offer an example as a shortcut. Show a useful
  empty state with the relevant coverage limits and a way to clear the filters.
- A calculator asks for the minimum inputs required for an honest result. Start
  with labelled editable values when useful. Reuse the entered values if the
  visitor opens detailed options.
- A record shows the selected item, geography, date and answer before editorial
  material. Offer a local filter or a short route to another record. Keep links
  to evidence, the full tool, downloads and comparisons.
- Keep source dates, safety limits and input sharing warnings with the relevant
  action or answer. Use disclosures for secondary settings. Reveal active ones
  on a shared URL. Preserve query strings, hashes, keyboard navigation, retained
  data and analytics identities. An edit or filter change is not a pageview.
- Check a fresh visit at 320 and 390 pixels wide and on desktop with the shared
  toolbar loaded. Try a real query or edit, then a record URL, a saved selection
  and a keyboard-only return. At 390 × 844 the primary action or answer should
  fit without scrolling. Verify that a result is understandable without reading
  the guide. Never prefill personal data or presume a safety outcome.

## Search on public pages

Keep one shared directory control on every public page someone can open directly.
The compact toolbar links to CoolCode and the tool home. **All tools** expands
catalogue search, related tools and any activity or trail links. Focus moves to
the search field. Escape dismisses suggestions, then closes the panel and returns
to the button. The main catalogue keeps its own search field.
On the 404 page, keep the finder open where available so visitors can recover
from an outdated link. Do not autofocus it on arrival.

The default tool layout places shared examples, catalogue update notes and
discovery after the tool content. An optional empty element with
`data-coolcode-after-result` can receive these panels immediately after the
primary result. Existing `data-coolcode-header` slots still place the discovery
strip where the tool intended. Neither slot moves the directory control.
Keep ordinary navigation links usable without JavaScript.

The shared tool-metrics.js and tool-layout.js loaders already supply search.
A page counter alone does not. For a standalone template that needs only navigation,
include this once. It adds no visit counter.

```html
<script defer src="/assets/tool-finder.js" referrerpolicy="no-referrer"></script>
```

Leave redirects, private admin and reporting forms, embedded views, printouts and standalone exports
clear of the bar. Respect pages that promise isolation, including Notice Guide,
PwnCheck and Browser Receipt comparisons. Keep shared requests off those pages.
Use `data-no-coolcode-layout` on the body for intentional standalone exceptions.

The project starter checks generated output. Existing project repositories need
their own templates updated. Run `python scripts/audit_navigation.py ../project/dist`
on the build, using an exact exclusion such as `--exclude compare-receipts/index.html`
for an isolated page. Check a deep link on mobile for the home link, suggestions
and typed results. A content security policy can block an otherwise correct include.

## Shared header and footer settings

For a page with its own focused collection, put `data-no-coolcode-discovery`
on its main element. Data Drawer uses this on the chart wall. It keeps search,
notices, dates, announcements and footer navigation. On the plain public tool home
the shared strip still appears. This marker skips the extra example request,
guide links and footer cards, and keeps the strip off saved views and subpages.

Edit [data/tool-layout.json](../data/tool-layout.json) and publish the catalogue on
main. The Pages build updates every participating tool on its next uncached load.
You can change the fact label and link, button wording, injected commitments
notice and footer links there. Use paths on CoolCode beginning with a slash.

To post a temporary link above the fact, replace the null announcement with

```json
"announcement": {"label": "Browse the Canadian Data & Community Directory", "href": "/directory/"}
```

Set it back to null to remove it. Set showFacts to false to pause facts, use an
empty footer list to hide that navigation, or add a catalogue ID to excludeTools
to leave that tool's layout alone. Existing tool-specific headers, footers and
handwritten commitments remain under their own repositories' control.

## Give a tool a starting example

Put a concrete worked record first in the tool’s `use_cases` in `data/tools.json`.
Choose a title that tells someone what they will see. The build writes each tool’s
links to its own small `/assets/examples/TOOL.json`, appending its result directory
when present. On a plain tool landing page the shared notice shows a direct link
and cycles through additional choices. The request stays on CoolCode, omits
credentials and the referrer, and carries no visitor input. Deep links and record
pages keep their own context. Where a connection policy prevents the file from
loading, the tool still works and its examples remain available in `/results/`.

## Answer a question someone might ask here

In `facts/prompts.json`, map a reviewed fact ID to a short everyday question.
Read it beside the fact alone. The first sentence should answer the question
without requiring quiz choices or a guess about the source. Keep the date,
geography and any important qualification visible. Use one opening question
per tool. A reviewed fact with `browseQuestion` also appears as a question in the public library and homepage rotation. This lets multi-collection tools such as Data Drawer offer more questions while keeping one opening on the tool itself. A fact linked to an editorial comparison can still have a question
on its fact page without appearing on a tool homepage.

The build includes the question, answer and evidence link in that tool’s
existing examples file. Shared layout pages show it as a collapsed disclosure
on plain entry. Saved queries, anchors and record pages keep their context.
Search indexes the question and the quiz keeps its own wording and choices.
Verify the answer at phone width and follow the evidence back to the original.

## Suggest a related tool

The discovery card after the tool asks a question about one other tool.
**Shuffle** shows three facts in succession before returning to the question.
Dismissal lasts for this page only. There is no timer or separate banner.
When the question appears, existing story and comparison links move to the
footer. A saved search, hash or public record keeps the same toolbar and
the original address. Only the extra examples depend on a plain landing.
Redirects, isolated tools and pages excluded from indexing keep their own
context. Notice Guide and PwnCheck have a script-free equivalent.

Edit [the questions](../data/tool-questions.json) by destination ID. Write one
short question that the destination answers on the first screen. Prefer
a populated chart, result or editable example. Otherwise name the obvious
first input and make the result clear. Check the opened page at phone width
with no prior state. Confirm that the preset survives startup and the units
and period are visible by the answer. Use `features` for a merged route
that needs its own destination. A path needs a reviewed
finder highlight or a matching catalogue use case, including any fragment.
Use a short label only for a named activity such as Stamp Shelf. Put a
specific source and destination in `featured` when the link needs an editorial
choice. Otherwise the build chooses a neighbour with a question from the
same reviewed handoffs and paths used by Related tools. A tool without a
match keeps its facts. Check coverage with
`python3 -m unittest discover -s tests -p test_tool_layout.py`.

The interface embeds the pairings without reading visitor history. The link
sends no referrer. When the existing counter permits reporting, the strip
reports a display once half the question is in view in a visible tab, or on
activation if it happened sooner. A trusted link activation counts once per
page. Shuffling and dismissing do not count as follows. Only the two
catalogue IDs and event kind go to the optional counter hook. Neither event
adds a pageview or a meaningful tool action. A destination page records its
own activity independently.

## Choose discoveries

Edit [the reviewed IDs](../facts/discovery-ids.json) to add or retire a card.
Use the exact ID from a [fact record](../facts/README.md). Choose statements that
make sense on their own, including units and dates where relevant. Each build
copies the original wording and evidence permalink. Missing, duplicated or
overlong entries fail the build. The fact deck starts at random, visits each available
subject before returning to one, and shows every available fact before repeating a card.

## Connect a page once

Pages already loading `/assets/tool-metrics.js` receive the same interface in
that bundle. Do not add a second include. For a catalogue tool page that needs
only the interface, use

```html
<script defer src="/assets/tool-layout.js" referrerpolicy="no-referrer"></script>
```

Both versions run on top-level coolcode.ca pages. The interface loads a
same-origin stylesheet and starts with up to two facts per subject in the script.
The first press of Another or Shuffle requests the complete reviewed deck from
`/facts/discovery.json` without credentials or a referrer. The shuffle continues
locally if that request is blocked. The footer links each participating tool
to its fact subjects and quizzes. The interface uses no storage or measurement of its own. Keep isolated pages such as Notice Guide and the password
checker independent. Check generated record templates as well as landing pages.
The build separately adds `/assets/page-views.js` on eligible hub pages that lack
the combined script. This preserves each page’s navigation. See the
[counter coverage guide](../services/preview-counter/README.md) for exclusions.

Use an empty element with `data-coolcode-header` to choose the position, or put
`data-no-coolcode-layout` on the body to opt out. Tool pages get the shared
footer. The homepage and public editorial sections retain their own navigation.
Quiz, evidence, admin and preview pages stay out of the rotation. The strip is
excluded from search snippets and print.

For deeper changes, edit [the component](../templates/tool-layout.js) and
[its stylesheet](../assets/tool-layout.css). Run `python3 scripts/build.py`
and `python3 tests/browser_smoke.py`. The browser test serves the built assets
under the production origin offline. The normal local preview omits the strip.

## Find a tool or return to its homepage

The top bar links to the current section or tool, even on a saved query or
nested record. Opening All tools with an empty box shows five suggestions immediately. Tool pages use subject groups, shared topics, category and words from catalogue listings. Smaller collections and uncommon words carry more weight. Update RELATED and the readership picks in scripts/tool_finder.py when reviewing suggestions. No live traffic counts or personal history enter the ranking. Typing searches the public catalogue, examples,
topics, facts and selected articles locally. Enter opens the first match.
Arrow keys move among links and Escape closes the results. The browser loads
one shared index on focus and sends no search text. Installable tools link
to their catalogue cards.

Edit alternate terms in scripts/tool_finder.py and ranking in
assets/tool-finder.mjs. Run python3 scripts/build.py and publish main as usual.
Both shared navigation scripts include the finder. On independent pages
without either script, add the following to the common head template and
republish that project. It adds no measurement and runs only on CoolCode.

```html
<script defer src="/assets/tool-finder.js" referrerpolicy="no-referrer"></script>
```

### Homepage search and visual shortcuts

The homepage and its visual pages use the same shared suggestions inside
`form[data-site-finder]`. The Search button submits to the local directory.
Enter opens the first suggestion when there is a typed match. Escape dismisses
the list. Ctrl+K or Command+K returns to search from farther down the page.
The directory keeps its own subject and installation filters. Starting a fresh
query in the header clears both filters. No search text goes into the URL.

To refresh the editorial selection under “Tools to try”, review `PICKS` in `scripts/tool_finder.py` and the
short labels in `data/finder-hints.json`. The first four available browser
tools appear. The catalogue supplies their destinations and artwork. The
homepage editor can pin a visual or shuffle the opening on each visit.
If you change the four new visuals in `scripts/home_preview.py`, update their
illustrations in `v2/assets/new-explorers.svg` and the matching link selectors
in `v2/assets/home.css`. Shuffle uses the existing tabs and browser history.

Use Python 3.12 and install `tests/browser-requirements.txt` and Playwright
Chromium for the browser checks. From the repository root run

```sh
python3 scripts/check_integration.py
python3 -m unittest discover -s tests -v
python3 scripts/build.py
python3 scripts/check_integration.py --built
python3 tests/browser_smoke.py
python3 -m http.server 8000 --directory dist
```

The shared finder activates on the production origin. The browser suite
serves the local build at that origin in an isolated test. Publish source
changes to main and check the Pages run, the root URL, a visual deep link
and the original directory at `/v1/`. Generated files stay out of Git.

### Tab and search artwork

Keep a project's existing favicon in its own repository and register its
public path in `data/catalogue-marks.json`. For tools without artwork, add
`assets/browser-icons/<tool-id>.svg`. Larger heading logos in
`assets/tool-marks/` are also registered automatically. The shared bar fills
missing or generic tab icons and preserves custom page icons. Projects that
omit the shared scripts need a local icon link. For restrictive image policies
allow the exact icon URL and the shared catalogue sheet.

Records inherit their tool's mark when known. Installable projects share a
single icon. Other page families use `assets/result-icons/` or the site mark.
The sheet keeps individual queries private and supplies the first match
inside the search field. Clearing the field brings back the five suggestions.

For new tools, run `python scripts/catalogue_marks.py --append` with Pillow,
Playwright and Chromium. It reads just the new icons and reuses the existing
sheet. For changed or retired icons run `python scripts/catalogue_marks.py`
to refresh the entire collection and check all original artwork for duplicates.
Use `--local paths.json` to substitute local image files by tool ID for a
coordinated release. Review and commit both catalogue-marks.css and
catalogue-marks.webp. Normal builds work offline.

Tool suggestions and matching tool homepages use one short line under the
name. Edit data/finder-hints.json for specific wording. Otherwise the build
uses the catalogue task label or the opening description. Longer text stays
available to assistive technology and on hover. Record links keep the name
of the tool that owns them.

Use data/finder-highlights.json for reviewed deep links such as a saved
inspection search or a specific vote. Check each destination in a fresh tab
and use a short title. Both the shared finder and the main catalogue search
include these titles and aliases. The build embeds the examples in the
catalogue script so typing stays local. Each link inherits its tool icon.
The sitemap continues to list canonical pages.

## Related tools

The navigation link uses the current tool ID to open its section of the
[connections directory](../connections/README.md). The footer reuses the
finder's existing titles and descriptions for up to three related tools.
Outgoing examples rank first, then shared tasks, then incoming-only examples.
Only reviewed neighbours are eligible. The footer opens each tool at its
home page. Tools with `data-no-coolcode-discovery` retain the navigation
link and skip the recommendation cards. No additional lookup or storage is
needed. Check both shared includes with the browser tests.

### Delivery and counting

The related question replaces one slot in the fact strip on public tool pages. The question, target and fallback facts ship in one shared include. A separate request for copy is unnecessary. The core layout, question deck and counter have a 32 KiB gzip budget. The final file including the search interface has a 72 KiB gzip budget. Run the fact-page tests and the post-build discovery delivery test after editing the deck.

The optional counter reports a display at half visibility or on deliberate activation. It can report one click on that same question. These are separate from first tool actions and pageviews. See Data Drawer → Tool Activity → Related questions for the private daily results. The two script-free privacy tools use their own local HTML and contribute no question events.
