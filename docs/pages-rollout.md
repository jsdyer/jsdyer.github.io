# Publishing the CoolCode hub

GitHub Pages serves the generated `dist/` uploaded by [Catalogue · Check and publish](../.github/workflows/pages.yml). Keep **Settings → Pages → Build and deployment** set to **GitHub Actions** with the existing `coolcode.ca` domain and HTTPS settings. The repository root contains source files and operational services. Publishing that directory directly would bypass the build and its checks.

| Page | Edit | Generated file |
| --- | --- | --- |
| [Main homepage](https://coolcode.ca/) | [templates/home-v2.html](../templates/home-v2.html) and [homepage settings](homepage-preview.md) | `dist/index.html` |
| [Original directory](https://coolcode.ca/v1/) | [templates/index.html](../templates/index.html) and [V1 featured cards](original-homepage.md) | `dist/v1/index.html` |

Both pages use [the same catalogue](../data/tools.json). The build also publishes redirects for earlier `/v2/` bookmarks. Independent project sites have their own builds.

## Check and publish

1. Follow [the local build instructions](../README.md#how-the-homepage-is-built-and-published). Check both homepages, search, category jumps, Field Notes and at least one included tool.
2. On a pull request, review **Validate and build catalogue** and **Validate independent watchdog**. The build saves the generated site as `catalogue-preview` and screenshots as `catalogue-browser-checks`. Pull requests skip deployment.
3. A push to `main` runs the checks again. Both jobs must pass before deployment. To retry publication of the current branch tip, run [the workflow](https://github.com/jsdyer/jsdyer.github.io/actions/workflows/pages.yml) on `main`.
4. Confirm the deployed commit in Actions. Check the public routes above, the [sitemap](https://coolcode.ca/sitemap.xml), and a link to a separate project such as [DNS Lens](https://coolcode.ca/dnslens/).

## Rollback

Revert the affected source change through the usual review process. Verify that the resulting `main` build deploys and the affected routes work again. Keep the Pages source and domain in place. For an issue confined to a pinned opening visual or shortcut, correct [the saved homepage settings](homepage-preview.md#choose-the-opening-visual) directly. Those selections are stored separately from Pages.

## Template setup

In `jsdyer/coolcode-tool-template`, enable **Settings → General → Template repository**.
The template itself does not need Pages enabled. A repository created from it must
enable **Settings → Pages → Source → GitHub Actions** and then run the Pages workflow.
Templates copy files, not repository settings or later template changes.

## Search discovery

Every hub build publishes a [sitemap](https://coolcode.ca/sitemap.xml) and
[robots.txt](https://coolcode.ca/robots.txt). The sitemap includes the homepage, local
and independently deployed browser tools in the catalogue, and each published
Field Notes article and its index. Use a stable page URL for an article that
answers a distinct question. URL fragments continue to work for sharing tool
settings. Dataset retrieval dates stay on the tool cards.

1. In Google Search Console, select the existing **coolcode.ca** property and open
   **Sitemaps**. Submit `https://coolcode.ca/sitemap.xml` once it opens publicly.
   The same address updates whenever a catalogue build is published.
2. Open the submitted sitemap to review its status. Use **URL inspection** on the
   homepage and on an individual tool to see what Google fetched and which
   canonical URL it selected.
3. In **Performance → Search results**, filter by a tool's page URL and examine
   its queries, impressions, clicks and click-through rate. Give a new property
   time to collect data. Search Console reports visits from Google Search.

[Google’s sitemap submission guide](https://support.google.com/webmasters/answer/7451001)
