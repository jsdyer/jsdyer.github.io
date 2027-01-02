# Working on CoolCode

Use “By Jeffrey Dyer” for CoolCode author credits. Keep prescribed third-party licence notices verbatim and label them separately. Preserve source and contributor credits.

- For human-authored commits by jsdyer, use 911357+jsdyer@users.noreply.github.com for both the author and the committer. Verify both raw emails on outgoing commits before publishing. Preserve the existing noreply identity for bot-authored data updates.
- Push completed code changes yourself to the authorized GitHub repositories, with
  setup, refresh and publication instructions committed alongside the code. Never
  deliver a ZIP or Git bundle as a substitute for pushing. If native Git needs
  authentication, request that sign-in and retain responsibility for the push;
  do not ask to waive the noreply identity requirement.
- Reuse the existing valid GitHub authorization. Do not log out, revoke it or
  delete its credential configuration as cleanup. Request sign-in only after
  confirming the existing authorization cannot perform the required operation;
  never commit credentials to a repository.

- Every tool addition, update, rename or removal must follow `docs/tool-lifecycle.md`.
  A repo alone is not a completed release. Reconcile documentation, catalogue,
  repository coverage, Cloudflare registration, watchdog schedules/probes/permissions,
  inactivity guards and generated sitemap; verify each affected deployment.
  Run `scripts/check_integration.py` before and after the build (`--built`).
  Do not hand-maintain duplicate tool lists or leave the watchdog only in a ZIP.

- Whenever a service, hostname, data flow, dependency or fallback changes,
  update [the service map](docs/architecture.md), its Mermaid diagrams,
  [the current SVG](docs/coolcode-architecture-current.svg) and the affected
  setup, recovery and operations guides in the same GitHub release. Preserve
  dated snapshots. Check rendered diagrams, links and deployed routes. Verify
  normal operation and rehearse fallback safely. Identify any remaining manual
  host steps and distinguish published code from installed versions.

- Tell Jeffrey in the release summary whenever the VPS watchdog needs manual
  action. Include the reason, exact upgrade or permission steps and a verification
  command. Check the installed version before recommending a reinstall when
  possible. Registry updates arrive automatically. Never assume that a published
  runtime change has already been installed on the VPS.
- After a documented incident, repair or surprising test, consider updating
  [Things we learned](docs/lessons.md). Keep earlier observations and shared
  links intact. Use verified public evidence and a practical check for next time.
- On both tool homes and individual records, show the primary action or answer
  on the first phone screen. Keep the field, button and result together. Move
  optional settings, guides and recommendations below them. Preserve working
  links and expose selected filters. Keep dates, safety and privacy limits by
  the relevant result. Check 320 px, 390 × 844 and desktop with the toolbar.
- Keep individual tools visually distinct. Review neighbouring tools before choosing a
  palette and layout. The cream and green starter, plain white panels and light grey
  dashboards are already common. Where appropriate use richer daytime colours,
  darker surfaces, subject-specific typography or an illustration that helps explain the
  data. Preserve designs that already fit. Test chart contrast, keyboard focus, selected
  states and populated mobile views. Give each tool a recognizable tab icon that
  matches its page and carries through to individual records. See docs/adding-tools.md
  for starter palettes and the optional favicon check.
- The homepage catalogue is maintained in `data/tools.json` and `data/categories.json`.
  Edit the live homepage in `templates/home-v2.html` and the maintained /v1/ directory in `templates/index.html`. Both rebuild together. The v2 source folder is internal. Link to the published root paths, including /news/, /link/ and /latest/. The build maintains earlier bookmarks and feed addresses. `dist/` is generated and must not be committed.
- Keep existing titles, descriptions, order, category anchors, icons and URLs unless
  the task asks to change them. The original layout renders its four featured tools from `data/featured.json`.
- Small static utilities can live in a top-level directory in this repository.
  Apps with their own source imports, schedule checks, data transformations, dependencies
  or releases belong in a separate repository. Keep that work and its tests with the tool.
  Keep existing projects where they are unless a move is requested.
- New standalone browser tools start from `jsdyer/coolcode-tool-template`.
- Build tools for expandable personal use. Put watchlists, preset queries, source
  selections and tunable limits in a documented configuration file. Defaults are
  starting points; support arbitrary valid visitor input when the source permits it.
  Derive counts, filters and validation from the configured or captured data, not
  the initial sample size. Document the exact edit, refresh and publication steps.
  Test adding an item beyond the starter list. Keep earlier captures valid when
  the current configuration changes, and show the selected capture's date.
- Add one catalogue record only after checking the deployed destination. Use `local`
  hosting for an included directory, `project` for another GitHub Pages repository,
  and `external` for an HTTPS destination such as installation instructions.
- Always set `access` to `browser` or `install`; this is independent of `hosting`.
  Installable projects require `requirements`. For a tool with both versions, use
  `access: "browser"` plus `install_url` and `requirements`. Never classify file
  uploads as installation or replace the clear access label with a language name.
- Use existing icons from `assets/coolcode.css` and category IDs. Tool IDs and public
  routes must be unique. Do not create a local directory over a project site's route.
- After catalogue edits, run `python3 scripts/sync_readme.py` and commit the updated
  `README.md` with the metadata. The marked tool tables are generated; do not edit
  them by hand. CI checks they match the catalogue. Keep detailed tool guides separate.
- On additions and on changes to inputs, results, coverage or update behaviour, revise
  the tool's own README. Include a useful example or interpretation in its marked
  guide excerpt. Keep the homepage task and data-source sentences brief. Run
  `python3 scripts/sync_guides.py --tool TOOL_ID` before regenerating the root README.
- Run `python3 -m unittest discover -s tests -v` and `python3 scripts/build.py`.
  Preview using `python3 -m http.server 8000 --directory dist`.
- Do not add a dependency or framework just to maintain the catalogue. Never make
  the homepage build depend on fetching or rebuilding the independent tool repos.
- Scope application tests to the application being changed. A link failure in the
  separate network audit must not prevent a valid catalogue build from publishing.
- Keep the existing domain and public paths. Publish only `dist/`; PRs must not deploy.

See `docs/adding-tools.md` for examples and `docs/pages-rollout.md` for the publishing transition.
