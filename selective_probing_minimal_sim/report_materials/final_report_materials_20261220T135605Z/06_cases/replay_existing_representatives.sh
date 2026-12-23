#!/usr/bin/env bash
# Saved replay only. No new simulation. Requires original desktop project and trajectories.
cd /home/rllab/selective_probing_minimal_sim
# push near_1_low_speed raw_J=0.9855307156243437
/home/rllab/selective_probing_sim/.venv/bin/python -B minimal_scene/replay_episode.py /home/rllab/selective_probing_minimal_sim/data_collection/push_saltelli_compensation8_20261208/episodes/push/push_0002
# push near_0_low_speed raw_J=0.02466626722797532
/home/rllab/selective_probing_sim/.venv/bin/python -B minimal_scene/replay_episode.py /home/rllab/selective_probing_minimal_sim/data_collection/push_saltelli_compensation8_20261208/episodes/push/push_0971
# push raw_null raw_J=None
/home/rllab/selective_probing_sim/.venv/bin/python -B minimal_scene/replay_episode.py /home/rllab/selective_probing_minimal_sim/data_collection/push_saltelli_compensation8_20261208/episodes/push/push_0017
# insertion J_equals_1 raw_J=1.0
/home/rllab/selective_probing_sim/.venv/bin/python -B minimal_scene/replay_episode.py /home/rllab/selective_probing_minimal_sim/data_collection/insertion_saltelli_slot098_20261217/episodes/insertion/insertion_0001
# insertion J_equals_0 raw_J=0.0
/home/rllab/selective_probing_sim/.venv/bin/python -B minimal_scene/replay_episode.py /home/rllab/selective_probing_minimal_sim/data_collection/insertion_saltelli_slot098_20261217/episodes/insertion/insertion_0000
# insertion partial_0_to_1 raw_J=0.6626957568477939
/home/rllab/selective_probing_sim/.venv/bin/python -B minimal_scene/replay_episode.py /home/rllab/selective_probing_minimal_sim/data_collection/insertion_saltelli_slot098_20261217/episodes/insertion/insertion_0413
# insertion raw_null raw_J=None
/home/rllab/selective_probing_sim/.venv/bin/python -B minimal_scene/replay_episode.py /home/rllab/selective_probing_minimal_sim/data_collection/insertion_saltelli_slot098_20261217/episodes/insertion/insertion_0010
