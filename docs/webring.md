# Canadian Webring preview

This preview is optional. Enable `webring` in `data/preview-features.json` and rebuild before following these instructions. See [homepage settings](homepage-preview.md).

Try `/webring/` or link directly to `#join` and `#badge`. Publishing a build with this flag enabled adds links to the public homepage. Keep the links inside the optional `webring` blocks. The six sample stops are CoolCode projects. The separate reading suggestions link to existing directory entries. Nobody has been enrolled or contacted.

## Try a change

Edit the ordered list in [the ring page](../v2/webring/index.html). Each stop has a stable project ID, destination, title and short introduction. Order in this list controls the two neighbours. The numbered dial, controls, picker and sample badge use the same list. Keep at least two stops.

Run `python3 scripts/build.py` and serve `dist/` locally. Start from the last stop, move forward once and check that the first stop appears. Try Random, keyboard navigation and the badge picker. A copied sample points to the unlisted CoolCode preview. Its links open the navigator so a visitor can choose to visit the actual project. Readers without JavaScript can browse the full list directly.

## Before opening the ring

* Choose a permanent public path, publish participation guidelines and replace the demo stops only with sites that explicitly opt in. Confirm the site title, preferred URL, permission and a contact for changes or removal. Keep private contact details out of the public repository.
* Give each site a stable ID. Keep the supplied HTML independent of other sites' addresses. Resolve previous, next and random against the current approved roster so a neighbour can change without asking everyone to edit their page.
* Keep destinations on the approved list. Show a browse page for retired IDs, an empty ring or a single remaining member. Check links periodically, pause broken entries and honour removal requests.
* Replace the demo label and trial URLs only after testing a complete loop with participating webmasters. Provide plain text links as an alternative badge. A static badge needs no embedded JavaScript, account or tracking pixel.
