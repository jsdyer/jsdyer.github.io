#!/usr/bin/env bash
# Explicit diagnostic pass with no credentials, writable service state or sender.
set -euo pipefail
root=$(dirname "$(realpath "$0")")
if [[ $EUID != 0 ]]; then echo "Run with sudo." >&2; exit 1; fi
echo 'Testing public sources. This submits nothing and leaves scheduled retries unchanged.'
exec systemd-run --wait --pipe --collect \
  -p DynamicUser=yes -p NoNewPrivileges=yes -p PrivateTmp=yes -p PrivateDevices=yes \
  -p ProtectSystem=strict -p ProtectHome=yes -p ProtectKernelTunables=yes \
  -p ProtectKernelModules=yes -p ProtectControlGroups=yes -p RestrictSUIDSGID=yes \
  -p LockPersonality=yes -p 'RestrictAddressFamilies=AF_UNIX AF_INET AF_INET6' \
  -p MemoryMax=768M -p TasksMax=16 -p UMask=0077 -p RuntimeMaxSec=31min \
  "$root/venv/bin/python" -I -B "$root/recovery.py" probe "$@"
