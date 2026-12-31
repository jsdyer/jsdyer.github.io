#!/usr/bin/env bash
# Independent of the refresh watchdog and source checks.
set -euo pipefail
umask 077
cd "$(dirname "$(realpath "$0")")"
python=/usr/bin/python3
"$python" -I -B -c 'import sqlite3,sys; assert sys.version_info >= (3,9) and sqlite3.sqlite_version_info >= (3,24), "Need Python 3.9+ and SQLite 3.24+"'
stage=false
if [[ ${1:-} == --stage-only ]]; then
    stage=true
    shift
fi
version=$(systemctl --version | awk 'NR==1{print $2}')
[[ $version -ge 249 ]] || { echo 'Requires systemd 249+' >&2; exit 1; }
"$python" -I -B -m unittest discover -s . -p 'test_*.py'
if [[ ${1:-} == --check-only ]]; then exit 0; fi
if [[ $EUID != 0 ]]; then echo "Run with sudo." >&2; exit 1; fi
if [[ $stage == true ]] && { systemctl is-active --quiet coolcode-analytics.timer || systemctl is-enabled --quiet coolcode-analytics.timer; }; then
    echo 'Use --stage-only on a fresh host with no active or enabled mirror timer.' >&2
    exit 1
fi
if systemctl is-active --quiet coolcode-analytics.service || [[ "$(systemctl show -p ActiveState --value coolcode-analytics.service || true)" == activating ]]; then
    echo "Wait for the current analytics sync to finish before upgrading." >&2
    exit 1
fi
install -d -m 0700 /etc/coolcode-analytics
"$python" -I -B configure.py "$@"
install -d -m 0755 /opt/coolcode-analytics
install -m 0644 history.py verify.py mirror.py status.py readiness.py relocate.py backup.py /opt/coolcode-analytics/
install -m 0644 coolcode-analytics.service coolcode-analytics.timer /etc/systemd/system/
systemctl daemon-reload
if [[ $stage == true ]]; then
    echo 'Staged. The mirror has not started. Restore the private transfer before enabling the timer.'
    exit 0
fi
systemctl enable --now coolcode-analytics.timer
systemctl start --no-block coolcode-analytics.service
echo 'Installed. First sync runs in the background and pauses automatically during D1 savings.'
echo 'Check with sudo python3 -I /opt/coolcode-analytics/status.py'
