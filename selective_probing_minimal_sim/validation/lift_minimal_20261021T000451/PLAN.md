# Approved Lift minimal implementation — executing inline

Status: completed within approved scope; seven actual validation episodes, ten fast tests, original Grasp/Push regressions passed. See REPORT.md and verification.json. No additional execution needed.

Spec: user-approved October 20 plan + October 21 execution authorization. Preserve original Grasp/Push and data. Existing MuJoCo 3.13.0, unchanged material/contact/actuator parameters. No GPU/Sobol/parameter tuning.

Deliverables: additive lift_task.py, sim_observation.py, episode_log.py, lift_development.json and focused tests. Reuse existing solve_vertical_pose and scene builder without editing them. Write each run only into a unique validation directory. 50 mm / 4 s and .5 s post-close settling are engineering settings, not research criteria.

Execution budget: initial .5 ms Lift once, inspect; then two more identical .5 ms runs, one .25 ms run, one original Grasp and one original Push in isolated copies. Target six actual episodes, ceiling eight including failed attempts. Python orchestrates repetitions and stores stdout/stderr locally. Fast algebra/event/toy tests counted separately. Never resume/overwrite a run directory.

Ledger:
- Original hashes/environment saved; no root Git repo assumed. Separate validation artifacts preserve before/after. Original source edits are additive only.
- Event/log/observation contracts RED: imports missing; implemented and GREEN: 8/8 fast tests.
- No physical change adopted from prior diagnostic variants. Final success, tolerances, slip/contact-loss acceptance and J_Lift remain null/pending. Instant raw height/contact events are observations, not calibrated classifications.
- A failed rise gets a separate 4 s observe_failure phase; a later crossing does not retroactively start hold.
- Independent final static review: one important initialization-provenance recovery issue; test reproduced it RED, moved initialization into protected block, 10/10 GREEN. Final physical run unchanged exactly.
- Ruling: no Git initialization/commits or workspace deletion — preserve original non-Git project and all raw records as required; additive source files, pre-change hashes, source_v1 and documentation backup provide provenance.
