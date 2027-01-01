#!/usr/bin/env bash
# Run as root from the checked-out release. No Cloudflare API calls or traffic switch.
set -euo pipefail
umask 077
export PATH=/usr/sbin:/usr/bin:/sbin:/bin
fail() { printf '%s\n' "$*" >&2; exit 1; }
upgrade=no
if [[ ${1:-} == --upgrade ]]; then upgrade=yes; shift; fi
[[ $EUID == 0 && $# == 1 ]] || fail 'Usage as root: bash install.sh intake.coolcode.ca'
cd -- "$(dirname -- "$0")"
host=$(python3 -I -B - "$1" <<'PY'
import sys, os
sys.path.insert(0, os.getcwd())
import apache
try:
    print(apache.hostname(sys.argv[1]))
except apache.Refused as error:
    sys.exit(str(error))
PY
)
name=coolcode-reporting
ops=/opt/$name
state=/var/lib/$name
config=/etc/$name
exec 9>"/run/lock/$name.lock"
flock -n 9 || fail 'A reporting install is already running.'
for program in docker sha256sum python3 useradd groupadd getent; do
  command -v "$program" >/dev/null || fail "Missing $program"
done
[[ -f ../analytics-vps/mirror.py && -f cutover.py && -f seed.py && -f tls.py ]] ||
  fail 'Run from services/reporting-vps with services/analytics-vps beside it.'
local_docker() { docker --host unix:///var/run/docker.sock "$@"; }
local_docker info >/dev/null
files=(Dockerfile server.mjs store.mjs sqlite.mjs overview.mjs public.mjs traffic.mjs)
visitor=../cloudflare-visitor/worker.js
preview=../preview-counter/worker.mjs
release=$(sha256sum "${files[@]}" "$visitor" "$preview" | sha256sum | cut -d' ' -f1)
image="$name:$release"
existing=no
replace=no
if local_docker container inspect "$name" >/dev/null 2>&1; then
  existing=yes
  label=$(local_docker container inspect -f '{{index .Config.Labels "ca.coolcode.reporting.release"}}' "$name")
  [[ $label =~ ^[0-9a-f]{64}$ && $(local_docker container inspect -f '{{.Config.Image}}' "$name") == "$name:$label" ]] ||
    fail 'The existing container is unmanaged.'
  if [[ $label != "$release" ]]; then
    [[ $upgrade == yes ]] || fail 'Different release installed. Use upgrade.sh for a compatible upgrade.'
    [[ $(local_docker container inspect -f '{{.State.Running}}' "$name") == true ]] || fail 'The existing receiver must be running.'
    replace=yes
  fi
elif [[ $upgrade == yes ]]; then
  fail 'There is no existing managed container. Run install.sh for a fresh installation.'
fi
tmp=
previous=
rollback=no
cleanup() {
  code=$?
  trap - EXIT
  if [[ -n $tmp ]]; then rm -rf -- "$tmp"; fi
  if [[ $rollback == yes ]]; then
    echo 'Replacement failed. Restoring the previous container against current data.' >&2
    if local_docker container inspect "$previous" >/dev/null 2>&1; then
      if local_docker container inspect "$name" >/dev/null 2>&1; then
        [[ $(local_docker container inspect -f '{{index .Config.Labels "ca.coolcode.reporting.release"}}' "$name") == "$release" ]] ||
          fail "Unexpected container. Inspect $previous before proceeding."
        local_docker rm -f "$name"
      fi
      local_docker rename "$previous" "$name"
    fi
    local_docker start "$name"
    check_receiver
    python3 -I "$ops/cutover.py" probe
    echo 'Previous receiver restored and checked.' >&2
  fi
  exit "$code"
}
trap cleanup EXIT
if [[ $existing == no || $replace == yes ]]; then
  # An isolated build context protects private state, credentials and other services.
  tmp=$(mktemp -d)
  install -m 0644 "${files[@]}" "$tmp/"
  install -m 0644 "$visitor" "$tmp/visitor.mjs"
  printf '\nexport {vpsPlan, vpsMaintenance};\n' >> "$tmp/visitor.mjs"
  install -m 0644 "$preview" "$tmp/preview.mjs"
  local_docker build --pull -t "$image" "$tmp"
fi

if [[ $existing == no ]]; then
  getent group "$name" >/dev/null || groupadd --system "$name"
  getent passwd "$name" >/dev/null ||
    useradd --system --gid "$name" --home-dir "$state" --no-create-home --shell /sbin/nologin "$name"
fi
uid=$(id -u "$name")
gid=$(id -g "$name")
[[ $uid != 0 && $gid != 0 && $(id -gn "$name") == "$name" &&
    $(getent passwd "$name" | cut -d: -f6,7) == "$state:/sbin/nologin" ]] ||
  fail "Unexpected existing $name user."
python3 -I credentials.py "$host" "$uid" "$gid" "$existing"

check_receiver() {
python3 -I -B - "$PWD" <<'PY'
import sys, time
sys.path.insert(0, sys.argv[1])
import apache
for attempt in range(20):
    try:
        apache.probe()
        break
    except apache.Refused as error:
        if attempt == 19:
            sys.exit(f'{error} Check docker logs --tail 20 coolcode-reporting locally.')
        time.sleep(1)
PY
}

common=(--user "$uid:$gid" --read-only --cap-drop ALL --security-opt no-new-privileges --pids-limit 256)
volumes=(-v "$state:/data:Z" -v "$config/runtime:/config:ro,Z")
if [[ $existing == no ]]; then
  # Keep the process off the shared default Docker bridge. Only Apache
  # should supply X-CC-Peer to public endpoints.
  if ! local_docker network inspect "$name" >/dev/null 2>&1; then
    local_docker network create --driver bridge --label ca.coolcode.reporting.network=yes "$name"
  fi
  [[ $(local_docker network inspect -f '{{index .Labels "ca.coolcode.reporting.network"}}:{{len .Containers}}' "$name") == yes:0 ]] ||
    fail "Expected an empty dedicated Docker network for $name."
  local_docker run --rm --network none "${common[@]}" "${volumes[@]}" "$image" node server.mjs init
elif [[ $replace == yes ]]; then
  [[ $(local_docker network inspect -f '{{index .Labels "ca.coolcode.reporting.network"}}:{{len .Containers}}' "$name") == yes:1 ]] ||
    fail 'Unexpected shared or missing reporting network.'
  python3 -I maintenance.py live
  python3 -I cutover.py probe
  snapshot=$(local_docker exec "$name" node server.mjs backup)
  python3 -I maintenance.py archive "$snapshot"
  # Reuse the old private SELinux category. Never relabel a live bind
  # mount behind the previous container, which may need to start again.
  context=$(local_docker container inspect -f '{{.ProcessLabel}}' "$name")
  if [[ -n $context ]]; then
    [[ $context =~ ^[^:]+:[^:]+:[^:]+:(s0:c[0-9]+,c[0-9]+)$ ]] ||
      fail 'Unexpected SELinux container context. Review it before upgrading.'
    common+=(--security-opt "label=level:${BASH_REMATCH[1]}")
  fi
  volumes=(-v "$state:/data" -v "$config/runtime:/config:ro")
  previous="$name-previous-${label:0:12}"
  if local_docker container inspect "$previous" >/dev/null 2>&1; then
    fail "Review existing $previous before upgrading."
  fi
  rollback=yes
  local_docker stop --timeout 30 "$name"
  local_docker rename "$name" "$previous"
  since=$(date +%s%3N)
fi
if [[ $existing == no || $replace == yes ]]; then
  local_docker run -d --name "$name" --network "$name" --label "ca.coolcode.reporting.release=$release" \
    --restart unless-stopped --log-driver local --log-opt max-size=10m --log-opt max-file=3 \
    -p 127.0.0.1:18761:18761 "${common[@]}" "${volumes[@]}" "$image"
elif [[ $(local_docker container inspect -f '{{.State.Running}}' "$name") != true ]]; then
  local_docker start "$name"
fi
check_receiver
python3 -I apache.py --install --host "$host"
if [[ $replace == yes ]]; then
  python3 -I cutover.py probe
  python3 -I maintenance.py live "$since"
  rollback=no
  local_docker rm "$previous"
fi
for directory in "$ops" "$ops/analytics-vps"; do
  [[ ! -L $directory ]] || fail "Unexpected symlink at $directory"
  install -d -m 0700 -o root -g root "$directory"
done
for file in *.py *.sh; do
  [[ $file == test_* ]] || install -m 0600 -o root -g root "$file" "$ops/"
done
install -m 0600 -o root -g root ../analytics-vps/{mirror,history,verify}.py "$ops/analytics-vps/"

echo 'Reporting endpoint verified. No Worker settings or D1 records have been changed.'

# Host service status comes from a fixed local summary. Keep Docker, /proc
# and systemd on the host and out of the reporting API's permissions.
for kind in timer service; do
  install -m 0644 -o root -g root "coolcode-host-health.$kind" /etc/systemd/system/
done
systemctl daemon-reload
systemctl enable --now coolcode-host-health.timer
if ! systemctl start coolcode-host-health.service; then
  echo 'Host sample unavailable. Reporting remains live. Inspect systemctl status coolcode-host-health.service.' >&2
fi
