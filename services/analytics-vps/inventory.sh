#!/usr/bin/env bash
# Local, read-only checklist for a VPS rebuild. No file contents, keys or network requests.
set -euo pipefail
export LC_ALL=C
echo "CoolCode host inventory — $(date -u +%FT%TZ)"
echo "Keep this output private. Repeat container checks as each rootless account."
if [[ $EUID -ne 0 ]]; then echo 'Run via sudo for visibility of all system services.'; fi
printf 'Kernel and CPU architecture  '; uname -rm
for program in git python3 gpg nginx apachectl caddy docker podman restic; do
  if command -v "$program" >/dev/null; then echo "Installed  $program"; fi
done
if command -v systemctl >/dev/null && [[ -d /run/systemd/system ]]; then
  echo "System services and timers"
  systemctl list-units --type=service --state=running --no-legend --plain --no-pager | awk '{print $1}'
  systemctl list-unit-files --type=timer --no-legend --no-pager | awk '{print $1,$2}'
  for name in coolcode-watchdog coolcode-source-checks coolcode-source-send coolcode-analytics; do
    systemctl show "$name.service" --property=Id,LoadState,ActiveState,Result --no-pager || :
  done
fi
echo "State and configuration roots to review"
for folder in /var/lib/coolcode-* /opt/coolcode-* /etc/coolcode-* /etc/{nginx,httpd,caddy,letsencrypt,wireguard,systemd/system} /var/spool/cron /srv /var/www; do
  if [[ -d "$folder" ]]; then printf '  %s\n' "$folder"; fi
done
for engine in docker podman; do
  if command -v "$engine" >/dev/null; then
    echo "$engine local containers and named volumes"
    if [[ "$engine" == docker ]]; then
      endpoint=(docker --host unix:///var/run/docker.sock)
    else
      endpoint=(podman --remote=false)
    fi
    "${endpoint[@]}" ps -a --format '{{.Names}} {{.Image}}' || echo 'Check engine access manually.'
    "${endpoint[@]}" volume ls --format '{{.Name}}' || echo 'Check volumes manually.'
  fi
done
echo 'Check bind mounts, databases, cron and TLS separately. This list is not a backup.'
