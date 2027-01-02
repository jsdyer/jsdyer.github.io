# Optional recovery copy on a second Linux machine

A Linux box in Langley, a NAS with a private Linux shell, or another server can
pull the latest encrypted reporting backup. This is independent of live intake,
Cloudflare, D1 and the outage queue. It uses no database port. It cannot take
traffic or recover deliveries newer than the snapshot.

The VPS publishes **one** encrypted file. Each successful pull keeps a separate
copy on the other machine. No timer, service restart or deletion policy is
installed. The VPS needs Python 3.10+, Docker and OpenSSL 3. The second machine
needs Python 3.10+, OpenSSH and a local filesystem supporting hard links.
Use ordinary OpenSSH over an existing private route, such as Tailscale with
OpenSSH handling this connection. Tailscale SSH uses its own authorization.
Do not expose a new public port or use a general-purpose root SSH key.

Run from the same checked-out release's `services/remote-backup` directory on
each host. Test on a Linux machine with OpenSSL 3 using `python3 -IB test_remote.py`.
Run the test in a checkout containing the adjacent `reporting-vps` and
`analytics-vps` directories. It uses throwaway local fixtures and never
contacts either host. The test decrypts a copy and verifies that settings
saved after migration survive independently of the original import.

**Already using this add-on?** The publisher installed before the January
database move exports only two databases. From this release’s
`services/remote-backup` directory, run the following once as root on the VPS.
The SSH setup, existing keys and pull client can stay in place.

```bash
(
  set -eu
  test -f /etc/coolcode-export/recipient.pem
  test -f /opt/coolcode-reporting/retire.py
  python3 -IB test_remote.py
  install -o root -g root -m 0600 remote.py /etc/coolcode-export/remote.py
)
```

Then repeat steps 4–6. Older exports retain their original contents.

## 1. Create the recovery key yourself on a trusted workstation

Use a private terminal. Save the prompted passphrase in your password manager.
Keep two protected offline copies of both files and the passphrase separately.
Only send the public `recipient.pem` to the VPS, placing it at
`/root/recipient.pem` via your existing admin connection. Never upload the
private key to GitHub, the VPS, the backup machine or chat.

```bash
set -eu
umask 077
mkdir -m 700 "$HOME/coolcode-recovery"
cd "$HOME/coolcode-recovery"
openssl req -x509 -newkey rsa:3072 -days 3650 -subj /CN=CoolCode-Recovery \
  -keyout recovery.key -out recipient.pem
openssl x509 -in recipient.pem -noout -fingerprint -sha256
```

## 2. Prepare the second Linux machine

Run as the user who will keep the backups. Enter the VPS private IP when
prompted. Choose a passphrase for the separate SSH key and load it into your
SSH agent before pulling. This key can only retrieve encrypted copies.

```bash
set -eu
umask 077
install -d -m 700 "$HOME/.ssh" "$HOME/coolcode-vault" "$HOME/coolcode-pull"
install -m 600 remote.py "$HOME/coolcode-pull/"
read -rp 'VPS private IPv4 address  ' vps
python3 -I -c 'import ipaddress,sys; ipaddress.IPv4Address(sys.argv[1])' "$vps"
sed "s/REPLACE_WITH_VPS_PRIVATE_IP/$vps/" ssh.conf.example > "$HOME/coolcode-pull/ssh.conf"
test ! -e "$HOME/.ssh/coolcode-fetch"
ssh-keygen -t ed25519 -f "$HOME/.ssh/coolcode-fetch" -C coolcode-fetch
cat "$HOME/.ssh/coolcode-fetch.pub"
```

## 3. Authorize only the encrypted file on the VPS

As root, compare the certificate fingerprint to step 1 **before continuing**.
The next block is for a new, dedicated account. Supply the **second machine's**
private source IPv4 address as seen by the VPS and its full SSH public key.

```bash
openssl x509 -in /root/recipient.pem -noout -fingerprint -sha256
```

```bash
(
  set -euo pipefail
  umask 077
  read -rp 'Backup host private IPv4 address  ' peer
  python3 -I -c 'import ipaddress,sys; ipaddress.IPv4Address(sys.argv[1])' "$peer"
  read -rp 'Backup host SSH public key  ' kind key comment
  [[ $kind == ssh-ed25519 && $key =~ ^[A-Za-z0-9+/]+=*$ ]]
  printf '%s %s\n' "$kind" "$key" | ssh-keygen -lf -
  home=/home/coolcode-fetch
  test ! -e "$home"
  useradd --system --user-group --no-create-home --home-dir "$home" --shell /bin/sh coolcode-fetch
  install -d -m 0755 -o root -g root "$home" "$home/.ssh"
  printf 'from="%s",restrict,command="/usr/bin/cat /var/lib/coolcode-export/latest" %s %s\n' \
    "$peer" "$kind" "$key" > "$home/.ssh/authorized_keys"
  chmod 0644 "$home/.ssh/authorized_keys"
  if command -v restorecon >/dev/null; then restorecon -R "$home"; fi
  install -d -m 0750 -o root -g coolcode-fetch /var/lib/coolcode-export
  install -d -m 0700 /etc/coolcode-export
  install -m 0600 /root/recipient.pem remote.py /etc/coolcode-export/
  awk '{print "coolcode-export", $1, $2}' /etc/ssh/ssh_host_ed25519_key.pub
)
```

The last line is the VPS host key from your trusted session. Copy it to the
second machine in step 5. Leave password login disabled for this account.
No other login method or SSH key should grant it access.

## 4. Publish a fresh copy from the VPS

Use the full 40-character Git commit of the **running reporting release**.
Avoid simultaneous upgrades and key changes. As root, run the following after
each desired backup. To reuse an existing verified `upgrade-*` directory, run
only the final command with its absolute path and matching revision.

```bash
(
  set -euo pipefail
  umask 077
  read -rp 'Installed reporting release commit  ' rev
  cd /opt/coolcode-reporting
  python3 -I maintenance.py live
  snapshot=$(docker exec coolcode-reporting node server.mjs backup)
  result=$(python3 -I maintenance.py archive "$snapshot")
  printf '%s\n' "$result"
  python3 -I /etc/coolcode-export/remote.py publish "${result##* }" "$rev"
)
```

The publisher checks the SQLite files, import receipts and key fingerprints.
After activation it requires both `operations.sqlite` and
`operations.sqlite.checked.json` alongside `reports.sqlite` and `inbox.sqlite`.
It refuses incomplete or pre-switch snapshots on an upgraded host. Use a fresh
`maintenance.py archive` snapshot. The separate `retire.py backup` output covers
only operations.

The publisher streams the snapshot, reporting credentials, original seed,
matching frozen operations baseline when available and revision into OpenSSL
CMS with AES-256-GCM and RSA-OAEP. The operations receipt identifies the
frozen baseline. The running database contains subsequent changes and has
its own integrity check. A missing historical baseline produces a warning
and allows publication of the live restore point. Preserve a separate verified
copy of that baseline for the [migration audit](../../docs/retire-reporting-d1.md).
A damaged or mismatched baseline stops publication.
It replaces the previous **staged ciphertext** only after encryption succeeds.
It keeps the original private local backups. Save the printed SHA-256 separately.
The archive excludes unrelated services, Cloudflare account credentials, DNS,
TLS and the historical D1 mirror. Keep the matching source release available.

## 5. Pull from the second machine

Pin the full `coolcode-export ssh-ed25519 ...` line from step 3 once.

```bash
umask 077
read -rp 'VPS host key line  ' hostkey
printf '%s\n' "$hostkey" > "$HOME/.ssh/coolcode-host"
ssh-keygen -lf "$HOME/.ssh/coolcode-host"
if [ -z "${SSH_AUTH_SOCK:-}" ]; then eval "$(ssh-agent -s)"; fi
ssh-add "$HOME/.ssh/coolcode-fetch"
```

Repeat after each publish. A scheduled pull also needs access to the loaded
key in the user agent. Pulling repeatedly never creates a fresh VPS snapshot.

```bash
python3 -I "$HOME/coolcode-pull/remote.py" pull \
  "$HOME/coolcode-pull/ssh.conf" "$HOME/coolcode-vault"
du -sh "$HOME/coolcode-vault"
```

The filename includes snapshot UTC time and verified SHA-256. Repeating a pull
checks the existing copy. A failed transfer never replaces it. Pull before the
next publish to retain every generation. Keep all copies by default. Review
space on both hosts regularly and prune manually only after testing recovery.
For stronger isolation, use read-only filesystem snapshots on the second host.

## 6. Test recovery before relying on it

Bring a saved `.tar.cms` file back to your trusted workstation. From the private
directory in step 1, use the SHA-256 recorded at publication. Encryption alone
does not prove who created the archive. Stop on any mismatch or unexpected paths.

```bash
(
  set -euo pipefail
  umask 077
  read -rp 'Absolute path to saved .tar.cms  ' file
  read -rp 'SHA-256 recorded on the VPS  ' expected
  [[ $expected =~ ^[0-9a-f]{64}$ ]]
  test "$(sha256sum < "$file" | cut -d' ' -f1)" = "$expected"
  work=$(mktemp -d "$PWD/restore.XXXXXXXX")
  printf 'Private restore directory %s\n' "$work"
  openssl cms -decrypt -binary -inform DER -in "$file" -out "$work/backup.tar" \
    -recip recipient.pem -inkey recovery.key
  tar -tf "$work/backup.tar"
  for name in complete reports.sqlite inbox.sqlite ready.sqlite.checked.json \
              operations.sqlite operations.sqlite.checked.json; do
    tar -tf "$work/backup.tar" "reporting-snapshot/$name" >/dev/null
  done
)
```

Expect only `RELEASE`, `reporting-snapshot/`, `config/` and `audit/` contents.
The checks above require a post-switch restore point. An older archive
cannot restore current polls, Admin settings or HTTP history.

The decrypted archive contains secrets. Extract it privately and transfer
the files over a trusted channel to an **empty isolated restore host**.
Keep directory permissions at `0700` and file permissions at `0600`,
owned by root until the restore procedure assigns service ownership.

| Archive directory | Restore location | Contents |
| --- | --- | --- |
| `config/` | `/etc/coolcode-reporting/` | Matching configuration and runtime credentials |
| `reporting-snapshot/` | `/root/reporting-snapshot/` | Live restore point including all three databases and their receipts |
| `audit/` | `/var/backups/coolcode-reporting/` | Original reporting seed and receipt, plus `operations/frozen-*/` when present |

Keep the baseline in its original subdirectory. Using its file in place
of the live operations snapshot would discard later records. On the isolated
host, verify the matching frozen baseline when present from the checked-out
`services/reporting-vps` directory. This uses no Cloudflare calls.

```bash
(
  set -eu
  set -- /var/backups/coolcode-reporting/operations/frozen-*
  test "$#" -eq 1 && test -d "$1" || exit 1
  python3 -I retire.py verify --archive "$1"
)
```

Use the revision in `RELEASE`. Follow
[the existing restore procedure](../reporting-vps/UPGRADE.md#restore-a-complete-snapshot-on-an-empty-vps),
including `maintenance.py verify`. Keep the test host off live routes. Never
overwrite a running installation or repeat the D1 handoff.
