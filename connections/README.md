# Public data connections

These are editorial comparisons across existing tools. Each subdirectory supplies
`info.json` (title, question, description, intro, method, type, short link label and pairs of tool
names and catalogue paths) and a deferred `app.js` that enhances #explorer.
Call showComparison(headline, detail) when the selection changes. Clear stale answers while loading. Keep source dates, units, match rules and missing coverage visible. Use public
aggregate records and keep visitor inputs in the browser. A linked search is
a lead until someone verifies the entity, period and geography.

Edit the relevant comparison and its tests together. For live lookups, verify
the response against the linked tool after a source format change. For saved
examples, follow the local refresh notes, check the source edition and review
the diff. The catalogue build runs offline. Only browser assets are published.
The generator uses the same metadata for the directory, catalogue links,
shared navigation and structured data. The page sitemap includes the directory
and every comparison. Query strings share the base canonical URL.

From the repository root, run `python3 scripts/check_integration.py`,
`python3 -m unittest discover -s tests`, `python3 scripts/build.py` and
`python3 scripts/check_integration.py --built`. Preview with
`python3 -m http.server 8000 --directory dist`. For cross-project data,
test on the deployed domain or proxy the existing public paths locally.
Push to main for the normal Pages deployment. Check /connections/, the relevant
tool links and /sitemap-pages.xml after deployment. There is no separate
repository, service registration or watchdog schedule for these guides.

## Comparisons hosted by a participating tool

Add a record in `projects.json` with the canonical project URL, the participating catalogue paths and a short explanation of the evidence that connects them. Register that destination in the owning project's sitemap and catalogue examples. The hub lists it alongside the local guides, links both tools to it and leaves the page and refresh in its home repository. Use a shared identifier where available. Label geographic or wording comparisons explicitly.

## Network replies

The comparison reads Atlas Canada’s capture index and one run, then ASN Canada’s
network, route and status files in the visitor’s browser. It makes no independent
collection requests. Review the positional network fields and prefix format if
the directory changes. The fixed example uses Atlas Canada run 2026-12-04T1821Z
and ASN Canada revision 6f2186d7. To change it, run compare() on the corresponding
three arrays or maps, check the linked address and dates, and edit example.html.
Run node --test tests/network-replies.test.mjs and the browser smoke suite.

### Orion from two coasts

The December 20–21, 2026 example uses fixed city centres and UTC offsets for this
one night. Run `node scripts/orion_samples.mjs ../skygeometry` with the reviewed
Sky Geometry repository to regenerate both sets of J2000 directions. Review the
initial values, range, timezone rules, evidence links and both tool handoffs if
changing the date, sites or target. The normal catalogue build uses the committed
samples offline. A guide with `explorer.html` supplies its own first view and
stylesheet and receives the contents of `samples.json` as inert JSON in the page.

## Company costs

The questions at `/connections/company-costs/` are dated editorial examples. Each article in `explorer.html` includes its source, calculation and tool link. When changing an example, recheck the source edition, units, exclusions, pipe-separated options and zero-based correct answer. Test the calculator handoff and the answer with JavaScript disabled. Search includes the question, answer and source. Surprise me draws from the filtered set. Scores exist only while the page is open.

## Bank complaints and filings

The comparison reads OBSI Ledger’s reviewed issuer map and annual rows. It uses Filing Delta’s latest capture, compressed issuer file and exact-period model. Verify the bank label, SEC number, units, filing links and dates when either format changes. Check RBC in 2025 and a missing earlier row. No credentials or additional collector are needed.

## Passing a result between tools

The two tools own their links. The sender builds a URL for a fixed CoolCode
destination using explicit public fields. The receiver validates each value
against its published records, shows the selection and lets the reader change
it. Use stable IDs and include the scope that makes them unique, such as a
parliamentary session for a bill. Match the selected record before displaying
a link. Handle old links and missing matches explicitly. Never forward a whole
query string, a file, an address, a private import or a browser history.

Add a pair to `handoffs.json` after both directions that you offer work on the
published pages. Use a short unique ID, a question, the field that travels,
a starting link and a fixed example destination. The build validates those
routes against the catalogue and adds a shortcut to the shared footer. The
first entry involving a tool is its footer destination. Examples do not track
clicks or require a central redirect. Keep them stable across refreshes, check
the generated links on mobile and verify the selected value at both ends.

## Find a next step from any tool

Link to `/connections/#tool=plantatlas` using only the source tool's catalogue ID.
The directory reads the reviewed examples above in both directions and labels
the actual direction of each link. No form data or arbitrary URL is accepted.
It also shows related tools for fresh searches. Installation links open GitHub.

Add each new tool to a relevant task in `paths.json`. Use a short phrase a
visitor would use and at least two distinct browser tools in each group.
List a tool in more than one group if the tasks differ. Avoid comparing
unrelated datasets on the strength of a shared keyword. Group membership
alone never claims a transfer or permission to share a result.

Run the catalogue tests, build, and check the tool page and its directory
selection at mobile width. Check any new transfer by following the link from
the sending tool and confirming the receiver actually restores the selection.

### Toronto rental history

The viewing sheet reads the public Building Report Toronto capture and Elevator Diary export directly in the browser. The Toronto list supplies civic addresses, site IDs, scores, dated files and their statuses. Filter elevator rows to M postal codes and compare strict civic-address keys. A postal conflict, duplicate ID or ambiguous registration prevents merging. Search is broader and never decides identity. Share links contain one or two public RentSafeTO IDs. Losing the second source must leave the city results readable.

To change the example, verify both underlying records, then update the IDs and street shortcuts in `toronto-rental-history/samples.json` and the dated explanation in `example.html`. Check the day following the latest visit, a same-day case and a missing elevator report. Run `node --test tests/toronto-rental-history.test.mjs`, rebuild, and check the two addresses side by side and on paper. Bump the model import version in `app.js` if the module changes.

## Ontario home EV charging

The browser reads Car Bench’s Canadian year index and one year of NRCan records.
It uses only battery-electric variants and rounds the session to the same tenth
of a kWh the Ontario controls accept. Both schedules use Tariff Bench’s public
`/tariffbench/ontario/edition.json` and `model.mjs` exports. There is no new collector.
Keep the edition, sample household, profile dates and public presets compatible.
Only the scenario and amount go in the Tariff Bench link.

To change the starting vehicle or distance, update `ontario-ev-charging/samples.json`.
Verify both schedules in Tariff Bench, check that the source ID and combined rating
match Car Bench and retain a dated worked example in `example.html`. Run
`node --test tests/ontario-ev-charging.test.mjs`, rebuild, and test the handoffs
with the project pages mounted at their normal paths. During a source outage the
dated example remains available. Check that a missing rating clears both totals.

### Quiz and harbour interactions

In Company Costs, answer a question incorrectly and another correctly.
Retry missed clears only the first answer. Start over clears both the score
and the open explanations. The progress indicator uses the full quiz length
even when the search narrows the list. Scores stay in memory for this visit.
Edit the question data and its correct option together.

In Harbour Storms, check a peak, a below-prediction hour, and an hour with no
samples. A visitor-supplied zero is a known count. A blank is unknown.
See the local README for the source. Both interactions are exercised by
`tests/tail_browser.py` through `python3 tests/browser_smoke.py` after
`python3 scripts/build.py`. Publish the source with the main Pages workflow
and check both comparison routes against the deployed data.

### Orion clearance

The Langley and Halifax view at /connections/orion/ compares all 91
selectable six-minute samples in the December 20–21, 2026 example.
An altitude at least as high as the chosen clearance passes the test.
First overlap uses the earliest qualifying pair. Highest shared view
maximizes the smaller altitude, regardless of clearance. Compare the
same instant with the same clock time, and check the shared link retains
the mode, time and clearance. The horizon is hypothetical.

Keep the selected offsets and the sample grid aligned when refreshing
`orion/samples.json`. Run `tests/test_orion.py` with unittest discovery
and the catalogue browser checks before publishing via main. Verify a
zero-overlap view and both tool links after deployment.

### Price drop comparison

The three fictional purchases in `price-drop/samples.json` are editable CAD
amounts. Keep the default mail example in `price-drop/example.html` in sync.
A null credit disables the adjustment. Extra presets follow the same field
names and render automatically. Use the expected refund after deductions and
include only amounts still due on the replacement. Enter the redeemable value
of rewards in CAD. No visitor-entered amounts travel between tools.

Run `node --test tests/price-drop.test.mjs` and the build steps above. Check
the three presets, cleared amounts, print layout and links to Return Ledger,
Duty Check and Card Receipt on phone and desktop. This is local arithmetic.
The policy links provide context and do not supply automatic deadlines or rates.
