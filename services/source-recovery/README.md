# Optional public source checks on the watchdog VPS

The [refresh watchdog](../refresh-watchdog/README.md) asks GitHub to run overdue workflows. Those jobs still connect from GitHub. These separate services let the VPS try a public source when GitHub cannot retrieve it. They leave the existing watchdog and GitHub schedules in place.

**Each backup needs a one-time setup.** After installation, the VPS chooses between the [configured sources](#sources-and-retry-limits) automatically. A new failure in Admin cannot tell the server to download an arbitrary URL or run a new program.

| Situation | What happens |
| --- | --- |
| GitHub missed a scheduled run | The watchdog can request another run on GitHub. It downloads updated [schedule targets](../refresh-watchdog/targets.json) automatically. |
| A run passed but Care Compass kept an older Yukon directory | The secondary collector can try the public directory on the next eligible pass, subject to its retry limit. |
| Only Manitoba needs review | The Care Compass backup covers Yukon and Nunavut. A Manitoba change needs separate investigation. |
| An API key expired, a test failed or a source changed format | Fix the credential, code or validation problem in the project. Changing the machine that downloads a file cannot resolve those issues by itself. |

Selection uses the [Tool outcomes report](https://github.com/jsdyer/jsdyer.github.io/blob/collector-outcomes-log/collector-outcomes.json). A report older than six hours stops the pass. Each rule needs exactly one matching repository and workflow, an active workflow, no pending or running latest job and the specific finding in [`allowed()`](recovery.py). The retry time is the earliest another attempt is permitted. Collection waits for a pass after that time with a matching finding.

## Install once

Use the Linux host with the existing watchdog GitHub App installation. It needs Python 3.10 or newer with venv, systemd 249 or newer, git, outbound HTTPS and the existing App files under `/etc/coolcode-watchdog`. Keep the private key there. The App needs Actions write on `jsdyer/jsdyer.github.io` for the public pass summary and on each relevant tool repository for submissions. When upgrading from seven projects, check that the installation covers Beach Sheet, Bid Window, Document Trail and Wait Atlas. No provider keys or new server ports are needed.

Run these commands in Bash on the watchdog host. They do not display credentials. If a check fails, resolve it before installing.

```bash
systemctl is-active coolcode-watchdog.timer
systemctl --version | head -n 1
git --version
python3 --version
python3 -m venv --help >/dev/null
sudo test -s /etc/coolcode-watchdog/credential && sudo test -s /etc/coolcode-watchdog/auth.json && echo 'Watchdog files present'
```

If prerequisites are missing on Ubuntu 22.04 or newer, install them with `sudo apt-get update && sudo apt-get install -y git ca-certificates python3-venv`. On AlmaLinux 10 use `sudo dnf install -y git ca-certificates python3 python3-pip`.

Install the services from a new checkout, leaving existing working directories untouched. To install a particular reviewed release, replace `main` in the fetch command with its full commit ID.

```bash
(
  set -eu
  sudo -v
  systemctl is-active --quiet coolcode-watchdog.timer
  src=$(mktemp -d)
  trap 'rm -rf -- "$src"' EXIT
  git -C "$src" init -q
  git -C "$src" fetch --depth=1 https://github.com/jsdyer/jsdyer.github.io.git main
  git -C "$src" checkout FETCH_HEAD -- services/source-recovery services/refresh-watchdog
  sudo bash "$src/services/source-recovery/install.sh"
)
```

For an optional network test before installing, append `--check-only` to the `sudo bash` line. Add project IDs to limit the test, for example `--check-only bikecounts recallradar`. Omitting IDs tests all eleven projects. The test runs without App credentials, never sends a receipt and leaves the timers unchanged. Read the individual results even when the command exits successfully. Run the original block without the option to install or upgrade.

The installer checks each public adapter file against its pinned commit and SHA-256 in [manifest.json](manifest.json), stages a new version under `/opt/coolcode-source-versions`, and starts a first pass. It never executes arbitrary workflow code or follows the repositories' moving branches at runtime.

## Check the result

Installation starts a background pass. Check during the run and again after it finishes.

```bash
sudo python3 -I /opt/coolcode-source-checks/status.py
systemctl list-timers --all coolcode-watchdog.timer coolcode-source-checks.timer --no-pager
sudo journalctl -u coolcode-source-checks.service -u coolcode-source-send.service --since '1 hour ago' --no-pager -o cat
```

1. Look for **active enabled** for both timers. The original watchdog still checks schedules every five minutes. The separate collector runs at 02:21 and 14:21 UTC with up to three minutes of jitter.
2. The one-shot services show **activating** during work and usually **inactive** after a successful exit. The first pass can take several minutes. Repeat the status command until a new **Last completed source pass** appears. During a later run the summary still refers to the previous completed pass. The collector timeout is 45 minutes and the sender timeout is six minutes.
3. **attempted** means an adapter ran. **cooldown** waits for the printed retry time. **not_selected** means the monitor did not select that project this pass. The monitor report must be no older than six hours. Each project needs a specific unresolved finding and an active workflow with no current run. Previous results are dated separately. The report excludes credentials, receipt payloads and visitor information.
4. The collector logs `source_pass` with eligible, attempted, cooldown, collected and failed counts. Eligibility is measured before cooldowns. For example, six eligible and six in cooldown means zero fresh attempts. A successful service exit confirms the pass finished, even if every attempted source failed. The sender logs `no_receipts` for an empty queue, or `source_dispatch` for each submission. An empty queue leaves the individual tool permissions untested. The sender still requests a public summary on the homepage repository. Look for `source_summary` with status `requested`.
5. In [Admin → Update log](https://coolcode.ca/admin/#activity), select **History → VPS source checks** and click **Refresh history**. Inspect each latest run. Check [Tool outcomes](https://coolcode.ca/admin/#outcomes) for the actual published evidence after the next monitor pass. Older installations never sent pass summaries. If the summary is missing or over 14 hours old, inspect the two timers, local status and sender journal before drawing conclusions about a source.

To request another local pass, run `sudo systemctl start --no-block coolcode-source-checks.service`. This still respects cooldowns and can send real evidence. The sender starts automatically on successful completion. Do not start it separately or delete the state files to force retries.

## Diagnose a source from the VPS

The local status report shows the latest check time, a reason code for failures and the elapsed time for each attempt. An upgrade preserves previous attempts and their retry times. Older failures say **cause not recorded** until the next scheduled attempt. Upgrading the collector leaves the original watchdog in place.

If `/opt/coolcode-source-checks/probe.sh` is missing, your installed release covers each failure with the single code `unavailable_or_changed`. The old logs cannot distinguish a refused request from an invalid response. Use the install block above to upgrade only this secondary service. To test without upgrading, use the same block with `--check-only` and project IDs. A connection test describes the new request, never a past failure.

For a one-off connection and validation test, run the following command after installing a release that includes `probe.sh`. Use only the project IDs you need.

```bash
sudo bash /opt/coolcode-source-checks/probe.sh bikecounts langleychanges recallradar carecompass schoolcompass gamblingregulatorwatch
```

This makes real requests from the VPS as an isolated user. It does not read App credentials, submit evidence, touch the queue or change cooldowns. Use it sparingly and respect provider limits. Output appears in the terminal only. **Evidence ready for validation** means the local adapter succeeded. A normal scheduled pass still needs to submit the result and the receiver needs to validate it.

| Reason | What to check |
| --- | --- |
| `http_403`, `http_429`, `http_503` | The endpoint refused, limited or could not serve the request. Check published access guidance or availability. |
| `dns_failed`, `tls_failed`, `connection_failed` | Check name resolution, trusted certificates or network access. Keep TLS checks enabled. |
| `source_timeout`, `adapter_timeout` | An individual operation timed out or the complete adapter exceeded its 220-second limit. |
| `validation_failed`, `response_incomplete`, `receipt_too_large` | Review the source format, expected fields, completeness and receipt limits. |
| `dependency_missing`, `permission_denied`, `file_missing`, `local_io_error` | Inspect the local installation. The sandbox needs the installed adapters and a private temporary directory. |
| `adapter_error`, `adapter_terminated`, `memory_limit` | Inspect the adapter and systemd resource diagnostics. |

Only fixed categories and elapsed time cross the failure boundary. Exception messages, URLs, response bodies and headers stay out of the status report and journal. For sources with multiple checks, a complete failure can report the last underlying error. One accepted part can still leave other parts unresolved.

## Public pass history

The sender sends one fixed category per project to the [summary workflow](../../.github/workflows/source-pass.yml) after each completed pass, including passes with an empty queue. The categories appear in public GitHub run titles. The workflow has no repository token permissions. Admin reads the latest 14 successful first attempts from the watchdog App on main. A successful summary confirms receipt of the report. Each project has a separate workflow to validate evidence before publication.

A cooldown, a refusal, a rate limit, a timeout, a changed source requiring review and a submitted receipt are distinct outcomes. The category list contains no provider URLs, response text, timing measurements, receipt bodies, user data or credentials. The sender records a pending marker before dispatch so a restart cannot submit the same report twice. If GitHub gives an ambiguous result, check the workflow and journal. The next normal pass reports its own findings.

## Sources and retry limits

| Project | Selected source | Minimum hours between tries |
| --- | --- | ---: |
| Bike Counts | Vancouver bridge counts with separate weather coverage | 48 |
| Langley Changes | West Kelowna | 22 |
| Recall Radar | Child seat checks | 72 |
| Care Compass | Yukon and Nunavut | 22 |
| School Compass | Alberta schools | 22 |
| Gambling Regulator Watch | Michigan, Netherlands, Australia and selected Curaçao certificates | 48 |
| AbusePulse | Overdue CRTC report or failed index check without recent confirmation | 144 |
| Beach Sheet | Retained Metro Vancouver beach observations | 72 |
| Bid Window | Overdue procurement tribunal publication check | 72 |
| Document Trail | HTTP 403 on a reviewed CRTC document, confirmed in the error list | 22 |
| Wait Atlas | Retained Québec wait list | 72 |

Document Trail, Bid Window and Wait Atlas only advance a check for the expected edition after matching the reviewed evidence. A changed publication needs the normal import or review. A successful Québec check cannot clear a New Brunswick failure. Beach Sheet validates the Metro Vancouver history before accepting additions.

The collector runs without credentials. A different service receives a bounded queue, the last pass report and the existing watchdog App credentials. It checks both workflow states and active runs again before asking the fixed `vps-recovery.yml` on main to validate evidence. Collection attempts and dispatch results stay in the two services' state directories. No GitHub runner is installed on the VPS.

* `unavailable_or_changed` means the source failed or the adapter could not verify it. Check the official publication and adapter before changing any dates.
* `requested` means GitHub accepted the dispatch. Inspect the repository's recovery run, published evidence and next monitor result. Only validated evidence can advance the corresponding check. Old editions can remain current when nothing changed.
* `disabled` and `busy` skip a dispatch. A rejected dispatch warrants checking the App installation's repository selection and Actions permission.

A VPS can also receive a block, a stale document or a changed format. Respect access restrictions. Do not rotate addresses or bypass challenges. For an adapter change, review the producer and receiver together, update immutable pins and hashes, run the tests and reinstall.

To stop future source checks without changing the watchdog, run `sudo systemctl disable --now coolcode-source-checks.timer`. A pass already running can finish.

## Add a backup source

Start with one public feed that permits automated access. Identify the smallest result that lets the tool verify the source independently. For example, [Recall Radar](https://github.com/jsdyer/recallradar/blob/main/scripts/vps_recovery.py) sends six document digests. If any notice changes, the receiver leaves the previous check date alone so a maintainer can review the change.

1. **In the tool repository**, implement `scripts/vps_recovery.py`. Its `collect()` function uses fixed public endpoints, validates the response and returns a nonempty JSON object. The VPS runs each adapter in isolation for up to 220 seconds. The entire receipt must fit within 2,000,000 bytes of JSON and 60,000 characters after gzip and Base64. Keep credentials and personal data out of it.
2. **Validate on GitHub.** Use the [receipt reader](https://github.com/jsdyer/recallradar/blob/main/scripts/vps_receipt.py) and [receiver workflow](https://github.com/jsdyer/recallradar/blob/main/.github/workflows/vps-recovery.yml) as examples. Limit `.github/workflows/vps-recovery.yml` to a fresh watchdog App dispatch on `main`. Have `apply(evidence, checked_at)` check scope, completeness and freshness against the current files. Test missing, changed, old and malformed evidence. Publish only validated changes. Confirm the App has Actions write access to this repository.
3. **Pin the reviewed code.** After publishing the tool changes, list the full tool commit ID and the SHA-256 of each required Python or JSON file in [manifest.json](manifest.json). In the tool checkout, `git rev-parse HEAD` gives the revision and `git show HEAD:scripts/vps_recovery.py | sha256sum` hashes the committed adapter. Repeat for every dependency that the VPS needs. The installer fetches only listed files.
4. **Select the finding.** In [recovery.py](recovery.py), set the normal workflow filename and minimum retry hours in `POLICY`. Match the relevant stale check or retained area in `allowed()` against a real Tool outcomes row. Keep unrelated failures out. An additional feed in the same workflow can reuse its existing adapter and receiver. The current policy supports one normal workflow and one cooldown per repository. A second independent workflow in that repository needs a change to how the collector identifies jobs.
5. **Check coverage.** For a new repository, add its name to [local status](status.py) and [Admin history](../../admin/source-history.mjs). Update the table above, the [Admin guide](../../docs/site-administration.md) and the receiver counts in the [browser](../../tests/report_browser.py) and [history](../../tests/admin-source-history.test.mjs) tests. Preserve the v1 project order for old reports. Version the sender, summary workflow and Admin parser together when adding a project. Check that the full pass still fits the 45-minute timeout. Add positive and negative selection cases in [test_policy.py](test_policy.py).

From the homepage repository root in a virtual environment with the [watchdog requirements](../refresh-watchdog/requirements.txt) installed, run the offline checks before publishing the collector release.

```bash
python3 -m unittest discover -s services/source-recovery -v
node --test tests/admin-source-history.test.mjs
bash -n services/source-recovery/install.sh
```

### Roll out the reviewed collector on AlmaLinux

Use the [install block](#install-once) with the full **homepage** commit ID in place of `main`. First append `--check-only recallradar` to the installer line, substituting the project ID under review. The installer verifies every pin, then probes only the selected project. This test makes real source requests and discards the staged release. It leaves the installed versions and cooldowns unchanged.

For the upgrade, run the same block from the same commit without `--check-only` or any project IDs. This replaces the secondary collector and starts a normal pass with the saved retry history. Leave the original watchdog installed. [Check the result](#check-the-result) and compare the installed pins with the reviewed manifest using `python3 -m json.tool /opt/coolcode-source-checks/manifest.json`. A new GitHub commit alone never changes executable code on the VPS.
