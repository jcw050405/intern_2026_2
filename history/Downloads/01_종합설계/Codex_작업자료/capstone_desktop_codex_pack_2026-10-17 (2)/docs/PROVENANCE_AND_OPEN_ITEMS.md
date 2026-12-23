# Provenance, priority, contradictions and gaps

## Why this pack exists
The user previously worked by manually copying Bash commands from ChatGPT to an Ubuntu terminal and relaying screenshots. The new workflow delegates routine inspection, execution and test loops to Codex CLI on each machine.

## Data source hierarchy
1. Latest **explicit user-confirmed research decision**, as recorded in 2026-10-07 integrated research plan current body.
2. Prior explicitly approved decisions still in force.
3. User approval-pending proposals (do not silently treat as final).
4. Historical/replaced documents in appendices and old Grasp/Drag simulation results.
5. **For installed files, paths and installed dependencies:** actual checks on the desktop override historical machine descriptions.

Full unedited Markdown copies:
- `docs/source/연구계획_최종통합_2026-10-07.md` (main current-body sections 0/A1–A9/B1–B7; appendices are historical).
- `docs/source/MuJoCo_시뮬레이션_구축과_실험_현황_2026-10-07.md` (full technical handoff).

The two separately uploaded simulation Markdown files were byte-for-byte identical, so there is only one copy here.

## Important resolved contradiction: two Ubuntu machines
Simulation desktop:
- host `rllab-pc`
- `~/selective_probing_minimal_sim` exists
- virtualenv historically at `~/selective_probing_sim/.venv`
- no PiPER hardware CAN connection / PiPER ROS workspace expected

Real PiPER Ubuntu laptop:
- physically connected to follower arm via CAN
- historical Ubuntu 24.04, ROS2 Jazzy, `~/agx_arm_ws`.
- exact current installed configuration **not** established by files uploaded to this conversation.

A search for laptop workspace on desktop was based on an incorrect assumption; do not repeat it.

## Known scope/implementation mismatch
- Latest **research design**: Lift/Push/Insertion, m/k_eff/mu_table and C0/C1/C2.
- Old **implemented simulations**: Grasp/Push/Drag, E/c/mu_grip/mu_table experiments.
- Thus old code can be reused selectively but has not demonstrated full current research pipeline.
- Stage 'completed 45 Grasp / 0 Drag' refers to *execution counts*, not outcomes. Especially zero Drag results must not be presented as 45 failures.
- Work isolated to a previous ChatGPT environment may not have been copied to `rllab-pc`. Confirm in local disk rather than assuming it is there.

## Research decisions waiting for user approval/data
- m and mu_table prior ranges/distributions.
- k_eff 0.1–2.0 N/mm log-uniform (proposal).
- latest 3-action-variable per task bundle (#10–14) and new Insertion fixture details (#15).
- Insertion score formula/thresholds (#16).
- probing-time accounting special cases (#17).
- practical regression/model and action-search details (#18).
- statistical thresholds, actual trial counts, score position parameters and non-inferiority criterion (#19–20).
- separate hardware work: PiPER mass resolution (#1), max speed (#2), gripper force scaling/resolution (#3), friction method dependent on max-speed result (#7).

## Missing source materials
The supplied set includes one latest integrated research plan and one simulation progress file (duplicated once).
**The detailed real PiPER laptop CAN/ROS2 setup and the most recent real mass-resolution test logs were NOT supplied** in this set.
Do not generate a laptop-specific machine status claiming those have been verified. Request the relevant original `.md` from the laptop-side conversation when building a dedicated laptop Codex pack.

## Local work risks
- The simulation project root may not be a single Git repository, and the Menagerie model is a separate nested Git repository. Never `git init` or restructure without first inspecting boundaries and user approval.
- Do not overwrite raw XML/CSV checkpoint artifacts or duplicate experiment run IDs.
- Do not rerun `minimal_viability.py --mode full` blindly or allow old Drag scripts to define the new Insertion evaluation.
