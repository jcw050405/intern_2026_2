#!/usr/bin/env bash
# Stored replay only. Close a viewer to advance to the next case.
set -e
# low_push_A | push_0617
/home/rllab/selective_probing_sim/.venv/bin/python -B /home/rllab/selective_probing_minimal_sim/analysis/final_presentation_visualization_20261221/support/presentation_viewer.py /home/rllab/selective_probing_minimal_sim/data_collection/push_saltelli_compensation8_20261208/episodes/push/push_0617
# low_push_B | push_0971
/home/rllab/selective_probing_sim/.venv/bin/python -B /home/rllab/selective_probing_minimal_sim/analysis/final_presentation_visualization_20261221/support/presentation_viewer.py /home/rllab/selective_probing_minimal_sim/data_collection/push_saltelli_compensation8_20261208/episodes/push/push_0971
# low_insertion_A | insertion_0016
/home/rllab/selective_probing_sim/.venv/bin/python -B /home/rllab/selective_probing_minimal_sim/analysis/final_presentation_visualization_20261221/support/presentation_viewer.py /home/rllab/selective_probing_minimal_sim/data_collection/insertion_saltelli_slot098_20261217/episodes/insertion/insertion_0016
# low_insertion_B | insertion_0988
/home/rllab/selective_probing_sim/.venv/bin/python -B /home/rllab/selective_probing_minimal_sim/analysis/final_presentation_visualization_20261221/support/presentation_viewer.py /home/rllab/selective_probing_minimal_sim/data_collection/insertion_saltelli_slot098_20261217/episodes/insertion/insertion_0988
# null_lift_numerical | lift_0002
/home/rllab/selective_probing_sim/.venv/bin/python -B /home/rllab/selective_probing_minimal_sim/analysis/final_presentation_visualization_20261221/support/presentation_viewer.py /home/rllab/selective_probing_minimal_sim/analysis/final_presentation_visualization_20261221/support/reruns/lift_0002 --start-time 11.97
# null_insertion_numerical | insertion_0010
/home/rllab/selective_probing_sim/.venv/bin/python -B /home/rllab/selective_probing_minimal_sim/analysis/final_presentation_visualization_20261221/support/presentation_viewer.py /home/rllab/selective_probing_minimal_sim/data_collection/insertion_saltelli_slot098_20261217/episodes/insertion/insertion_0010 --start-time 22.14
# null_insertion_physical | insertion_0298
/home/rllab/selective_probing_sim/.venv/bin/python -B /home/rllab/selective_probing_minimal_sim/analysis/final_presentation_visualization_20261221/support/presentation_viewer.py /home/rllab/selective_probing_minimal_sim/data_collection/insertion_saltelli_slot098_20261217/episodes/insertion/insertion_0298 --start-time 18.345
