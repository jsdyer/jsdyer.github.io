#!/usr/bin/env bash
# Install separately from the live watchdog. Never stop or replace its timer.
set -euo pipefail
umask 022
cd "$(dirname "$(realpath "$0")")"
if [[ $EUID != 0 ]]; then echo "Run with sudo." >&2; exit 1; fi
if [[ $# -gt 1 || ( $# -eq 1 && $1 != --check-only ) ]]; then echo 'Usage: install.sh [--check-only]' >&2; exit 1; fi
python=${PYTHON:-python3}
"$python" -I -c 'import sys; assert sys.version_info >= (3,10), "Requires Python 3.10+"'
version=$(systemctl --version | awk 'NR==1{print $2}')
[[ $version -ge 249 ]] || { echo 'Requires systemd 249 or later.' >&2; exit 1; }
if [[ $# -eq 0 ]]; then
  [[ -s /etc/coolcode-watchdog/credential ]] || { echo 'Watchdog App credential is required.' >&2; exit 1; }
  "$python" -I -c 'import json; assert json.load(open("/etc/coolcode-watchdog/auth.json"))["method"] == "app", "Requires the watchdog GitHub App"'
fi
# Use a fresh versioned directory. Failed downloads leave any running copy intact.
install -d -m 0755 /opt/coolcode-source-versions
dest=$(mktemp -d /opt/coolcode-source-versions/release.XXXXXXXX)
chmod 0755 "$dest"
trap 'if [[ "$(readlink /opt/coolcode-source-checks || true)" != "$dest" ]]; then rm -rf -- "$dest"; fi' EXIT
install -m 0644 recovery.py status.py adapter.py manifest.json ../refresh-watchdog/watchdog.py "$dest/"
"$python" -I -B stage.py "$dest/tools"
"$python" -m venv "$dest/venv"
"$dest/venv/bin/python" -I -m pip install --disable-pip-version-check --only-binary=:all: -r ../refresh-watchdog/requirements.txt openpyxl==3.1.5 defusedxml==0.7.1
"$dest/venv/bin/python" -I -B -c 'import croniter,jwt,openpyxl'
if [[ ${1:-} == --check-only ]]; then
  echo 'Checking public sources. Nothing will be submitted or enabled.'
  exec_status=0
  systemd-run --wait --pipe --collect --property=DynamicUser=yes --property=NoNewPrivileges=yes \
    --property=PrivateTmp=yes --property=ProtectSystem=strict --property=ProtectHome=yes \
    --property=MemoryMax=768M "$dest/venv/bin/python" -I -B "$dest/recovery.py" probe || exec_status=$?
  exit "$exec_status"
fi
for unit in coolcode-source-checks.service coolcode-source-send.service; do
  if systemctl is-active --quiet "$unit" || [[ $(systemctl show "$unit" -p ActiveState --value 2>/dev/null || true) == activating ]]; then
    echo "A source check is running. Retry when it finishes." >&2
    exit 1
  fi
done
ln -s "$dest" "$dest.link"
mv -Tf "$dest.link" /opt/coolcode-source-checks
install -m 0644 systemd/coolcode-source-*.service systemd/coolcode-source-checks.timer /etc/systemd/system/
systemctl daemon-reload
systemctl enable --now coolcode-source-checks.timer
systemctl start --no-block coolcode-source-checks.service
echo 'Source checks enabled. The watchdog is unchanged.'
echo 'Check progress with sudo python3 -I /opt/coolcode-source-checks/status.py'
echo 'Use sudo journalctl -u coolcode-source-checks -u coolcode-source-send -n 30 --no-pager'
