# Explore CoolCode

[Browse the experiences](https://coolcode.ca/explore/) or open the [homepage directory](https://coolcode.ca/#directory). Each selection should be worth bookmarking on its own. A visitor should have a specific thing to try, a reasonable starting point and enough context to understand the result. Keep individual dates, towns and records in the example search.

## Adding an experience

1. Publish and check the destination first. Keep its existing canonical address. If it belongs to a browser tool, register its relative folder under that tool’s `use_cases` in [tools.json](../data/tools.json). A standalone topic such as Old Web Explorer instead uses the topic address and a null parent.
2. Add one record in [experiences.json](../data/experiences.json). Give it a permanent ID, a distinctive name, a short invitation and search aliases. Use one of the six kinds in [experiences.py](../scripts/experiences.py). Keep installation instructions on the parent under `install_url`, `install_name` and `requirements`. Availability and activity type are independent.
3. Choose two different places to go next. Edit another selection to point back to this one. Choose at least one relevant guide in [topics.json](../data/topics.json) and add the ID to its `experiences` list. Check how the links read together. The shared navigation respects pages that explicitly disable discovery.
4. Draw a small 32-unit line symbol with the same ID in [the sprite](../assets/experience-marks.svg). Use a group with inherited stroke, no fill, and no external resources. The directory and cards use the same artwork.
5. Choose two unique, stable HTML markers on the original page, such as IDs of a selector and a result panel. Confirm the static response contains both, its exact canonical URL and closing tags. See [scheduled checks](external-checks.md) for test coverage. Keep the ID if the project changes hosts. Selected activities also have module and control checks, including all three stops on the [From the archives trail](https://coolcode.ca/explore/#trail-archive).
6. Follow the [release checklist](tool-lifecycle.md). Run the catalogue, service and browser checks. Test the name, an alias, both suggestions, mobile width, keyboard navigation and the no-script card links. After deployment verify [Admin service status](https://coolcode.ca/admin/#services) and confirm the new ID in the hourly report. If another run is needed, dispatch the existing CoolCode service checks workflow on main.

## Counts and sharing

The homepage displays mixed results with separate tool and experience counts. The [public activity index](https://coolcode.ca/explore/index.json) supplies the same names, paths, kinds and related IDs to Admin. The main tools API, project membership, historic measurement aliases and installation counts stay independent. The Explore landing page uses the ordinary public page registry. Filtering, rotating featured ideas and selecting a random card never submit an event. The destination keeps its existing measurement owner.

Use `/explore/#play` to start with a kind, or `/explore/#stamp-shelf` to highlight one card. Search terms stay local. The HTML site map, homepage and shared search link straight to the experience. The XML sitemap lists canonical pages without those fragments. To add a featured idea, use an existing gallery preview that matches the destination, including its credits.

## Trails and projects

A trail is a short sequence that works one stop at a time. For example, [Halifax on dial-up](https://coolcode.ca/explore/#trail-dial-up) starts at a home computer, moves to the modem pool and ends with a ferry connection. The first suggestion under each stop leads to the next stop. Register an ordered list of IDs in `TRAILS` in [experiences.py](../scripts/experiences.py). The build checks the links and generates the picker and [site map](https://coolcode.ca/site-map/#map-trails) from that list. Keep the trail slug stable when editing stops. Give each activity one trail at most. The toolbar uses the page address to show its position and the next destination, even when someone arrives from search. The last stop links back to the trail and offers two more activities. It never needs a session or stored history.

The [trail browser](https://coolcode.ca/explore/#trails) lists every stop in HTML. Each title opens the corresponding set of activity cards. With scripts disabled the same fragment points to the itinerary. The directory, search, site map, Admin and toolbar all use the same reviewed list. Verify both the first and final stop and open the itinerary with the keyboard. Admin shows ordered results for a selected trail and lists activities outside trails separately.

Projects with several activities get a group such as [Weather Archive](https://coolcode.ca/explore/#from-weatherarchive). For three or more activities the shared toolbar shows two choices and a link to the complete group. The `from-` and `trail-` prefixes are reserved for these bookmarks. The XML sitemap uses only the underlying canonical pages.

The existing hourly monitor loads the activity records directly. Publishing an edit to the catalogue starts the monitor as well. When changing the collection, check the live index against Admin’s dated samples after publication. A single service report covers the directory, every activity and external checks. No per-activity schedule or VPS installation is needed.
