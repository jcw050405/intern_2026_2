#!/usr/bin/env bash
set -euo pipefail
cd /home/rllab/selective_probing_minimal_sim
PY=/home/rllab/selective_probing_sim/.venv/bin/python

# J가 1에 가까운 본수집 사례
"$PY" -B minimal_scene/replay_episode.py "/home/rllab/selective_probing_minimal_sim/data_collection/insertion_saltelli_slot098_20261217/episodes/insertion/insertion_0001"

# 0점
"$PY" -B minimal_scene/replay_episode.py "/home/rllab/selective_probing_minimal_sim/data_collection/insertion_saltelli_slot098_20261217/episodes/insertion/insertion_0000"

# 부분 점수
"$PY" -B minimal_scene/replay_episode.py "/home/rllab/selective_probing_minimal_sim/data_collection/insertion_saltelli_slot098_20261217/episodes/insertion/insertion_0413"

# 원본 null
"$PY" -B minimal_scene/replay_episode.py "/home/rllab/selective_probing_minimal_sim/data_collection/insertion_saltelli_slot098_20261217/episodes/insertion/insertion_0010"
