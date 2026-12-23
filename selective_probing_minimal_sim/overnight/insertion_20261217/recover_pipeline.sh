#!/usr/bin/env bash
set -euo pipefail
run_dir="$(cd -- "$(dirname -- "$0")" && pwd -P)"
export TZ=Asia/Seoul
unit=insertion-physics-20261217.service
exec >>"$run_dir/logs/recovery.log" 2>&1
echo "$(date -Iseconds) independent recovery watcher started"
retried=0
# Wait at most 36h. Only a recognized infrastructure failure can trigger a restart.
for (( check=0; check<2160; check++ )); do
    [[ ! -f "$run_dir/DONE.json" ]] || exit 0
    if ! systemctl --user is-active --quiet "$unit"; then
        if tail -30 "$run_dir/logs/collection.log" |
            rg -q "Operator or unclassified stop|input verification failed|has no approved score|Investigate .* before retrying"; then
            echo "$(date -Iseconds) stopped on a recorded non-infrastructure failure"
            exit 0
        fi
        if (( retried >= 2 )); then
            echo "$(date -Iseconds) infrastructure retry budget exhausted"
            exit 0
        fi
        if tail -35 "$run_dir/logs/collection.log" |
            rg -q "ExternalInterruption|BrokenProcessPool|Previous workers still active|'stopped_by_request'"; then
            retried=$((retried+1))
            echo "$(date -Iseconds) recovery launch $retried/2"
            "$run_dir/ensure_pipeline.sh"
        elif [[ ! -f "$run_dir/analysis_allowed.json" ]] &&
             rg -q '"phase": "(pilot_running|collection_running)"' "$run_dir/progress.json"; then
            retried=$((retried+1))
            echo "$(date -Iseconds) absent service with unfinished physics, launch $retried/2"
            "$run_dir/ensure_pipeline.sh"
        else
            echo "$(date -Iseconds) no eligible unattended retry"
            exit 0
        fi
    fi
    sleep 60
done
echo "$(date -Iseconds) watcher expired after 36 hours"
