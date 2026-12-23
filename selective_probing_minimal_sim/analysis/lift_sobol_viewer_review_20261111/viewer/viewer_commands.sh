#!/usr/bin/env bash
set -euo pipefail
# Manually invoke: bash viewer_commands.sh push_low_j (or another case below).
# Each saved episode is a separate replay process. Close window to advance; Space pauses, R restarts.
case "${1:-}" in
  push_low_j)
    /home/rllab/selective_probing_sim/.venv/bin/python -B /home/rllab/selective_probing_minimal_sim/minimal_scene/replay_episode.py \
      /home/rllab/selective_probing_minimal_sim/data_collection/saltelli_main_20261109T151700Z/episodes/push/push_0726 \
      /home/rllab/selective_probing_minimal_sim/data_collection/saltelli_main_20261109T151700Z/episodes/push/push_0144 \
      /home/rllab/selective_probing_minimal_sim/data_collection/saltelli_main_20261109T151700Z/episodes/push/push_0189 \
      /home/rllab/selective_probing_minimal_sim/data_collection/saltelli_main_20261109T151700Z/episodes/push/push_0150 \
      /home/rllab/selective_probing_minimal_sim/data_collection/saltelli_main_20261109T151700Z/episodes/push/push_0725
    ;;
  push_null_j)
    /home/rllab/selective_probing_sim/.venv/bin/python -B /home/rllab/selective_probing_minimal_sim/minimal_scene/replay_episode.py \
      /home/rllab/selective_probing_minimal_sim/data_collection/saltelli_main_20261109T151700Z/episodes/push/push_0413 \
      /home/rllab/selective_probing_minimal_sim/data_collection/saltelli_main_20261109T151700Z/episodes/push/push_1004 \
      /home/rllab/selective_probing_minimal_sim/data_collection/saltelli_main_20261109T151700Z/episodes/push/push_0618 \
      /home/rllab/selective_probing_minimal_sim/data_collection/saltelli_main_20261109T151700Z/episodes/push/push_0838 \
      /home/rllab/selective_probing_minimal_sim/data_collection/saltelli_main_20261109T151700Z/episodes/push/push_0760
    ;;
  insertion_zero_j)
    /home/rllab/selective_probing_sim/.venv/bin/python -B /home/rllab/selective_probing_minimal_sim/minimal_scene/replay_episode.py \
      /home/rllab/selective_probing_minimal_sim/data_collection/saltelli_main_20261109T151700Z/episodes/insertion/insertion_0793 \
      /home/rllab/selective_probing_minimal_sim/data_collection/saltelli_main_20261109T151700Z/episodes/insertion/insertion_0340 \
      /home/rllab/selective_probing_minimal_sim/data_collection/saltelli_main_20261109T151700Z/episodes/insertion/insertion_0435 \
      /home/rllab/selective_probing_minimal_sim/data_collection/saltelli_main_20261109T151700Z/episodes/insertion/insertion_0462 \
      /home/rllab/selective_probing_minimal_sim/data_collection/saltelli_main_20261109T151700Z/episodes/insertion/insertion_0897
    ;;
  insertion_null_j)
    /home/rllab/selective_probing_sim/.venv/bin/python -B /home/rllab/selective_probing_minimal_sim/minimal_scene/replay_episode.py \
      /home/rllab/selective_probing_minimal_sim/data_collection/saltelli_main_20261109T151700Z/episodes/insertion/insertion_0262 \
      /home/rllab/selective_probing_minimal_sim/data_collection/saltelli_main_20261109T151700Z/episodes/insertion/insertion_0715 \
      /home/rllab/selective_probing_minimal_sim/data_collection/saltelli_main_20261109T151700Z/episodes/insertion/insertion_0339 \
      /home/rllab/selective_probing_minimal_sim/data_collection/saltelli_main_20261109T151700Z/episodes/insertion/insertion_0211 \
      /home/rllab/selective_probing_minimal_sim/data_collection/saltelli_main_20261109T151700Z/episodes/insertion/insertion_0827
    ;;
  *) echo "Usage: $0 {push_low_j|push_null_j|insertion_zero_j|insertion_null_j}" >&2; exit 2 ;;
esac
