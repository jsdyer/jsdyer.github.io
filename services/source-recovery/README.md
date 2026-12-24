# Optional public source checks on the watchdog VPS

The [refresh watchdog](../refresh-watchdog/README.md) asks GitHub to run overdue workflows. Those jobs still connect from GitHub. These separate services let the VPS try a public source when GitHub cannot retrieve it. They leave the existing watchdog and GitHub schedules in place.

## Install once

Use the Linux host with the existing watchdog GitHub App installation. It needs Python 3.10 or newer with venv, systemd 249 or newer, git, outbound HTTPS and the existing App files under `/etc/coolcode-watchdog`. Keep the private key there. The App needs Actions write on the relevant repositories. No provider keys or new server ports are needed.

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

For an optional network test before installing, append `--check-only` to the `sudo bash` line. Add project IDs to limit the test, for example `--check-only bikecounts recallradar`. Omitting IDs tests all seven sources. The test runs without App credentials, never sends a receipt and leaves the timers unchanged. Read the individual results even when the command exits successfully. Run the original block without the option to install or upgrade.

The installer checks each public adapter file against its pinned commit and SHA-256 in [manifest.json](manifest.json), stages a new version under `/opt/coolcode-source-versions`, and starts a first pass. It never executes arbitrary workflow code or follows the repositories' moving branches at runtime.

## Check the result

Installation starts a background pass. Check during the run and again after it finishes.

```bash
sudo python3 -I /opt/coolcode-source-checks/status.py
systemctl list-timers --all coolcode-watchdog.timer coolcode-source-checks.timer --no-pager
sudo journalctl -u coolcode-source-checks.service -u coolcode-source-send.service --since '1 hour ago' --no-pager -o cat
```

1. Look for **active enabled** for both timers. The original watchdog still checks schedules every five minutes. The separate collector runs at 02:21 and 14:21 UTC with up to three minutes of jitter.
2. The one-shot services show **activating** during work and usually **inactive** after a successful exit. The first pass can take several minutes. Repeat the status command until a new **Last completed source pass** appears. During a later run the summary still refers to the previous completed pass. The collector timeout is 31 minutes and the sender timeout is six minutes.
3. **attempted** means an adapter ran. **cooldown** waits for the printed retry time. **not_selected** means the monitor did not select that project this pass. The monitor report must be no older than six hours. Each project needs a specific unresolved finding and an active workflow with no current run. Previous results are dated separately. The report excludes credentials, receipt payloads and visitor information.
4. The collector logs `source_pass` with eligible, attempted, cooldown, collected and failed counts. Eligibility is measured before cooldowns. For example, six eligible and six in cooldown means zero fresh attempts. A successful service exit confirms the pass finished, even if every attempted source failed. The sender logs `no_receipts` for an empty queue, or `source_dispatch` for each submission. An empty queue leaves App permissions untested.
5. In [Admin → Update log](https://coolcode.ca/admin/#activity), select **History → VPS source checks** and click **Refresh history**. Inspect each latest run. Check [Tool outcomes](https://coolcode.ca/admin/#outcomes) for the actual published evidence after the next monitor pass. Only the local status and journal can confirm a pass that sent nothing.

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

## Sources and retry limits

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
