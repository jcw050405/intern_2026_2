#!/usr/bin/env bash
cd /home/rllab/selective_probing_minimal_sim
PY=/home/rllab/selective_probing_sim/.venv/bin/python
EP=data_collection/saltelli_main_20261115T052708Z/episodes

# lift: one; total available 321
"$PY" -B minimal_scene/replay_episode.py "$EP/lift/lift_0669" "$EP/lift/lift_0358" "$EP/lift/lift_0564"

# lift: zero; total available 690
"$PY" -B minimal_scene/replay_episode.py "$EP/lift/lift_0795" "$EP/lift/lift_0662" "$EP/lift/lift_0623"

# lift: partial; total available 13
"$PY" -B minimal_scene/replay_episode.py "$EP/lift/lift_0359" "$EP/lift/lift_0627" "$EP/lift/lift_0177"

# lift: null; total available 0
# 해당 없음

# push: one; total available 0
# 해당 없음

# push: zero; total available 0
# 해당 없음

# push: partial; total available 814
"$PY" -B minimal_scene/replay_episode.py "$EP/push/push_0413" "$EP/push/push_0405" "$EP/push/push_0457"

# push: null; total available 210
"$PY" -B minimal_scene/replay_episode.py "$EP/push/push_1017" "$EP/push/push_0225" "$EP/push/push_0409"

# insertion: one; total available 0
# 해당 없음

# insertion: zero; total available 587
"$PY" -B minimal_scene/replay_episode.py "$EP/insertion/insertion_0262" "$EP/insertion/insertion_0265" "$EP/insertion/insertion_0405"

# insertion: partial; total available 3
"$PY" -B minimal_scene/replay_episode.py "$EP/insertion/insertion_0211" "$EP/insertion/insertion_0210" "$EP/insertion/insertion_0208"

# insertion: null; total available 84
"$PY" -B minimal_scene/replay_episode.py "$EP/insertion/insertion_0471" "$EP/insertion/insertion_0261" "$EP/insertion/insertion_0298"
