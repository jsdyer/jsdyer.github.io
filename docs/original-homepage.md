# Maintaining the original homepage

Open `/v1/` for the Slackware monitor, full tool list, search, installation example and category jumps. This is a maintained layout. The same catalogue build supplies its counts, featured tools, examples and links on every release. The Git history preserves what an older edition actually contained.

Edit `templates/index.html` for the original design and the usual catalogue files for content. Keep page resources at root-relative URLs. The builder also handles the original favicon and relative asset references. Keep fragment links local so `/v1/#install` and `/v1/#workbench` stay in the original layout. The fact banner uses the shared site script. The noindex copy is excluded from the page counter and sitemaps, and its canonical URL points to the main homepage.

Run `python3 -m unittest discover -s tests`, `python3 scripts/build.py` and `python3 scripts/check_integration.py --built`. Serve `dist` locally and check search, the install filter and a category jump at `/v1/`. Push the source changes to main for the normal GitHub Pages deployment.

## When the interactive homepage takes over

Keep rendering the original template for `write_original_home` even after the root starts using another template. Link to `/v1/` from the new homepage, and retain the link back to `/`. Review canonical and social sharing URLs at that point. Route legacy root fragments to equivalent catalogue sections or to their matching anchors on `/v1/`. In particular, existing tool pages use `/#workbench` for the catalogue and `/#install` for installation guides. The preview reserves both anchors, maps the original category fragments to filtered results and uses `#workbench-notes` for the notebook.
