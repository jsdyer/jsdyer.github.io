# Rebuilding the CoolCode VPS

Restore the [complete SQLite backup](../services/reporting-vps/UPGRADE.md), including the inbox and receipts. After the [reporting database transition](retire-reporting-d1.md), the same snapshot must also include `operations.sqlite` and `operations.sqlite.checked.json`. Recheck a live API poll and the latest HTTP history tick before resuming scheduled work. The [direct VPS handoff](../services/reporting-vps/README.md) records the original migration. Leave the old comparison timer disabled.

Move the reporting origin behind `intake.coolcode.ca` only after testing the replacement. Keep both [Visitor API hostnames](../services/cloudflare-visitor/README.md#visitor-api-hostnames) on the existing Worker. The emergency endpoint at `api.coolcode.ca/event-backup` needs to stay reachable throughout a VPS move. Preserve signing keys. Check both queues after the move and confirm the scheduled Worker can deliver any backlog to the restored receiver.

**Before erasing a host, restore its private state elsewhere and test the replacement.** A spare VPS or an isolated restore VM provides a way back. A snapshot on the only disk scheduled for reformatting cannot do that. Rehearse with outbound jobs and external publication disabled. Never post credentials, private reports, configuration archives or database files to GitHub, issue trackers or chat.

This guide covers the scheduler, optional source recovery and separate tool services. The [historical mirror](../services/analytics-vps/README.md) is optional. The [encrypted backup publisher](../services/remote-backup/README.md) can transfer the three live reporting databases and their recovery files. Back up the other VPS volumes, watchdog retry history, GitHub App key, DNS zone and web server configuration separately. See the [service diagram](architecture.md) and [copying CoolCode](copying-coolcode.md).

## 1. Identify the old host's actual workloads

Start with read-only inventory on the **old host**. Keep the results private. Run container checks under the original deployment account, including any rootless accounts.

```bash
# From the reviewed hub checkout
sudo bash services/analytics-vps/inventory.sh
hostnamectl
findmnt --real
df -h
systemctl list-timers --all --no-pager
systemctl list-unit-files --type=service --state=enabled --no-pager
systemctl list-units --type=service --state=running --no-pager
sudo ss -lntup
sudo ls -ld /etc/coolcode-* /opt/coolcode-* /var/lib/coolcode-*
if command -v docker >/dev/null; then
  docker compose ls --all
  docker ps -a --format '{{.Names}}  {{.Image}}  {{.Status}}'
  docker volume ls
fi
if command -v podman >/dev/null; then
  podman ps -a
  podman volume ls
fi
```

Check user timers, scheduled jobs, unmanaged scripts, mounted storage, proxy virtual hosts, TLS renewal, SSH and recovery-console access, firewalls, DNS and IP allowlists. Save the installed releases, local changes, private configuration, persistent data and restore procedure for each workload. Any unrelated web application, mail service or other database on this machine needs its own verified backup. The repository cannot prove which host runs which service.

| Component | Rebuild source | State to protect separately |
| --- | --- | --- |
| Five-minute scheduler | [Watchdog](../services/refresh-watchdog/README.md) | `/etc/coolcode-watchdog/` with the App key, IDs, heartbeat and local defaults. `/var/lib/coolcode-watchdog/` with retry state, targets and reports |
| Optional direct collection | [Source recovery](../services/source-recovery/README.md) and its pinned adapter manifest | `/var/lib/coolcode-source-checks/` and `/var/lib/coolcode-source-send/` together, including cooldowns, bounded queue and dispatch records |
| Live reporting | [Restore the reporting service](../services/reporting-vps/UPGRADE.md#restore-a-complete-snapshot-on-an-empty-vps) | Keep the verified reports, inbox and post-transition operations files, their receipts, frozen operations baseline and reach fingerprint, the entire private `/etc/coolcode-reporting` tree, original frozen seed and release revision. Restore the dedicated HTTPS host and proxy settings. Check `SQLITE_TMPDIR=/data` and free space. |
| Outage queue status, if used | [Check the remote queue](../services/reporting-vps/OPERATIONS.md#an-outage) | Securely restore the owner-managed D1 Read configuration at `/etc/coolcode-analytics/cloudflare` with root-only permissions. The default command selects `coolcode-outage`. The reporting service can run without this diagnostic credential. |
| Historical comparison mirror, if retained | [Historical mirror](../services/analytics-vps/README.md) | Keep the stopped mirror files and checkpoints as an offline archive. Leave the timer disabled. |
| Harbour Now, if hosted here | [Harbour Now deployment guide](https://github.com/jsdyer/harbournow/blob/main/docs/VPS.md) | Compose revision, project name, private `.env`, harbour configuration and overrides, full `/data` volume, reverse proxy and TLS configuration |
| Optional Browser Receipt observer | [Optional DNS server](https://github.com/jsdyer/browserreceipt/tree/main/optional-dns) | Only if actually deployed, document the delegated subzone, nameserver addresses, HTTPS proxy, local service and TCP/UDP 53 rules. Its short-lived observations expire in RAM. Do not add DNS listeners for a standard rebuild. |

On a shared host, check for other databases, virtual hosts and scheduled tasks. For example, a MariaDB installation needs its own consistent backup and restore test, including grants and scheduled events. Verify which web server owns each listener and preserve any PHP pool configuration and uploads. Check bind mounts as well as named Docker volumes. Confirm remote access on the replacement before retiring the original host.

The watchdog requests overdue **GitHub Actions runs**. The separate optional collector fetches selected public evidence at 02:21 and 14:21 UTC with jitter, then hands a bounded queue to a separate sender with GitHub App access. Both are independent of Harbour Now's live AIS feed and of website traffic collection. [Robot Watch](https://github.com/jsdyer/robotwatch) collection on Cloudflare and GitHub publication continue independently of these timers.

## 2. Stage a clean replacement

Use an empty working directory on the **new host**. These installers expect Python 3.10 or later with venv and pip, Git, CA certificates and systemd 249 or later for the combined setup. Use the reviewed hub revision, recorded in your change log. On AlmaLinux 10 the documented base packages are `sudo dnf install -y git ca-certificates python3 python3-pip`. For Harbour Now also prepare Docker Engine with Compose, outbound HTTPS/WSS, and the existing HTTPS proxy configuration.

```bash
git clone https://github.com/jsdyer/jsdyer.github.io.git coolcode-hub
cd coolcode-hub
git rev-parse HEAD
python3 -c 'import sys, venv; assert sys.version_info >= (3,10)'
systemctl --version | head -1
bash -n services/refresh-watchdog/install.sh
bash -n services/source-recovery/install.sh
```

Compare the revision with the reviewed one before running any installer. Use `git checkout --detach` with that commit ID if needed. Rebuild the virtual environments on the destination. The source recovery installer downloads its pinned packages and adapters. Its optional `--check-only bikecounts` mode issues a real public network request without touching the live queue or dispatching a workflow.

## 3. Move the timers once

Only do this when ready for handoff. The example assumes both timers are installed. If the source collector has never been installed, omit its services, state, checks and installer throughout. Use a fresh private directory on an **encrypted off-host backup volume** mounted at `/mnt/coolcode-handoff` on one host at a time. Adapt the path for your storage. Never run a reformat while the backup volume is attached.

On the **old host**, disable future activations, then allow in-flight jobs and the follow-on sender to finish. If a service failed, inspect its latest report and GitHub receiver status before proceeding. A queued dispatch with an uncertain result must be reconciled before resubmission. The next collector pass replaces its queue.

```bash
sudo bash -euo pipefail <<'BASH'
mountpoint -q /mnt/coolcode-handoff
test ! -e /mnt/coolcode-handoff/timers
for dir in /etc/coolcode-watchdog /var/lib/coolcode-{watchdog,source-checks,source-send}; do
  test -d "$dir"
done
systemctl disable --now coolcode-source-checks.timer coolcode-watchdog.timer
for unit in coolcode-watchdog.service coolcode-source-checks.service coolcode-source-send.service; do
  while systemctl show -p ActiveState --value "$unit" | grep -Eq '^(activating|active|deactivating|reloading)$'; do
    sleep 5
  done
  test "$(systemctl show -p Result --value "$unit")" = success
done
umask 077
mkdir /mnt/coolcode-handoff/timers
cd /mnt/coolcode-handoff/timers
tar -C /etc -cf config.tar coolcode-watchdog
for unit in coolcode-watchdog coolcode-source-checks coolcode-source-send; do
  tar -C "/var/lib/$unit" -cf "$unit.tar" .
done
sha256sum *.tar > SHA256SUMS
sha256sum -c SHA256SUMS
BASH
```

The archive command enters each systemd state directory explicitly because `DynamicUser` may expose it through a symlink. Keep the **old timers disabled** throughout validation. If this step fails, the host remains intact. Check the timer state before deciding whether to resume the original host.

On the **new host**, mount the verified backup privately. Run from `coolcode-hub`. These restore commands deliberately stop if a service or its files are already present. Extract only the trusted archives you just made. Restore local service overrides separately after reviewing their paths and user IDs.

```bash
(
set -euo pipefail
sudo bash -euo pipefail <<'BASH'
mountpoint -q /mnt/coolcode-handoff
cd /mnt/coolcode-handoff/timers
sha256sum -c SHA256SUMS
test ! -e /etc/coolcode-watchdog
for unit in coolcode-watchdog coolcode-source-checks coolcode-source-send; do
  for suffix in service timer; do
    test "$(systemctl show -p LoadState --value "$unit.$suffix")" = not-found
  done
  test ! -e "/var/lib/$unit"
  test ! -L "/var/lib/$unit"
  test ! -e "/var/lib/private/$unit"
done
tar -C /etc -xf config.tar --no-same-owner
chmod 700 /etc/coolcode-watchdog
chmod 600 /etc/coolcode-watchdog/{auth.json,credential,heartbeat-url,targets.json}
for unit in coolcode-watchdog coolcode-source-checks coolcode-source-send; do
  cat "$unit.tar" | systemd-run --quiet --wait --collect --pipe \
    -p DynamicUser=yes -p "User=$unit" -p "StateDirectory=$unit" -p StateDirectoryMode=0700 \
    /usr/bin/tar --no-same-owner -C "/var/lib/$unit" -xf -
done
if command -v restorecon >/dev/null; then restorecon -R /etc/coolcode-watchdog; fi
BASH
sudo bash services/refresh-watchdog/install.sh --no-start
)
```

The watchdog installer keeps existing credentials and defaults. Confirm the GitHub App still has repository access and the restored cooldowns and last dispatches agree with the old host. The optional source sender requires the App. **The normal source recovery installer enables its timer and immediately starts a pass.** Only run it when the old collectors are quiet and this host is ready to send.

```bash
(
set -euo pipefail
sudo systemctl enable --now coolcode-watchdog.timer
sudo systemctl start --no-block coolcode-watchdog.service
sudo bash services/source-recovery/install.sh
systemctl list-timers --all coolcode-watchdog.timer coolcode-source-checks.timer --no-pager
sudo python3 -I /opt/coolcode-source-checks/status.py
sudo journalctl -u coolcode-watchdog.service -u coolcode-source-checks.service -u coolcode-source-send.service -n 40 --no-pager
)
```

Wait for a fresh completion on both services. Compare UTC timestamps and the public source pass in Admin with GitHub receiver runs. A heartbeat only confirms execution. Individual collectors can still fail. For rollback, disable both new timers and drain jobs first. Reconcile the latest cooldowns and sender markers, including already accepted GitHub requests, before re-enabling the old timers.

## 4. Protect Harbour Now separately

Only use this section if Harbour Now is actually on the machine. In the **old Compose project directory** as the original deployment user, identify the exact revision, project and live mount before copying anything.

```bash
git rev-parse HEAD
git status --short
docker compose ps
docker inspect --format '{{index .Config.Labels "com.docker.compose.project"}}' "$(docker compose ps -q harbournow)"
docker inspect --format '{{range .Mounts}}{{println .Destination .Type .Name}}{{end}}' "$(docker compose ps -q harbournow)"
curl -fsS http://127.0.0.1:8090/api/v1/health
```

Use the [online SQLite backup procedure](https://github.com/jsdyer/harbournow/blob/main/docs/VPS.md#back-up-sqlite) to rehearse a restore. Preserve `.env`, configuration and Compose overrides in private encrypted storage alongside the data. Recreate the same project name and reviewed source revision on the new host and run `docker compose build harbournow` without starting it. Confirm the expected volume and all files reside under `/data` or back up custom mounts separately. Keep the Open Waters database and the old AISStream database distinct. The original provider retention rules still apply.

For the final copy, the following commands assume the standard local named volume and `tar` inside the reviewed image. A stopped volume copy preserves the database and WAL together. Live radio observations missed during the pause cannot be replayed. Prepare the new host and minimize the delay. Never use `docker compose down -v`.

```bash
# Old Compose directory, using the same private backup mount
(
  set -euo pipefail
  sudo -v
  mountpoint -q /mnt/coolcode-handoff
  sudo test ! -e /mnt/coolcode-handoff/harbour.tar
  docker compose exec -T harbournow tar --version
  docker compose stop harbournow
  docker compose run --rm --no-deps -T --entrypoint tar harbournow -C /data -cf - . |
    sudo sh -c 'umask 077 && cat > /mnt/coolcode-handoff/harbour.tar'
  sudo sh -ec 'cd /mnt/coolcode-handoff && tar -tf harbour.tar >/dev/null && sha256sum harbour.tar > harbour.sha256'
)
```

After moving the encrypted backup to the **new host**, run this from the matching Compose project. Restore only to a new, empty volume. Confirm the expected filenames and the historical coverage for your deployment before starting the live collector.

```bash
(
  set -euo pipefail
  sudo -v
  mountpoint -q /mnt/coolcode-handoff
  sudo sh -ec 'cd /mnt/coolcode-handoff && sha256sum -c harbour.sha256'
  docker compose run --rm --no-deps -T --entrypoint python harbournow -c \
    'from pathlib import Path; assert not any(Path("/data").iterdir()), "Volume already populated"'
  sudo cat /mnt/coolcode-handoff/harbour.tar |
    docker compose run --rm --no-deps -T --entrypoint tar harbournow --no-same-owner -C /data -xf -
  docker compose run --rm --no-deps -T --entrypoint python harbournow -c '
from pathlib import Path
import sqlite3
files = list(Path("/data").rglob("*.sqlite"))
assert files, "Check configured database paths"
for path in files:
    db = sqlite3.connect(path.as_uri() + "?mode=ro", uri=True)
    assert db.execute("PRAGMA integrity_check").fetchall() == [("ok",)]
    print(path.name, "OK")
    db.close()'
)
```

When ready, start `docker compose up -d harbournow`, inspect `docker compose ps` and repeat the local health check. Confirm the configured provider, connection, subscription and recent observation timestamps. Check the public health endpoint through the original HTTPS proxy, port 8090 bound only to loopback, and verify the [Harbour Now page](https://coolcode.ca/harbournow/) loads both harbours. A working map alone cannot confirm new observations. If reverting after the new service has received data, preserve its newer observations first.

## 5. Release the old host only after acceptance

Record the tested revision, timer ownership, last successful checks, restored database coverage, DNS/proxy validation, credential recovery and any acknowledged gaps in a private change log. Verify off-host recovery for analytics and every unrelated application before reformatting. Keep the old host or a tested, independently recoverable image through the rollback window. Retire old credentials and raw copies according to their retention requirements. No commands in this guide erase the old host.
