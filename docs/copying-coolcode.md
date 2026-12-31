# What would a copy of CoolCode contain?

If you want to read the source of one tool, download its ZIP. To edit it with its history, clone it. To publish your own changes on GitHub under a separate owner, a fork gives you a linked repository and a way to send changes upstream. You can also clone a fork onto your computer.

| Copy | What you get | What to watch for |
| --- | --- | --- |
| Download ZIP | Tracked files at one branch, tag or commit, including workflow files under `.github/` | No Git history, other branches or automatic updates |
| Ordinary clone | A local repository, branch history, remote references and usually tags. Git checks out one branch initially. | Shallow and single-branch clones can omit history. Fetch to see later changes. |
| Fork | A separate GitHub repository linked to the original | Check the “default branch only” option. Sync later changes explicitly. Review workflow destinations before enabling Actions on a public fork. |
| Mirror clone | A bare Git repository with the refs the server advertises | Useful for a source backup. No working tree or hosted service settings. |

A file committed to Git travels with the relevant revision. That includes literal domain names, public IDs, workflow schedules, hard-coded environment values and saved datasets. A reference such as `${{ secrets.API_TOKEN }}` travels as text. The configured value stays at GitHub. If a credential ever entered history, rotate it. Removing the current file leaves old commits readable.

## What else would I need to restore CoolCode?

1. **Inventory the repositories.** Start with the source links in [the catalogue](../data/tools.json). Many paths under the same domain are separate repositories. Back up those and any private support repositories independently. The hub rebuilds its generated site from source. Keep original inputs for any snapshots that cannot be downloaded again.
2. **Preserve history.** In the hub, the `catalogue-refresh-log` and `collector-outcomes-log` branches hold monitoring history outside the main snapshot. For an archival copy run `git clone --mirror https://github.com/jsdyer/jsdyer.github.io.git` and inspect it with `git -C jsdyer.github.io.git show-ref`. Keep dated offline copies. Where applicable, fetch LFS objects with `git lfs fetch --all`, copy submodule repositories and mirror the wiki separately.
3. **Record GitHub configuration.** Save Pages publication settings, permissions, environments, approvals, branch rules, webhooks, app installations, Actions variables and runner setup. Preserve needed issues, pull request discussions, uploaded release assets, run logs and artifacts separately. Keep secret originals in a private vault or plan to replace them. GitHub does not return stored Actions secret values. Check ignored local files too.
4. **Separate names from ownership.** The tracked `CNAME` says `coolcode.ca`. A copy grants no domain or DNS access. Document the registrar, DNS zone, Pages custom domain and HTTPS, redirects, Worker routes and search verification. On an independent copy change production URLs, canonical links, sitemaps, API targets and analytics destinations before publishing. See [Pages rollout](pages-rollout.md).
5. **Back up live data privately.** The [Cloudflare service](../services/cloudflare-visitor/README.md) contains code and setup instructions. Follow the [backup and handoff procedure](../services/analytics-vps/README.md#before-a-production-switch) for reports, counts and settings. A full D1 export temporarily blocks other requests to that database. Inventory bindings, other storage, routes and secrets. Never commit exports containing visitor information. See [API tools](api-tools.md) and [site administration](site-administration.md).
6. **Include the server.** The [watchdog](../services/refresh-watchdog/README.md) installer is tracked. The running VPS has its own credentials, service configuration, timers and local state. Preserve these separately with restricted access. Review the [architecture](architecture.md) and [VPS rebuild steps](vps-rebuild.md) before retiring a host.

Test a restore on an isolated host with scheduled writes and outbound reporting disabled. Build one tool, restore a private database copy, and check that a test update reaches only the copy before enabling jobs. A successful checkout alone proves only that the source is readable.

GitHub documents [source archives](https://docs.github.com/en/repositories/working-with-files/using-files/downloading-source-code-archives), [forks](https://docs.github.com/en/pull-requests/collaborating-with-pull-requests/working-with-forks/fork-a-repo) and [repository backups](https://docs.github.com/en/repositories/archiving-a-github-repository/backing-up-a-repository).
