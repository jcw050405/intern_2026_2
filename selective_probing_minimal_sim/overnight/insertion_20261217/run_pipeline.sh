#!/usr/bin/env bash
set -euo pipefail
run_dir="$(cd -- "$(dirname -- "$0")" && pwd -P)"
project="$(cd -- "$run_dir/../.." && pwd -P)"
py=/home/rllab/selective_probing_sim/.venv/bin/python
export TZ=Asia/Seoul OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 NUMEXPR_NUM_THREADS=1
cd "$project"
exec >>"$run_dir/logs/collection.log" 2>&1
exec 8>"$run_dir/pipeline.lock"
flock -n 8 || exit 0
[[ ! -f "$run_dir/DONE.json" ]] || exit 0

checkpoint() { "$py" -B "$run_dir/checkpoint.py" "$@"; }
trap 'checkpoint halted' ERR
collect() {
    local stage="$1" status="$2" runner
    checkpoint "$status"
    "$py" -B "$run_dir/collect_insertion.py" "$stage" &
    runner=$!
    while kill -0 "$runner" 2>/dev/null; do
        sleep 15
        checkpoint "$status" --poll
    done
    wait "$runner"
}
if [[ ! -f validation/insertion_slot098_pilot_20261217/verified_pilot.json ]]; then
    collect pilot pilot_running
fi
collect main collection_running
checkpoint waiting_for_resume
# Analysis can run as a deterministic local process once the scheduled quota check opens the gate.
for (( check=0; check<1440; check++ )); do
    [[ -f "$run_dir/analysis_allowed.json" ]] && break
    sleep 60
done
[[ -f "$run_dir/analysis_allowed.json" ]] || exit 0
checkpoint analysis_running
"$py" -B "$run_dir/postprocess.py"
checkpoint complete
systemctl --user stop insertion-overnight-20261217.timer insertion-overnight-20261217-retry.timer 2>/dev/null || true
