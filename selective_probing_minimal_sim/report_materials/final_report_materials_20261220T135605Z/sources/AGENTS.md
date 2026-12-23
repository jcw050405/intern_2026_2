# AGENTS.md — 종합설계 / simulation desktop

## Current user restrictions and handoff — 2026-11-16
- Read `docs/CHAT_HANDOFF_20261116.md` before acting on older launch/development instructions.
- Latest explicit user decisions take precedence over dated research summaries; implementation claims require actual frozen sources/results.
- Current collection `data_collection/saltelli_main_20261115T052708Z/` is stopped. Do not resume, assign rows, run new MuJoCo episodes, rerun Push errors, or execute the 350 pending Insertion rows without a new explicit instruction.
- Prioritize Lift/Push research. Preserve Insertion and all raw inputs/results unchanged; never replace null with zero or discard incomplete Saltelli rows for ordinary Sobol analysis.
- Lift1024 valid; direct Sobol selects mass for Lift C2. Push814 valid/210null; no Push Sobol yet. Insertion674 finished/350 pending,590 valid/84null.
- This is the simulation desktop, not the hardware PiPER laptop. No real-robot commands are authorized by the handoff task.

This project is for **Task-aware Selective Probing for Deformable Object Manipulation**.

## Machine-specific scope
- You are running on the **Ubuntu simulation desktop** (`rllab-pc`), NOT the Ubuntu laptop physically connected to PiPER via CAN.
- The current working tree is expected at `~/selective_probing_minimal_sim` with `minimal_scene/` and `robot_models/`.
- Do **not** search for, install, or reconstruct laptop-only `~/agx_arm_ws`, ROS 2 Jazzy, CAN drivers, or physical PiPER nodes on this desktop merely because historical documents mention them.
- Local paths and package versions must be inspected, not assumed to exist.

## Read order / persistent context
1. `docs/RESEARCH_DECISIONS.md`: current research choices and approval status.
2. `docs/SIMULATION_TECHNICAL_STATUS.md`: technical state, observed results, and blocked work.
3. `docs/PROVENANCE_AND_OPEN_ITEMS.md`: source hierarchy and known gaps.
4. Original full sources under `docs/source/` only when more detail is necessary.
5. `docs/NEXT_STEPS.md` for the initial session procedure.

## Approval statuses are important
- The latest 2026-10-07 research document takes precedence over the 2026-10-07 simulation record for **research direction**; local files/tests take precedence for **actual machine implementation state**.
- Distinguish **user-confirmed**, **conditionally adopted**, **assistant proposal / awaiting approval**, **result pending**, and **historical/replaced**.
- Do not convert an unapproved parameter (e.g. proposed 0.1–2.0 N/mm stiffness prior or proposed 27 mm insertion slot) into a final configuration.
- Latest task names: **Lift / Push / Insertion**. Older Grasp/Push/Drag scripts and datasets are development artifacts and MUST NOT be presented as current final research experiments.

## Local autonomous work
- Read files, inspect configurations, run benign commands/tests, reason about failures, patch code only when authorized by the user's current task.
- Do not make the user manually relay shell outputs that you can collect yourself.
- At the start of work, examine the current local tree, virtual environment, repository states, existing scripts and logs. Do not assume a referenced checkpoint ZIP was installed.
- On the **first audit**, do **not modify source code**, do **not run expensive batch experiments**, and do **not delete/overwrite any experiment files**. Report the inventory and differences versus the documents.
- After work starts, propose the smallest reproducible change. If files have uncommitted changes, preserve them. Never reset repositories, discard work or overwrite a checkpoint.
- Preserve raw experimental records, configuration, seed, version and run-ID provenance. Do not conflate planned, executed and validated states.
- Never generate research conclusions merely from absence of MuJoCo warnings; inspect physical plausibility (contact penetration, object-under-table positions, kinematics, actuator limits).
- Do not promote simulation effort/servo output to real calibrated gripper force.

## Research integrity
- Respect the C0 (none measured), C1 (all 3 estimated), C2 (task-specific Sobol top-1) information barrier; never leak oracle properties to action selection.
- Direct Sobol total-order indices should be computed from the intended structured simulation score dataset; the same dataset also trains the task-score predictor, not a separate equivalent simulation budget.
- Evaluate using current Lift/Push/Insertion definitions, not obsolete Drag rules.
- Current main sensor-pre-experiment is real PiPER joint-effort-based mass estimation and mass resolution on the **other machine**. Do not try to run that hardware experiment here.
- Maximum speed and gripper force/effort resolution tests are separate deferred tasks.

## At the end of substantive work
- Explain what you discovered; which files you changed; tests and outputs; unresolved findings.
- Update local documentation only with verified facts and explicit status labels. Do not silently change source-of-truth research decisions.
- Ask the user only for actual approvals, missing files, hardware actions, or consequential research choices.
