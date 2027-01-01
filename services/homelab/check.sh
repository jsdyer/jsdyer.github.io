#!/bin/sh
# Check local config with the same pinned images, with no pulls or probe traffic.
set -eu
cd "$(dirname "$0")"
docker compose -f compose.yaml config --quiet
images=$(docker compose -f compose.yaml config --images)
prometheus=$(printf '%s\n' "$images" | grep '^prom/prometheus:v')
blackbox=$(printf '%s\n' "$images" | grep '^prom/blackbox-exporter:v')

docker run --rm --pull=never --network=none --read-only --cap-drop=ALL \
  --security-opt=no-new-privileges --entrypoint=/bin/promtool \
  -v "$PWD/prometheus.yml:/etc/prometheus/prometheus.yml:ro" \
  -v "$PWD/alerts.yml:/etc/prometheus/alerts.yml:ro" \
  "$prometheus" check config /etc/prometheus/prometheus.yml

docker run --rm --pull=never --network=none --read-only --cap-drop=ALL \
  --security-opt=no-new-privileges -v "$PWD/blackbox.yml:/etc/blackbox.yml:ro" \
  "$blackbox" --config.file=/etc/blackbox.yml --config.check
