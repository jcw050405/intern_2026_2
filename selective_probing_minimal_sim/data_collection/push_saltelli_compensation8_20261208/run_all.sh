#!/usr/bin/env bash
# The existing coordinator verifies the design, receipts and frozen source.
set -euo pipefail
root=$(cd "$(dirname "$0")/../.." && pwd)
cd "$root"
run=data_collection/push_saltelli_compensation8_20261208
py=/home/rllab/selective_probing_sim/.venv/bin/python
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 NUMEXPR_NUM_THREADS=1
"$py" -B "$run/source_frozen/minimal_scene/run_final_push.py" --run
"$py" -B analysis/push_compensation8_20261208/postprocess.py
