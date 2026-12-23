# MuJoCo simulation status / technical handoff

**Source:** `docs/source/MuJoCo_시뮬레이션_구축과_실험_현황_2026-10-07.md` (written 2026-10-07; captures a run halted 2026-10-04). This is *historical test evidence*, not a verified inventory of every file on the current desktop.

## Device separation
- Simulation desktop host: `rllab-pc`, user home `/home/rllab/`.
- Real PiPER/CAN/ROS2 Jazzy works on **a different Ubuntu laptop**.
- Terminal evidence on this desktop, 2026-10-17: `/home/rllab/selective_probing_minimal_sim/` exists and contains `minimal_scene/` and `robot_models/`. There is no `~/agx_arm_ws` on the desktop. Searches did not find local ROS2 workspaces/packages or `/opt/ros` distro installations. This is expected given the two-machine split.

## Paths and versions from original simulation record
- Project: `~/selective_probing_minimal_sim/minimal_scene`.
- Python virtual env: `~/selective_probing_sim/.venv` (Python 3.12, MuJoCo 3.13.0 in historical run; recheck locally).
- MuJoCo Menagerie PiPER model: `robot_models/mujoco_menagerie/agilex_piper`, Git commit `4d038b3feae26ec82b46a4d586379114012a8ac7` (historical pinned revision).
- A separate execution sandbox used temporary `/tmp/selective_probe_mj_env`; that environment is **not** a persistent user-PC path.
- Generated scene XMLs contain absolute mesh paths. Rebuild them with the local generation script instead of assuming they are relocatable.
- Some source edits and all viability checkpoint data were produced in an earlier isolated work session; the original record explicitly warns they may not be present on the user's desktop. Inspect actual local files before assuming otherwise.

## Historically used code and assets
Main files named in the record (some may be absent from the current local tree):
- `build_piper_scene.py` — constructs table + 3D flex block into Menagerie PiPER scene.
- `grasp_development.py`, `push_development.py`, `drag_development.py` — old per-task development episodes.
- `episode_record.py` — captures per-run configuration, generated XML, truth CSV, summary and hashes.
- `integrated_material_check.py` — tests integrated material responses.
- `minimal_viability.py`, `analyze_viability.py` — incomplete early viability sweep and analysis.
- `config/development.json` — common settings; per-task `piper_visual_demo.json`, `push_scene_development.json`, `drag_scene_development.json` override some values.
- `config/viability_sweep_development.json` — halted Grasp/Drag sweep settings.
- `reference_results/recorded_suite/`, `reference_results/integrated_material_check/` — historical packaged example result paths.
- `minimal_scene/results/minimal_viability/pilot/`, `full/` — results from a **separately saved checkpoint ZIP**; may not exist on current desktop.

## Development model settings — historical, NOT physical measurements
- Soft block 30×30×30 mm, 30 g, 4×4×4 flex mesh, Poisson ratio 0.2.
- Grasp sweep E: 10 / 30 / 50 kPa; MuJoCo Young's modulus specified in Pa.
- Rayleigh damping baseline 0.01 s.
- Gripper/table friction set on collision geoms; verified independently on selected conditions.
- Gripper position-drive `kp = 2000 N/m` in demonstration/task scenes; NOT a calibrated PiPER gripper force limitation.
- Integration discrete, 1 ms time step; penetration and timestep sensitivity unresolved.

## What was actually checked historically
1. Minimal two-finger compression/release model rendered and deformation was observable. Simplified scene width (settled / held compressed / recovered) about 30.046 / 29.625 / 30.048 mm.
2. Independent application of gripper/table friction coefficient settings checked at relevant contact pair configurations.
3. In integrated PiPER compression, E 10→50 kPa reduced width compression ~1.068→0.306 mm; larger damping 0.01→0.1 s slowed initial post-opening recovery. These were one-factor developmental checks, not a physical fitting result.
4. Simple one-finger table slide: mu_table 0.2 versus 0.8, object displacement ~24 mm in both, mean position servo outputs ~0.0638 versus 0.0888 N. **Position servo output is not an experimentally measured friction/contact force.**
5. Menagerie PiPER compiled, gripper opened/closed, flex contact/deformation visible; real-pad/contact fidelity is unvalidated.
6. Old Grasp development execution (width 0.9 W0, height 0.55 H0, closing speed 7 mm/s, lifting 20 mm/s, aim height 50 mm, hold 4 s): object bottom ~49.89 mm at end of rise, ~32.45 mm after hold. Pad also moved down ~6.34 mm; do not label it a successful lift without validity criteria.
7. Old Push execution: commanded 70 mm at 20 mm/s; object moved 66.63 mm with target-plane error 3.395 mm at 0.3 s after release. Development demonstration only.
8. Old Drag execution: commanded 70 mm at 20 mm/s; wrist ~68.31 mm/object ~68.60 mm; final error 1.417 mm, grip-maintenance validity not settled.
9. Gripper friction 0.5→0.1 gave relative displacement ~1.315→28.634 mm with finger-contact diagnostic fraction still 1.0. **Continued contact is not proof of maintained grasp.**
10. Logging approach captured run config, raw CSV, XML, metrics, summary, hashes; physical camera and real-sensor inputs were `not_collected`.

## Halted viability sweep — do not misreport
- Config: `config/viability_sweep_development.json`, old Grasp/Drag design.
- Grasp: 3 E values × 3 mu_grip values × 5 widths (0.80/0.85/0.90/0.95/1.00 W0) = **45 planned / 45 completed**.
- Drag: 3 mu_grip × 3 mu_table × 5 widths = **45 planned / 0 completed**.
- Four pilot cases were recorded separately; incomplete Drag directories existed but do NOT count as finished.
- Full Grasp metric rows: 45; empty warning counters do **not** imply physical validity.
- Contact maximum penetration across Grasp conditions ~0.727–7.399 mm. Maximum 7.399 mm in E10kPa/mu_grip0.3/0.85W0; very high for 30 mm object, requires model/solver inspection.
- End-of-hold object-bottom height ranged roughly -2.294–43.631 mm (negative means lower than table); do not assign success labels from this without validity review.
- 16/45 old conditions once attained nominal 50 mm height; no approved tolerance plus 4 s hold success classification.
- `analyze_viability.py` aims to compare 9×5 raw metrics but 90-run joint analysis was NOT completed. +2 mm initial-x perturbation was configured but not run.
- Previous `minimal_viability.py --mode full` would stop if output directory already exists; if old sweep were ever resumed, idempotent/resume logic is needed first. However **do not resume obsolete Drag automatically** because the current task design replaced it with Insertion.

## Consequences for today's work
- Current source research design is Lift/Push/Insertion, m/k_eff/mu_table; old Grasp/Drag and E/c inputs are engineering history.
- Current task and property definitions have NOT been implemented in the historical `2026-10-07` simulation record as a complete evaluated pipeline.
- First inspect what files/code/results actually reside on the desktop; then plan only targeted migration of reusable code (MuJoCo scene, PiPER model, logging, Push) to the new design.
- Prioritize physical plausibility (penetration, floating/falling below table, gripper and object relative motion, timestep convergence) before major thousands-of-run Sobol generation.
- Do not run full sweep or rewrite tasks until exact unapproved research parameters are clarified.

## Verified desktop follow-up — 2026-10-17 grasp/contact diagnosis

Status: **bounded cause-isolation completed; physical validity unresolved; no permanent model change**. See [current diagnosis status](GRASP_CAUSE_ANALYSIS_2026-10-17.md) and [full report](../validation/grasp_cause_20261017T224441/REPORT.md). The historical observations above remain historical.

- Reused MuJoCo 3.13.0 and the previous 0.5/0.25 ms evidence. 17 diagnostic attempts: 15 completed, two NoSlip conditions rejected by the discrete+flex engine before stepping. Original source, data, robot assets and prior validation records were preserved; changes to contact/coupling/solver settings exist only in diagnostic models.
- At 0.5 ms, baseline hold bottom dropped 11.156703 mm. Pad translation contributed -6.308638 mm to center motion and relative motion contributed -5.816998 mm, alongside rotation effects. This is distinct from the earlier 1 ms result. Arm-only and all-robot welded diagnostics still slipped; they are ideal interventions, not realizable PiPER controls.
- Actual gap exceeded the 27 mm command by 1.153370 mm, decomposed into 0.605572 mm servo contribution and 0.547799 mm soft finger-coupling contribution. Recorded actuator outputs were below limits. Contact support initially had margin but terminal normal forces yielded a vertical support upper bound 0.293618 N versus 0.294300 N weight.
- Contact compliance and friction regularization strongly affect the outcome without changing mu, mass, bulk stiffness/damping or actuator gains. All-robot welded impratio100 diagnosis reduced bottom drift from 7.574676 to 0.262338 mm. This setting is neither calibrated nor adopted; changed-condition timestep convergence is pending. NoSlip is unsupported for this scene/integrator and was not bypassed.
- Six focused tests passed; existing controller replay and resumed full integration state matched exactly. This establishes diagnosis reproducibility, not real-world physical validity. Next work should calibrate contact/coupling intent, verify selected settings at finer timesteps, and then implement load tracking and actual-height Lift transitions. Research decisions and unapproved parameters remain unchanged.

## Verified desktop follow-up — 2026-10-21 minimal Lift implementation

Status: **minimal execution/observation/logging implemented; physical calibration and research assessment pending**. See [Lift status](LIFT_MINIMAL_STATUS_2026-10-21.md) and [full report](../validation/lift_minimal_20261021T000451/REPORT.md).

- Added `lift_task.py`, `sim_observation.py`, `episode_log.py`, a development config and focused tests. Reused existing IK and scene builder; original Grasp/Push, robot XML and raw results were preserved. No material/contact/actuator tuning, GPU or Sobol work.
- Actual task-validation episodes: seven within the approved eight-run ceiling, including isolated original Grasp/Push regressions. Ten fast tests passed. Identical 0.5 ms Lift runs and the final recovery fix produced exactly matching recorded trajectories.
- The bounded rise ended at node-bottom clearance 49.977627 mm (0.5 ms) / 49.996566 mm (0.25 ms). Each entered a separate four-second `observe_failure`. Late inertial crossings reached peaks 51.291710 / 51.309859 mm; observation ended at 39.213644 / 39.410312 mm. `target_not_reached` refers to the bounded rise, not the whole episode. Late crossings were not relabeled as a successful hold.
- End-height timestep difference was 0.196667 mm. Warning counters and observed tetra inversions were zero; contact penetration, relative slip, pad pose drift and gap/coupling errors remain. No research success, calibrated grip force or J_Lift was assigned. Actual successful-hold physics was not exercised; event logic was unit tested.
- 50 mm/four seconds and vertex-min target definition are development validation settings under the latest user instruction. Final evaluation tolerances and real-world accuracy remain unresolved. A single initialization-provenance error found by independent review was reproduced and fixed; original model behavior was unchanged.

## Verified desktop follow-up — 2026-10-21 minimal Push implementation

Status: **minimal execution/observation/logging implemented and bounded regression verified; physical calibration and final research assessment pending**. See [Push status](PUSH_MINIMAL_STATUS_2026-10-21.md) and [full report](../validation/push_minimal_20261021T003613/REPORT.md).

- Added `push_task.py`, a thin `push_observation.py` adapter, development config and tests. Reused original Push IK/trajectory/wide-table scene and Lift FlexObserver/EpisodeLog. Original Lift/Grasp/Push/shared code and model/data were preserved. Compiled physics settings match the legacy Push except approved timestep selection. No friction, stiffness or actuator tuning.
- Six actual validation episodes: new Push .5ms x3, .25ms x1, existing Lift x1, original Push regression x1. All completed, 21 fast tests and native original Push test passed. All recorded .5ms Push trajectories matched exactly; Lift trajectory matched the prior final .5ms run exactly.
- .5ms Push: commanded 70mm, actual wrist 70.142489mm, object x displacement 66.545739mm, planar target error 3.469206mm. First raw tool contact 1.826s; all robot-object contact released 5.7435s; .3s later object x changed -0.005980mm. No premature loss, recontact or unexpected other-robot contact was observed. State geometry t and applied force t-dt are separately timestamped.
- .25ms object displacement 66.564677mm and error 3.449886mm; differences +.018937mm and -.019320mm. These are bounded sensitivity observations, not approved research tolerances or real-world validation. Maximum applied penetration remains about 1.168mm; minimum collision bottom about -.817mm relative to the table. Warnings and recorded inversions were zero, which does not resolve physical validity.
- No-contact/no-release/recontact/early-loss outcomes, force/body classification and numerical-error separation were unit tested. Native failures were not artificially induced by changing physical parameters. Two new-code guard issues (development constants and warning classification order) were reproduced and fixed. `observation_completed` means protocol completion; Q_pos/J_Push/research_success remain null. 70mm/.3s are developmental conditions.
- Existing Lift still ends at 39.213644mm with `target_not_reached`; grasp retention is unresolved. Insertion can reuse recording, contact grouping and event timing; fixture/action/score decisions and physical contact calibration remain separate future work. No Sobol, Drag or GPU expansion was performed.

## Verified desktop follow-up — 2026-10-21 minimal Insertion baseline

Status: **geometry gate and position-servo runner/observation/logging implemented; physical insertion unvalidated because preparation failed**. See [Insertion status](INSERTION_MINIMAL_STATUS_2026-10-21.md) and [full report](../validation/insertion_minimal_20261020T160502/REPORT.md).

- Added insertion geometry/scene/preflight/observation/task modules, config and tests; reused existing IK, scene builder and Lift/Push recording. Original robot/flex/material/contact/actuator/solver and previous code/data preserved. Only three fixed fixture geoms added; no GPU, tuning or Sobol.
- Derived wide42mm from nominal finger envelope plus >=2mm each-side margin. Sampled FK path including open approach and closing cleared fixture by2.485423mm. Narrow27mm candidate had up to4.985898mm signed overlap and was blocked before stepping. Same fixed-gap/orientation checks at .70/.75/.80/.85H0 all blocked; this is not a proof for every deformed/slipped grasp.
- Eight native episodes within approved ceiling: wide .5ms x5, wide .25ms x1, original Lift/Push x1 each. Narrow gate record uses zero steps. 38 fast tests passed. Five .5ms recorded trajectories match exactly; Lift and Push match prior trajectories exactly.
- Wide .5ms stopped6.16s during transfer_up on raw total tool-contact absence. After grasp settling, wrist rose15.770931mm, pad midpoint19.075077mm, object center only.007371mm. Object remained on table, all recorded inside-aperture vertex counts were zero. Actual inside-leading depth is null; unrestricted mouth-plane depth35.261032mm is not insertion.
- .25ms stopped6.16025s in same preparation phase. Final node-bottom difference .034293mm; maximum applied penetration1.011003mm(.5ms)/.996522mm(.25ms). These compare preparation only: transfer_over/insert/terminal_observe were not reached in native physics. Warnings and sampled inversions zero do not establish physical validity.
- Fixed open-gripper gate coverage, nonfinite-clock/archive failure recording, robot-fixture force frame provenance and full-rotation-versus-tilt labeling. Earlier raw rotation column caveat is documented; final run separates tilt/full rotation. Research success/score remain null, current gripper remains position servo. Original Lift retention/Push penetration are unresolved.
- Further work needs a physically retained grasp and feasible narrow fixture/approach. Changes to grasp method, gripper shape, fixture relief or approach direction require separate approval. No such redesign was performed.

## Verified desktop follow-up — 2026-10-22 original grasp-based Insertion

Status: **three-action vertical grasp Insertion runner/geometry/recording implemented; no physically valid15mm success established in tested conditions**. See [current grasp Insertion status](GRASP_INSERTION_STATUS_2026-10-22.md) and [full report](../validation/insertion_grasp_20261022T123200/REPORT.md).

- Latest explicit user instruction restores pre-compression/grasp-height/insertion-tilt inputs; fetched Notion changes page also names them. This development authorization takes precedence over the older local effort-variable proposal; research decision originals were not silently rewritten. Horizontal push-insertion was rejected and not implemented.
- Added three grasp_insertion modules/config/tests; existing Lift/Push/Insertion/shared source, robot/flex properties, actuator gains/solver and raw data preserved. Distal-pad upper grasp plus simple28mm-long parallel walls gives a nominal27mm-gap path (5deg minimum robot-fixture margin1.512mm);80mm walls hit rear pads. Fixture and25%/.95H0/0–5deg values are development candidates, not final approved ranges.
- First approach had actual table contact despite a static path pass; added runtime guard and20mm open preapproach raise. Clean original-contact25% command could lift but lost bilateral contact during transport. Commanded compression and effective contact position differ from actual material measurements.
- Separate non-adopted pad solref .005/1 diagnosis retained grasp/transport; original slot contact reached raw16.164mm with4.110mm penetration, rejected as success. Corrected residual tilt-command cancellation and compared isolated slot .005/1; 5deg failed through inverted elements at12.213mm(.5ms)/10.821mm(.25ms);0deg at8.433mm. Matching failure is not convergence. No material/mu/gain/solver change or permanent contact adoption.
- Native runs10: eight new Insertion trials including diagnostic repeats/dt and two unchanged Lift/Push regressions.56 fast tests passed. Final5deg/.5ms repeat, including invalid termination, exactly matched; Lift/Push matched previous recorded trajectories exactly. Existing retention/penetration problems remain unresolved.
- Raw pressure/pose/deformation/geometry and full configuration/provenance retained; research_success/J_Insertion remain null. Point/leading-depth crossing does not prove full insertion, nor are contact counts real pressure areas. Actual real PiPER sensor/force/geometry fidelity and entry-contact/mesh convergence remain unresolved; property/Sobol work must remain deferred.

## 2026-11-03 B3–B5 research alignment — partial, force convention pending

Object profiles/property mapping, virtual k_eff calibration, approved score helpers and research CLI routing implemented. [Current bounded implementation report](../validation/research_b3_b5_20261103T134443/REPORT.md). Representative Push completed with J=.1788193/error8.239mm but max penetration1.245mm; dataset eligibility remains false. Virtual stiffness target.5 measured.513666N/mm has max contact penetration1.666mm and is not real-material calibration.9 final focused tests pass; prior71-test suite passed. Recorded Push Viewer verified.

Force control reads contact normals through unchanged position actuators, not actuator-output-as-grasp-force. Whether approved N means per-finger or bilateral sum remains a required user question; no default silently adopted. New Lift/Insertion force-based episodes and their Viewer checks have NOT run. Therefore B3–B5 is not yet complete. No production dataset/MLP/independent evaluation. Prior physical retention/penetration/inversion issues remain unresolved. Old data and source versions preserved.

## 2026-11-03 force convention resolved / bounded Lift–Insertion checks

User confirmed bilateral total contact-normal force[N]. Active research config and CLI now enforce `sum`; actuator output remains separate. Actual force-based settling replaced the previous fixed1s wait: common development controller criterion <=5% error for100ms,timeout3s (not research success threshold). [Full results](../validation/research_b3_b5_20261103T134443/REPORT.md), [raw-derived summary](../validation/research_b3_b5_20261103T134443/sum_analysis.json). This supersedes the previous force-question blocker; physical limitations remain.

132.75g/45mm squishy,original material/contact/gain: Lift command1.2N settled1.148964N,failed to lift/hold,J=0. Insertion1.5N settled1.433810N; one additional approved-action candidate2.9N settled2.778984N. Both stopped during lift when bilateral raw contact was absent; neither reached insertion/release evaluation,J=null. At2.9N candidate initial support upper bound1.317089N vsweight1.302278N,falling to.059486N atstop. Dynamic grasp/force tracking remains inadequate; no valid15mm success. No arbitrary mu/material/actuator gain increase.

Silicone-doll bounding-box calibration at35g failed to retain bilateral compression contact; no calibration fabricated and no doll task episode run. Raw curve/failure metadata preserved. Existing Push score.178819/error8.239mm and contactpenetration1.245mm remain prior evidence. Final focused tests12 PASS; prior full71-test run was not repeated. All three representative archives were replayed in actual MuJoCo Viewer with0m reconstructed-flex error at displayed frames; this does not validate physics or show insertion that never occurred. No production dataset/training/independent evaluation.

Viewer verification addendum: final process polling detected native shutdown SIGSEGV after theinitial rendered replays. Fixed passive-viewer GL lifetime by waiting for its owned render thread after close and isolating replay windows per process. Final3-window replay exits0,each displayed flex reconstruction error0m (`viewer_joined.log`). Final focused tests13 PASS. No physics reruns for theViewer fix.


## 2026-11-03 bounded physical-operation follow-up — partial improvement, NOT dataset-ready

Evidence: `validation/physical_operation_20261103T145607/verification.json`; exact code before/after and `changes.patch` are in that directory. Sixteen task attempts include three rejected/interrupted duplicate-gravity-compensation diagnoses. Three virtual calibration attempts: doll failed,35g cube target not matched,80g cube calibrated at0.500584508N/mm(R²0.99848). Failed calibrations were not used or fabricated. No Saltelli collection, MLP training, independent evaluation, package changes, or hardware control.

- **Preserved:** PiPER/flex core geometry, material Young's modulus/damping within each comparison, friction coefficients, actuator gains/limits, action domains and bilateral-total-N definition. `NormalForceServo` remains contact-force feedback through the position actuator; no promotion to calibrated hardware force. Menagerie already has robot `gravcomp=1`; an initially attempted extra bias compensation was rejected and removed. Original generated model XML content hashes still match the prior manifest. Legacy regression outputs were redirected into the new validation directory.
- **Contact change:** explicit `contact_model.solref=[0.004,1]` now applies to research table/pads and slot fixtures, replacing their20ms compliance in research runs. Legacy configs without this option retain their original settings. The default research config carries this numerical baseline; it is NOT real contact calibration. An impratio100 comparison was diagnostic only; baseline remains10. Original config is preserved. Effective stiffness still refers to the recorded virtual compression protocol, not measured real specimens.
- **Lift control/measurement:** trajectory derives its distance from actual collision-surface height; bounded100Hz height feedback compensates payload lag, with20mm catch-up travel limit. Braking-distance clearance v_limit²/(2a)=2mm for the representative action is a control margin, not a changed50mm score threshold. Evaluation starts at the FIRST actual50mm collision-surface crossing and lasts4s, including any subsequent undershoot. Bilateral contact-loss checks were ADDED to rise/settling/hold, not removed. Raw arm references are saved alongside compensated-free actual position commands.
- **Lift result, virtual80g/45mm cube:** total-force command2N,grasp.55H,acceleration.1m/s². At0.5/0.25ms,R_hold=0.974125/0.9811875; final collision-surface height51.91735/51.91378mm,peak penetration0.15553/0.14974mm. Both fingers retained contact throughout4s. The0.5ms height interval was49.89788–53.03768mm; brief below50mm intervals remain real failures of the strict criterion. World-vertical object-to-pad relative motion from grasp settling to final state was−1.841mm; height feedback does NOT prove zero slip. Do NOT claim this solves the actual132.75g specimen: weight1.3022775N exceeds1N ideal horizontal friction capacity at max total2N andmu=.5; the measured2N-condition support upper bound was only0.92755N.
- **Push:** actual final release is confirmed by continuous0.3s absence, with further retreat and resets on recontact. No relaxation of contact detection. At0.5/0.25ms,x displacement62.52190/62.57648mm versus70mm target; position error7.49846/7.44370mm,J=.241125/.246295. Peak penetration fell from prior1.24481mm to0.23256/0.23154mm. Three candidate-release recontacts were recorded at0.5ms; final evaluation interval had none. Finite soft-contact penetration and target error remain.
- **Insertion path:** recorded failure was a reachable final tilt with unreachable straight-Cartesian intermediate poses near wrist singularity. Continuous joint interpolation now reaches the SAME final tilt pose, with FK waypoints and the existing collision gate; joint limits, fixture geometry and collision detection remain active. The80g/3N/.8H/5° case reaches lift,transport,tilt,align,insert,release and evaluation. Slot gap remains0.9W=40.5mm; no chamfer/tool/shape change.
- **Insertion failure is preserved:**20ms walls misleadingly allowed15.571mm evaluated depth with4.406mm penetration and recontact; this is NOT valid insertion. With4ms walls,insert-end depth was2.17043/2.16764mm at0.5/0.25ms; peak penetration0.48855/0.48910mm. Robot–fixture contacts remained0. At0.25ms the lower-half object width at insert end was45.5735mm, wider than40.5mm gap. Final confirmed-release+.3s depth was0.30264mm,J=.0201758,37 candidate-release recontacts recorded before the final contact-free interval. This minute depth is comparable to contact-radius/penetration scales and does NOT establish valid partial insertion. Target15mm failed. Min tetra volume ratio.8523 and zero warnings establish only numerical observations, not physical calibration. Post-release convergence is NOT claimed: the0.5ms run still used the old release controller; only pre-release insert-phase physics is directly comparable.
- **Checks:** final full isolated regression84 tests passed; research-config follow-up13 passed. Actual Viewer smoke opened/closed Lift,Push,Insertion. All1219/586/1533 representative frames were restored kinematically with0m flex-coordinate discrepancy, no physics rerun. Use existing `minimal_scene/replay_episode.py` with `lift_clearance`, `push_release`, `insertion_dt025` run directories, in that order.
- **Before data collection:** resolve actual specimen force/friction/contact calibration and feasibility under approved total-force bounds; establish acceptable penetration/shape accuracy; resolve slot-entry blockage without changing research intent; verify meaningful Insertion and identical final-release-controller timestep comparison. No new success tolerance or research-score formula was adopted. Full three-task physical validity remains UNRESOLVED.


## 2026-11-03 softer-material representatives — exactly three attempts, numerical failures preserved

User explicitly expanded the uniform k_eff domain to0.01–1.0N/mm (mass10–200g and table friction0.1–1.0 unchanged; controlled gripper friction0.5). Evidence: `validation/soft_material_20261103T190152/verification.json` and `reference_manifest.json`. The controller source matches the preceding final preserved source; no action, score, timestep, solver, gain or geometry changes were made. Initial qpos/qvel/ctrl match the corresponding references exactly. Actual timestep0.5/0.5/0.25ms and masses80/132.75/80g were preserved; the old Insertion config's0.5ms field was normalized to its actually executed0.25ms in the new copy.

Existing gravity-free compression calibration, target0.01N/mm:80g fit0.010388769N/mm at Young245.818912Pa,R².998294;132.75g fit0.010168171N/mm at Young239.884312Pa,R².998162. Both satisfy the existing±5% criterion. Lift and Insertion share the same80g calibration. These are virtual protocol fits, NOT real specimen calibration. Table sliding friction1.0 was verified both in compiled model and actual contact records. All four pad sliding coefficients remain0.5; the episodes ended before any pad contact.

Exactly one Lift,one Push,one Insertion were executed. All stopped at0.070s in initial `settle`, before task approach, with `numerical_invalid: Observed tetrahedron inversion`. J remains null/uncomputed, not a fabricated0 or success. Last inverted-element counts16/36/13; minimum volume ratios−.031136/−.060475/−.025704; maximum applied penetration0.7767/0.8119/0.7082mm respectively. No parameters were retuned and no task was repeated. No Saltelli dataset,MLP or independent evaluation. Valid task performance is not established for these very soft loaded scenes.

New copies of configurations,calibration curves/fits,model XML,initial/final states,CSV/contact events,trajectory NPZ,provenance and errors are preserved under `validation/soft_material_20261103T190152/{lift,push,insertion}`. Original references remain untouched. Existing replay viewer opened all three new archives successfully; these show only the early deformation/failure, NOT the intended robot task motions. Range regression15 tests passed without additional task episodes.


## 2026-11-03 failure-aware evaluation and fixed k_eff0.5 representatives

Evidence: `validation/failure_evaluation_20261103T201659/{termination_audit.json,verification.json}`. Exactly one Lift,Push,Insertion; reference configs from `soft_material_20261103T190152`. Only material target changed0.01→0.5N/mm; mass80/132.75/80g,45mm cube,mu_table1,mu_grip.5,actions,initial qpos/qvel/ctrl,actual0.5/0.5/0.25ms timestep,gains,geometry and existing Lift controller preserved. Uniform stiffness domain remains0.01–1.0;0.5 is a representative fixed test, NOT a new range. Calibration80g:0.500584508N/mm,Young13780.419867Pa;132.75g:0.513665919N/mm,Young13702.724104Pa. Both existing virtual±5% fits; not real material calibration. All baseline-file hashes verified unchanged.

`research_tasks.py` retains contact-loss detection but cancels subsequent carrying/correction after recoverable physical failures and observes safely: Lift until the existing remaining evaluation deadline (or4s stationary observation if failure preceded a planned lift),tracking any actual first50mm crossing and its4s interval; Insertion releases in place and measures+.3s; Push contact-not-found observes confirmed contact-free+.3s without inventing a zero position score. No qpos teleport or changed gains/force actions. Raw approved score functions unchanged. Recoverable reasons include bilateral contact/force loss,unsettled force,contact not found,insufficient mouth clearance,aperture miss and height correction travel limit. Motion bounds and failure events remain recorded. Collision-gated/unsafe routes,robot–environment contact,user Viewer close,and undefined actual release remain bounded/unscored; execution/IK failures are not forced to proceed.

Numerical checks retained:tetrahedron inversion,NaN/Inf states and warnings; explicit nonfinite flex/metric and numerical-diagnostic logging added. The old k.01 failures at.070s had16/36/13 inverted elements with negative volume ratios despite finite state and zero solver warnings: lost FEM geometry validity, NOT an arbitrary elapsed-time limit. Numerical failure during failure observation also invalidates any score. `numerically_valid`,`evaluation_complete`,`score_valid` distinguish completed observations from numerical/unevaluated results. A physical-failure label alone never forcesJ0; Lift hold fraction,Push position sigmoid/fall rule andInsertion depth×shape/outside rule remain observation based. `score_valid` means numerical/timing eligibility only, not calibrated physical accuracy;production dataset eligibility remains false.

Results:Lift completed,J=0.974500,R_hold same,final collision-surface height51.9108mm;brief below50mm intervals retained. Push stopped during push at3.770s with one inverted tetrahedron,min volume ratio−0.00071164;J=null,numerically_valid=false,score_valid=false;no retuning or rerun. Insertion completed actual release+.3s,J=0.0201600,final observed depth0.302400mm;15mm goal failed. Residual contact penetration still requires physical review; tiny depth is not proof of valid insertion. Full phase histories,raw contact/actuator/deformation trajectories,configuration/calibration/provenance,final integration states and any numeric diagnostics preserved.

Termination regression8 tests plus existing research-spec15 passed;engine doubles only,no additional task physics episodes for those tests. Viewer opened/closed all three NEW saved archives. All recorded frames restored with0m flex discrepancy. No Saltelli,MLP,independent evaluation,physics parameter retuning or further Lift-slip optimization. Source before/after and unified patch retained in the new directory.
