#!/usr/bin/env bash
# Explicit, compatible Docker release replacement. See UPGRADE.md.
set -euo pipefail
[[ $# == 1 ]] || { echo 'Usage as root: bash upgrade.sh intake.coolcode.ca' >&2; exit 1; }
exec /usr/bin/bash "$(dirname -- "$0")/install.sh" --upgrade "$1"
