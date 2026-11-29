# Publishing and maintaining the provincial directories

The assistant publishes changes directly to the existing repositories with native Git. Both author and committer must use `911357+jsdyer@users.noreply.github.com`. Commit setup, source-refresh and deployment instructions with the implementation. Do not hand off ZIPs or Git bundles, or request an exception to the identity requirement. No data-provider keys are needed.

For each of `schoolcompass`, `carehomeatlas`, and `tradelicence`, fetch the current main branch, reconcile any newer work, run the checks in that repository’s README, and publish the verified native commits:

```sh
git config user.name "Jeffrey Dyer"
git config user.email "911357+jsdyer@users.noreply.github.com"
git fetch origin main
git log --format='%h %ae %ce' origin/main..HEAD
git push origin main
```

Verify every outgoing commit’s two raw email fields before pushing. Do not force-push over newer work. When native Git lacks authentication, use normal GitHub CLI sign-in and complete the push after authorization; the GitHub connector’s own commit defaults do not inherit local Git settings. Never commit credentials.

GitHub Pages must use GitHub Actions as its source. Watch `pages.yml` through successful import, validation, browser checks and Pages deployment. Check the actual tools at `/schoolcompass/`, `/carehomeatlas/` and `/tradelicence/`, including a community page and their `data/status.json` files. A successful push alone is not a successful release.

Only after those destinations work, reconcile and push the `jsdyer.github.io` hub change. Re-import the three public README/manifests with `scripts/sync_guides.py --with-manifests --tool schoolcompass --tool carehomeatlas --tool tradelicence`, regenerate the README, refresh the public repository/workflow audits and run the hub integration checks, tests and build. Its prepared catalogue has the new directories, sitemaps, field note, topic links and watchdog targets.

The live Cloudflare registry already accepts all three IDs. The Worker has earlier manual diagnostic changes that differ from the repository and its old deployment receipt. A proposed new diagnostic secret binding was rejected by automatic approval review; no production binding or code changed. Reconcile that diagnostic configuration only with specific owner authorization. Do not overwrite the live Worker blindly; `check_integration.py --deployment` currently detects that pre-existing drift.

The private watchdog downloads its target registry after the hub commit is published. Confirm its next report includes the three repositories and can read or dispatch their workflows. Public CI cannot prove the private server's installed credentials or runtime.

See `directory-release-2026-11-29.md` for tested counts, coverage, source limitations and completed local checks.
