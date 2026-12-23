#!/usr/bin/env bash
set -euo pipefail
run_dir="$(cd -- "$(dirname -- "$0")" && pwd -P)"
project="$(cd -- "$run_dir/../.." && pwd -P)"
unit=insertion-physics-20261217.service
[[ ! -f "$run_dir/DONE.json" ]] || exit 0
exec 7>"$run_dir/launch.lock"
flock -n 7 || exit 0
if systemctl --user is-active --quiet "$unit"; then
    systemctl --user show "$unit" -p ActiveState -p MainPID
else
    systemd-run --user --collect --unit="${unit%.service}" --working-directory="$project" \
        "$run_dir/run_pipeline.sh"
    systemctl --user show "$unit" -p ActiveState -p MainPID
fi
