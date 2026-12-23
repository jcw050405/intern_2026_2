# B3–B5 implementation and bounded verification — 2026-11-03

Status: bounded implementation/verification concluded; force convention resolved; physically validated Lift/Insertion and production-data readiness NOT established. Historical progress entries below are preserved. Latest explicit user B3–B5 requirements are binding; prior audit-only prohibition is superseded. No Saltelli production, training or independent evaluation.

Plan: (1) preserve old sources/config and raw results; (2) shared research units/profiles/scores and virtual force–displacement calibration; (3) reuse existing scene/IK/observers in approved force/acceleration/offset/release task execution; (4) representative native episodes, focused tests and recorded-state Viewer; (5) one final static review and factual outcome update.

Rulings: user's explicit autonomous implementation approval overrides skills' repeated design approval/worktree/commit ceremonies. Non-Git root uses source snapshots rather than Git worktrees. Existing raw results never overwritten. One report is the design/progress/outcome ledger to avoid duplicate documents. Force convention is awaiting the early user question; material, scoring and Push work proceeds independently.

Development protocol choices (not newly approved research constants): calibration pad dimensions match upright distal collision boxes (30mm fore-aft by24mm high), mid-height opposing compression, y closing direction; configurable loading speed2mm/s and fit2–10% actual full-width compression, zero gravity for material-only calibration. These describe a virtual effective stiffness, not measured real specimens or a universal E–k conversion. Target force semantics must be explicit in config. Score outputs distinguish physically invalid numerical states (null J) from physical task failure (valid low/zero score).

## Implemented state / pending force convention

Implemented shared object profiles (45³mm/132.75g squishy,50×60×50mm/35g doll bounding box,50³mm/77.82g wood robustness preset), uniform approved property domain, requested mass -> compiled total flex mass, actual contact-band force–displacement -> E calibration. Three-action research definitions and exact approved score functions exist. Public Lift/Push/grasp-Insertion CLIs delegate to research_tasks; prior diagnostic APIs remain for historical tests and are not the public research CLI. Old sources/config backed up in source_before; old data/model XML unchanged.

Force-feedback adapter supports explicit `per_finger` or `sum` conventions using applied contact normals and bounded jaw-gap velocity through existing position actuators. A required user question about which force convention the approved N ranges mean is pending. No default was silently chosen: config force_definition=null, Lift/Insertion refuse to start until specified. Therefore their new force-based representative episodes and Viewer verification are NOT completed. Do not report B3–B5 fully complete.

Execution choices, not additional approved action dimensions: current 20mm/s common Lift speed ceiling with symmetric acceleration/deceleration,70mm common Push command distance (not research input),near existing short-wall fixture with gap=.9W. Shape uses maximum positive measured closing-axis whole-object width reduction. Insertion depth uses existing finite-aperture node-leading depth (not inserted volume); full-separation zeroing uses a conservative separating-plane check, not absence of sampled inside nodes. Precise real-world geometry/calibration/score observation definitions still require review.

## Actual bounded checks

- First virtual compression failed to reach 2–10% *whole envelope* strain: outer material bulged. No result fabricated; raw trial_00 curve retained. Corrected protocol measures actual material nodes initially inside pad face, still independent of commanded pad travel.
- Corrected target.5N/mm calibration: measured.513665919N/mm, E13702.7241Pa, fitR².9976200, observed minimum tetra volume ratio.930027, max contact penetration1.665934mm. 2 trials in corrected calibration, plus one failed measurement trial. Fit stopping tolerance5% is a development numerical stopping rule, NOT an approved research accuracy criterion. No real specimen calibration or contact validity established.
- Initial Push launch hit Python import shadowing before creating an episode directory/physics. Fixed import scope, preserved log push_01.log.
- Representative Push `push_02`: completed all phases at5.8705s; actual object displacement[61.786180,-.647245,-.005278]mm; error8.239282mm; actual release5.5705s; post-release.3000s; no recontact/fall. Computed J=.178819316716. Max penetration1.244813mm,min sampled tetra volume ratio.903352,no reported numerical error. Data eligibility=false: residual contact error/real calibration unresolved. Offset command+.1W=4.5mm is present in commanded y path; actual servo y tracking separately logged.
- `--smoke-seconds 1` Viewer opened on DISPLAY :1 with Push archive; reconstructed rendered flex positions exactly matched saved vertices (0m checked error). This is recorded replay, not a fresh simulation or success proof.
- Initial focused tests6 PASS. Existing/full discovery71 PASS (includes original native legacy Grasp/fast-preview/Push/Drag tests using temporary result files, not research episodes). No repeat full legacy suite. Final focused tests9 PASS, including all3 compiled object masses/dimensions and review fixes.
- One independent static review: incomplete abort/geometry-stop must not invent J=0; failed calibration must keep samples/failure report. Both reproduced RED then fixed GREEN. Scores now remain null for incomplete observation; raw calibration rows stream to disk and failures have explicit metadata.

## Next required input / validation

Resolve the already asked force convention (per-finger normal vs bilateral sum), then run one representative Lift and Insertion through new controllers, inspect force tracking and score timing, and replay them. Fix confirmed implementation errors within approval; do not tune material/friction/gain for success. Repeat at.25ms only if representative contact/force results justify it. Current Push/calibration penetration and real k_eff/contact accuracy must be resolved before production collection. No Saltelli3072, MLP training or independent882 runs were performed.

## Exact available commands (existing Python environment)

```bash
cd /home/rllab/selective_probing_minimal_sim
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 /home/rllab/selective_probing_sim/.venv/bin/python -B minimal_scene/replay_episode.py validation/research_b3_b5_20261103T134443/push_02
```

Public `minimal_scene/lift_task.py`, `push_task.py`, `grasp_insertion_task.py` accept `--config`, `--calibration`, `--output`, `--dt`, `--view` and `--force-definition per_finger|sum` (the latter is a literal choice, not a combined shell value). All three help commands verified; only Push physics validated so far. Config: `minimal_scene/config/research_b3_b5.json`. Calibration source: `calibration_squishy_band/calibration.json` in this validation directory. Every output must be a new directory. Object choice/properties/actions edited only in a copy of the new research config; changing geometry/mass/k requires a matching calibration. Wood's geometry/mass preset is not a claim that soft calibrated flex reproduces rigid wood stiffness.

## Final follow-up: approved bilateral SUM force — 2026-11-03

The user confirmed **grip_force_N = sum of both finger–object contact normal forces[N]**. No conversion from position-actuator output or silent factor-of-two change. The active research default is sum and the research CLI rejects per_finger. Calibration's independent virtual compression protocol still explicitly uses a per-face force slope; that boundary condition/definition is not rewritten as the task force variable.

### Small confirmed controller correction

The first1s fixed wait ended below force target (Lift.880414/1.2N,Insertion1.058876/1.5N). Actual raw force histories established this, so the runner now waits for <=5% sum-force error continuously100ms,timeout3s. These are declared common development controller settings, not research success/tolerance criteria. No actuator gain,material,mu orsolver tuning. Test RED→GREEN retained in settle_red/green.log. New force sum default RED→GREEN retained in sum_definition_red/green.log.

### Actual follow-up native executions

| Run | Command sum N | Settled sum N | Result | Score / maximum applied penetration |
|---|---:|---:|---|---|
|lift_sum_01|1.2|.880414 after old fixed wait|executed before settling fix; no object lift|J0/.8315mm|
|insertion_sum_01|1.5|1.058876 after old fixed wait|bilateral contact absent during lift|Jnull/1.0791mm|
|lift_sum_02|1.2|1.148964|force settled; no object lift/hold|J0/.8503mm|
|insertion_sum_02|1.5|1.433810|force settled; bilateral contact absent during lift|Jnull/1.1273mm|
|insertion_sum_support_01|2.9|2.778984|same physical model,one approved force-action alternative; bilateral contact absent during lift|Jnull/1.7021mm|

Five follow-up Task episodes; initial and corrected results are separate and never overwritten. `sum_executions.json`, `sum_corrected_executions.json`, `sum_support_execution.json` preserve actual commands/times. No full combination sweep. The2.9N candidate was motivated by the actual1.302278N weight vsnominal mu×sum support,not by modifying friction/gains. Its initial recorded vertical support upper bound1.317089N had little margin; atstop support upper bound.059486N and sum normal.365402N. Static force settling does NOT establish dynamic force tracking or maintained grasp.

### Physical interpretation and limits

- Lift's1.2N sum has nominal vertical friction support~.6N atmu_grip.5,below1.302278N weight. Even approved Lift maximum2N gives~1N in the ideal flat vertical-pad approximation. This calculation is an explanatory static bound,not a universal real PiPER capability result. Recorded contact-normal directions/support and motion still matter. Do not raise approved force limits or friction to manufacture a success.
- Corrected Lift completed evaluation without attaining50mm; R_hold0,Q_shape1,J0. The object stayed on thetable (final node-bottom−.297118mm). This is an observed failure,not a successful lift.
- Insertion guards stopped on raw bilateral contact absence during preliminary lift. Transport/tilt/insert/release/+ .3s native evaluation were NOT reached. J=null because those observation protocols are incomplete; no inserted depth or successful insertion is invented. The actual geometry/definition of definitive physical grasp loss remains separate from the guard.
- The .5N/mm silicone-doll box calibration failed atinitialE41666.6667Pa: free specimen lost symmetric/bilateral pad contact,measured band width did not enter2–10% compression,maxpenetration~5.090mm. Saved `calibration_doll/trial_00/curve.csv` and failure.json/calibration.json. No doll E mapping fabricated; no Lift/Insertion task on that uncalibrated profile. Geometry/mass preset still compiles,but matching real doll stiffness/shape is unvalidated.
- Existing squishy calibration's1.666mm penetration and Push1.245mm penetration remain. No numerical warnings do not establish correct contact physics. Neither native material endpoint range coverage nor real-object calibration is validated. Shape/depth helper formulas exist and are unit-tested, but native Insertion post-release score observation remains unexercised.

### Final verification / preservation / Viewer

Final focused tests12 PASS (`sum_tests_final.log`); previous full71-test suite retained,not repeated. Independent raw CSV comparison confirms recorded grip_contact_measured_N equals finger7_normal_N+finger8_normal_N to <=2.23e-16N for all recorded Lift/Insertion frames withvalidforce fields. Lift and Push score formulas independently recomputed from saved summaries match. Push's old `not_used` grip-feedback field is not a grip-action test.

Actual graphical playback on DISPLAY:1,14s each for lift_sum_02→push_02→insertion_sum_support_01. Displayed flex vertices reconstructed from saved qpos exactly (0m error). All three archives rendered,recorded in viewer_all_sum.log,but that original multi-viewer process later exited139; the final cleanup fix and successful process exit are documented below. Insertion playback shows the preparation failure,not a nonexistent insertion. Close each ordinary replay window toadvance; Space pauses,R restarts.

```bash
cd /home/rllab/selective_probing_minimal_sim
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 /home/rllab/selective_probing_sim/.venv/bin/python -B minimal_scene/replay_episode.py validation/research_b3_b5_20261103T134443/lift_sum_02 validation/research_b3_b5_20261103T134443/push_02 validation/research_b3_b5_20261103T134443/insertion_sum_support_01
```

Live research runner `--view` is available on all three public CLIs (requires matching `--calibration` and a NEW `--output` directory); full interactive live force-task rendering was not separately rerun after recorded replay. No extra physics is hidden in replay.

Source snapshots source_before/source_after/source_sum_v1/source_sum_v2/source_sum_final preserve old/partial/final versions. Existing raw results and old generated models remain unchanged. The force-definition blocker is resolved. Remaining blockers are dynamic grasp retention/force tracking,contact penetration,valid calibration for thedoll,real k_eff/contact matching and native post-release Insertion verification. B3–B5 code and bounded checks do NOT establish readiness for3072 Saltelli/MLP/882 evaluation; none of those were run.

## Viewer shutdown correction and final status

Final process-status polling caught exit139(SIGSEGV) AFTER all three original14s replays had printed0m reconstruction error. Merely isolating windows into child processes still failed atfirstchild teardown. Installed MuJoCo3.13.0 viewer.py showed `Handle.close()` only requests exit; `launch_passive()` owns a daemon `_launch_internal` thread. Interpreter shutdown raced native GL teardown. Added `viewer_lifecycle.finish_passive_viewer` to close and join owned rendering threads before shutdown; replay uses one process per archive,live runner also waits on cleanup. This does not change physics/model/timestep/control. A thread lifecycle test failed RED then passed GREEN; final focused suite13 PASS.

The corrected three-archive `--smoke-seconds 2` GUI command exited0. `viewer_joined.log` records all three windows,0m displayed-flex mismatch,and joined rendering threads. Original failure logs remain (`viewer_all_sum.log`, `viewer_isolated.log`) rather than being hidden. No additional native Task episodes were run for this GUI correction. Final code snapshot: `source_viewer_fixed/`; prior snapshots retained.

Current status: bilateral-sum definition resolved and implemented; representative force settling/Task failure outcomes recorded; Viewer playback and process shutdown verified. Dynamic grasp retention,contact penetration,doll virtual calibration and native Insertion post-release evaluation remain unresolved. No production collection,training or independent evaluation.
