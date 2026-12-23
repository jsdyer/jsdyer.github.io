# Optional public source checks on the watchdog VPS

The [refresh watchdog](../refresh-watchdog/README.md) asks GitHub to run overdue workflows. Those jobs still connect from GitHub. These separate services let the VPS try a public source when GitHub cannot retrieve it. They leave the existing watchdog and GitHub schedules in place.

## Install once

Use the Linux host with the existing watchdog GitHub App installation. It needs Python 3.10 or newer with venv, systemd 249 or newer, git, outbound HTTPS and the existing App files under `/etc/coolcode-watchdog`. Keep the private key there. The App needs Actions write on the relevant repositories. No provider keys or new server ports are needed.

```sh
src=$(mktemp -d) &&
git clone --depth 1 --filter=blob:none --sparse https://github.com/jsdyer/jsdyer.github.io.git "$src" &&
git -C "$src" sparse-checkout set services/source-recovery services/refresh-watchdog &&
sudo bash "$src/services/source-recovery/install.sh"
```

To test the VPS network first, add `--check-only` to the install command. This runs all seven checks without an App credential, dispatch or timer. Read the result for each source. A completed test can still contain unavailable sources. Run the command without that option to install. Repeat with a fresh checkout for an upgrade.

The installer checks each public adapter file against its pinned commit and SHA-256 in [manifest.json](manifest.json), stages a new version under `/opt/coolcode-source-versions`, and starts a first pass. It never executes arbitrary workflow code or follows the repositories' moving branches at runtime.

## Check the result

```sh
sudo systemctl is-active coolcode-watchdog.timer coolcode-source-checks.timer
systemctl list-timers coolcode-source-checks.timer
sudo journalctl -u coolcode-source-checks -u coolcode-source-send -n 30 --no-pager
```

Expect both timers to be active. The one-shot services normally become inactive after a pass. At 02:21 and 14:21 UTC, with up to three minutes of jitter, the collector checks the [published outcomes](https://coolcode.ca/admin/#outcomes). It requires a report no older than six hours, an active workflow, no current run and a specific unresolved finding. Zero eligible jobs is normal.

| Project | Selected source | Minimum hours between tries |
| --- | --- | ---: |
| Bike Counts | Vancouver bridge counts | 48 |
| Langley Changes | West Kelowna | 22 |
| Recall Radar | Child seat checks | 72 |
| Care Compass | Yukon and Nunavut | 22 |
| School Compass | Alberta schools | 22 |
| Gambling Regulator Watch | Selected regulator records and certificates | 48 |
| AbusePulse | CRTC report | 144 |

The collector runs without credentials. A different service receives only a bounded queue and the existing watchdog App credentials. It checks both workflow states and active runs again before asking the fixed `vps-recovery.yml` on main to validate evidence. Collection attempts and dispatch results stay in the two services' state directories. No GitHub runner is installed on the VPS.

* `unavailable_or_changed` means the source failed or the adapter could not verify it. Check the official publication and adapter before changing any dates.
* `requested` means GitHub accepted the dispatch. Inspect the repository's recovery run, published evidence and next monitor result. Only validated evidence can advance the corresponding check. Old editions can remain current when nothing changed.
* `disabled` and `busy` skip a dispatch. A rejected dispatch warrants checking the App installation's repository selection and Actions permission.

A VPS can also receive a block, a stale document or a changed format. Respect access restrictions. Do not rotate addresses or bypass challenges. For an adapter change, review the producer and receiver together, update immutable pins and hashes, run the tests and reinstall.

To stop future source checks without changing the watchdog, run `sudo systemctl disable --now coolcode-source-checks.timer`. A pass already running can finish.
