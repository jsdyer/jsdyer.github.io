# Reporting upgrades and recovery

Use the root shell on the reporting VPS. Work from a freshly extracted release
with the four sibling service directories `reporting-vps`, `analytics-vps`,
`cloudflare-visitor` and `preview-counter`. The Node image includes the generated
visitor and counter code. Rebuild it when that code changes.

The [Visitor API hostname change](../cloudflare-visitor/README.md#visitor-api-hostnames)
also changes the upstream poll URL embedded in the reporting image. An older
container can keep refreshing via `workers.dev` after the website switches.
Record the upgrade time in UTC when comparing calls to the two addresses.
Keep the Apache hostname, reporting keys and databases in place.

## Upgrade a running receiver

Use this procedure only for releases compatible with the current database
schema, delivery protocol, Apache configuration and secrets. Finish the D1
handoff first. Reserve a quiet window. Apache may return 503 while Docker
replaces the process. Updated browsers can retry through the [encrypted emergency queue](OPERATIONS.md).
Older tabs, closed browsers and unavailable or full queues can still lose events.

From the **new** release's `reporting-vps` directory, run

```bash
python3 -I /opt/coolcode-reporting/cutover.py status
bash upgrade.sh intake.coolcode.ca
python3 -I /opt/coolcode-reporting/cutover.py probe
python3 -I /opt/coolcode-reporting/check_direct.py
python3 -I /opt/coolcode-reporting/cutover.py status
python3 -I /opt/coolcode-reporting/robotwatch.py --minutes 60
```

The [private RobotWatch meter](OPERATIONS.md#robotwatch-on-the-vps) starts with the new receiver. Allow two complete minutes before checking coverage. Older Worker samples may already be present. No new credentials, Worker deployment or firewall changes are needed for this meter.

The upgrade checks the existing image and container labels, prepares the image,
checks both signing keys over HTTPS and requests a backup from the running
process. It verifies the SQLite files, drained inbox and key fingerprints
before stopping the old receiver. It keeps a root-only copy under
`/var/backups/coolcode-reporting/upgrade-*`. Only complete directories with a
`complete` marker are usable. Repeating the same release checks the installation
without replacing the receiver.

The public poll release adds a read-only `/poll` route on `intake.coolcode.ca`.
The installer upgrades only an exact copy of the previous managed route file,
checks Apache syntax, gracefully reloads Apache and verifies reporting HTTPS.
If verification fails, it restores the original file. Custom files are left
untouched for manual review. The poll route needs outbound HTTPS to the
public Visitor Worker. It uses no new credentials or timers. A previous
container without this route can return 404, which sends browsers to the
original poll service until the upgrade completes.

The new process must serve loopback and HTTPS health, pass both signed probes
and publish a fresh live status. On failure, the script restarts the prior
container with the **current** data, retaining deliveries since the snapshot.
It never reverts the databases or edits Worker settings. After success it
removes the old stopped container and retains its image. Confirm `live`,
`pending=0` and `error=none`. A power failure or Docker daemon outage can
interrupt automatic recovery. Inspect `docker ps -a --filter name=coolcode-reporting`
and the private status file before restarting a previous container. Never run
two receivers against the same data directory.

## Make a private restore point

Keep an encrypted off-host copy of the complete snapshot, the full
`/etc/coolcode-reporting` directory including `runtime/reach` if enabled, and the
matching release revision. Also preserve the original seed and marker in
`/var/backups/coolcode-reporting` for audits. Keep credentials out of Git and
shell history. A database copy alone cannot recover the encrypted inbox or
the Worker signing keys. Preserve the frozen operations import with its
receipt in `/var/backups/coolcode-reporting/operations/frozen-*` too.
The commands below make a local archive only. The [optional encrypted
publisher](../remote-backup/README.md) can send all three databases to
a second Linux machine.

```bash
(
  set -euo pipefail
  umask 077
  snapshot=$(docker exec coolcode-reporting node server.mjs backup)
  python3 -I /opt/coolcode-reporting/maintenance.py archive "$snapshot"
)
```

Copy the reported archive and private configuration to your encrypted
off-host backup. Restore-test them before reformatting. The original
`/var/lib/coolcode-reporting/backup-*` snapshot and its verified private copy
both consume disk space. Monitor retention on the VPS.

## Restore a complete snapshot on an empty VPS

Recovery stops at the backup time. For a planned move, keep the old VPS intact
and arrange a single-writer handoff before changing DNS. Do not send traffic
to both independent copies. A live snapshot alone cannot transfer events
accepted afterwards.

Prepare Docker, Apache, TLS and the same service release. Restore the matching
private configuration first to `/etc/coolcode-reporting` including its runtime
subdirectory. Place the verified snapshot in `/root/reporting-snapshot` with
its `complete` marker. The following assumes a fresh host with no existing
reporting service user, group, container or state directory. It corrects
numeric ownership for the new host. Run from the matching `reporting-vps` directory.

```bash
(
  set -euo pipefail
  umask 077
  account=coolcode-reporting
  config=/etc/$account
  data=/var/lib/$account
  snapshot=/root/reporting-snapshot
  test ! -e "$data" && test ! -L "$data" || exit 1
  test -d "$config/runtime"
  test -f "$config/inbox"
  test -f "$config/visitor"
  test -f "$config/robot"
  # A two-database backup predates the move of Admin, polls and HTTP history.
  test -f "$snapshot/operations.sqlite"
  test -f "$snapshot/operations.sqlite.checked.json"
  python3 -I maintenance.py verify "$snapshot"
  groupadd --system "$account"
  useradd --system --gid "$account" --home-dir "$data" --no-create-home --shell /sbin/nologin "$account"
  chown root:root "$config" "$config"/{visitor,robot,inbox}
  chmod 0700 "$config"
  chmod 0600 "$config"/{visitor,robot,inbox}
  chown "$account:$account" "$config/runtime"
  chmod 0700 "$config/runtime"
  for key in visitor robot inbox reach; do
    path="$config/runtime/$key"
    if test -f "$path"; then
      chown "$account:$account" "$path"
      chmod 0400 "$path"
    fi
  done
  install -d -m 0700 -o "$account" -g "$account" "$data"
  files=(inbox.sqlite reports.sqlite ready.sqlite.checked.json reach.sha256
         operations.sqlite operations.sqlite.checked.json)
  for file in "${files[@]}"; do
    if test "$file" = reach.sha256 && test ! -f "$snapshot/$file"; then continue; fi
    install -m 0600 -o "$account" -g "$account" "$snapshot/$file" "$data/$file"
  done
  bash install.sh intake.coolcode.ca
  python3 -I /opt/coolcode-reporting/cutover.py probe
  python3 -I /opt/coolcode-reporting/cutover.py status
  python3 -I /opt/coolcode-reporting/db_status.py --check
)
```

After the operations switch a complete restore requires both `operations.sqlite` and `operations.sqlite.checked.json`. Check for both files in the verified archive before running this block. A pre-switch archive alone cannot restore polls, Admin or edge history.

Public probes must resolve to the intended VPS. Verify routing separately
when moving DNS. Keep the old host and backup until fresh traffic and counts
have been checked. Do not run `finish` or re-import D1 over a restored live copy.
