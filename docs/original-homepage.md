# Maintaining the original homepage

[Open the original layout](https://coolcode.ca/v1/) for the Slackware monitor, full tool list, search, installation example and category jumps. The main homepage at `/` and the original layout at `/v1/` share a catalogue. New tools and updated descriptions appear in both on the next build. Git history preserves older editions.

Edit `data/tools.json` and `data/categories.json` for catalogue changes. Edit `data/featured.json` for the original layout’s featured cards and `templates/index.html` for its layout. Keep assets and links to other pages relative to the site root. Keep local jumps such as `#install` and `#workbench` on this page.

The original layout has its own canonical URL and sitemap entry. Its **Current homepage** link returns to `/`. Both pages contribute to the aggregate site count under the usual privacy settings. Featured card impressions and clicks still refer to the original layout.

## Check and publish

Run `python3 -m unittest discover -s tests`, `python3 scripts/build.py`, `python3 scripts/check_integration.py --built` and `python3 tests/browser_smoke.py`. To review manually, serve the build with `python3 -m http.server --directory dist`. Open `/v1`, search for a tool, clear the search, try the install filter and follow a category link. Check that **Current homepage** returns to the interactive homepage. Push source changes to main for the normal GitHub Pages deployment.
