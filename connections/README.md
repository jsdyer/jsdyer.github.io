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
