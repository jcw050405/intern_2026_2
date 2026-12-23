# Current research decisions — source: 2026-10-07 final integration

**Source of truth**: `source/연구계획_최종통합_2026-10-07.md`, especially sections 0, A1–A9, B1. The source's appendix contains historical versions. Its phrase "final" means the latest consolidated handoff, NOT completed experiments or full approval of all numerical proposals.

## Goal and hypotheses — user-confirmed direction
Research title: **Task-aware Selective Probing for Deformable Object Manipulation**.

Question: can the robot measure only the **task's Sobol-total-effect top-ranked physical property** while approaching full-probing task performance and reducing real probing time?
- H1: the importance/ranking of properties changes by task; assess direct Sobol sensitivity of simulated task scores.
- H2: selected 1-property probing (C2) improves task score over no probing (C0).
- H3: C2 maintains performance close to full probing (C1) while reducing probing cost.
- Do not assume H1/H2/H3 are proven. Equivalence/noninferiority margin, statistical criteria, actual experimental repeats remain pending.
- This is NOT a general world model or an ACT/VLA/RL policy-learning project.

## Current tasks and properties — user-confirmed direction
Current tasks: **Lift**, **Push**, **Insertion**. `Drag` is superseded. `Safe Lift` has been renamed `Lift`.

Current property candidates:
- `m`: payload mass (kg or g); to be estimated via PiPER joint effort and matched lifting, pending real resolution results.
- `k_eff`: effective compression stiffness (N/mm or N/m); estimate from compression force–displacement slope if force scaling is calibrated. An effort–displacement slope is only a proxy until calibrated.
- `mu_table,eff`: effective object–table kinetic friction coefficient, dimensionless; practical probing methodology not yet settled and depends on hardware-speed work.

Excluded from selection/prediction as independently probed properties: `c` (damping), `mu_grip` (gripper friction). These remain controlled simulator physical settings where needed; do not automatically delete their physical effects. Compression-release *recovery observation as a probe* has been explicitly removed.

Controlled physical samples: near-identical ~30×30×30 mm deformable blocks. Distinct everyday object shapes are NOT part of the core quantitative dataset without a shape model; optional later external qualitative/robustness check only. Same body + same carrier + varied internal mass is a **candidate**, not yet validated or approved as manufactured samples.

## Comparison conditions — confirmed
- C0: measure **zero** of m/k_eff/mu_table; choose a task action by expected score across all three uncertain properties.
- C1: actually estimate **all three** properties; do not treat as oracle access to true values.
- C2: measure task-specific Sobol total-effect **top one** property; integrate expected score over uncertainty in the other two.
- For all, use the same score prediction model, action space and search budget; only the supplied property information differs. True simulation labels may be logged for scoring/evaluation but may not leak into action selection.
- Sobol influence and the value of measuring a property are different; comparative experiments H2/H3 are indispensable.

## Confirmed task goals
**Lift**
- Desired object bottom height: 50 mm above the tabletop.
- Hold duration: 4 s after reaching that height.
- Historical nominal vertical lift speed: 20 mm/s. Its relation to a newly proposed acceleration control parameter needs specification.
- Shape-preservation score: below or equal 10% compression receives no deformation penalty; use inherited approved shape score formula below.

**Push**
- Desired displacement of object center: 70 mm.
- Contact tool: outside of closed gripper.
- Final object center measured 0.3 s after actual release of contact, not merely after the command finishes.
- Position-score sigmoid form approved; numerical shape coefficients `r_pos`, `s_pos` NOT approved.

**Insertion**
- Goal: partial insertion plus minimizing unnecessary deformation.
- Approved insertion depth 15 mm.
- Target insertion and gripper-closing speeds: 10 mm/s each; actual force-mode semantics and transition to holding remain to be verified.
- Use gripper **effort command**, rather than compression-rate command, as the first proposed action variable direction; concrete numerical range is pending.
- No automatic regrasp as an assumed part of the main task.

## Task score details and approval states
Lift inherited approved score:

```text
compression(t) = max(0, [W0 - W(t)] / W0)
epsilon = max_t compression(t)
delta = max(0, epsilon - 0.10)
Q_shape = [1 + exp(-0.08/0.03)] / [1 + exp((delta-0.08)/0.03)]
J_Lift = R_hold * Q_shape
```

- If target height is never reached, score zero. `R_hold` is the achieved fraction of the 4-second holding interval.
- Compression 10% tolerance and `0.08 / 0.03` shape-score parameters are inherited approved values; do not silently replace actual object width by commanded gripper opening.

Push approved score form:

```text
Q_pos(d) = [1 + exp(-r_pos/s_pos)] / [1 + exp((d-r_pos)/s_pos)]
J_Push = Q_pos(d)
```

- `d`: distance from actual object-center position after 0.3 s post-contact-release to fixed target center.
- Object falling off table gives score zero.
- `r_pos` and `s_pos` remain **unspecified**; old 5 mm/1–2 mm illustrative values are not approved.

Insertion:
- **Approved objective**: insertion success + low unnecessary deformation.
- Proposed but **NOT approved**: 27 mm slot, partial depth score, position/angular smooth penalties with 3 mm / 5° scales, 10% deformation tolerance and 18% penalty inflection, 0.3 s after gripper release, product of three score terms. Do not encode as immutable score without user approval.

## Proposed action variables — NOT automatically approved
Latest proposal bundle (source A4.2):

| Task | Variables | Latest proposed values | Status |
|---|---|---|---|
| Lift | gripper effort, grasp height, upward acceleration | 0.5–3.0 command units; 0.30–0.70 H0; 0.05–0.20 m/s² | whole latest bundle awaiting approval; height interval existed in older approval |
| Push | push speed, contact height, lateral offset | 10–50 mm/s; 0.20–0.60 H0; -0.15–+0.15 W0 | latest bundle awaiting approval, though first two intervals existed in older approval |
| Insertion | gripper effort, grasp height, entry inclination | 0.5–3.0 command units; 0.70–0.85 H0; -10° to +10° | effort-variable direction approved, height provisionally held, numerical range/inclination awaiting approval |

Insertion inclination means rolling object left/right about gripper-closing axis to enter with a lower corner first; not yaw. Proposed 27 mm slot must be physically checked for gripper interference, and is not approved.

Historical Grasp/PUSH/Drag motion control parameters in simulation files are for the *old development setup*; do not quietly merge with these latest action-variable proposals.

## Property ranges / prior distributions
- Mass: **range & distribution undecided**; user will provide.
- Effective table friction: **range & distribution undecided**; user will provide. Old 0.1–1.0 uniform is not current default.
- Effective compression stiffness: `0.1–2.0 N/mm` log-uniform is **an assistant's proposal awaiting approval**, not user-approved. Also E (Pa) != k_eff (N/mm); the MuJoCo `young` field cannot receive k_eff directly.
- Old `E=5–1000 kPa, c=0.001–1 s, mu_grip=0.1–1.5, mu_table=0.1–1.0` belonged to replaced 4-property design. Keep only as legacy source context.
- Standard Sobol sampling assumptions and feasibility constraints must be established before sampling. Do not delete infeasible sampled rows afterwards without accounting for distortion.

## Probing methods / approval
- Mass: matched unloaded/loaded PiPER joint effort lift, PhysCaP-style gravity / Jacobian estimation. Empirical PiPER mass resolution has **not** been supplied in this source.
- Stiffness: measure force/effort **while compressing**, with displacement; do not restore the 5-second recovery observation from the deprecated `c`-probing plan. Proposal: 2 mm/s, to 10% total width compression, fit 2–10% section; this *new k method bundle is not yet approved* even though some old E-probing movement values had prior approval.
- Table friction: short pushing and object-motion observation; whether a free-deceleration estimator is suitable awaits speed measurements; no new free-deceleration strategy is declared approved.
- The preferred probing-time boundary communicated by the user: `T_probe = time estimate becomes available − first object contact`. Handling C1 overlapping actions, failure, retries, return time, etc. remains to be finalized; do not sum independent step durations twice or claim shorter time based solely on number of measured properties.

## Simulation / model and sensitivity pipeline — confirmed direction
1. Draw structured `(theta, u)` samples: theta = (m, k_eff, mu_table), u = 3 task-specific action variables (if latest 3-variable proposals are retained), hence provisional D=6.
2. Run MuJoCo, record true task score `J` along with inputs, configuration and seed.
3. Use the **same score dataset** for direct Sobol total-effect computation and fitting `J_hat = f_task(theta,u)`.
4. Select C2 property as top **among 3 physical properties**, not top among all 6 inputs.
5. For each candidate action `u`, maximize expected predicted score over unknown properties conditioned on what C0/C1/C2 actually measured. Integrate uncertainty, do NOT plug in only mean physical parameters.
6. Develop, freeze the model/score/sampling/selection criteria, then run independent simulation and real evaluations for H2/H3. Do not tune from final evaluation results.

Provisional recalculation if 3 physical + 3 action parameters are retained:
- SALib-style Saltelli count, N=128, `calc_second_order=False`: N × (D+2) = 1,024/task, three tasks = **3,072** jointly used for Sobol/model training.
- Development: 300 (retained older start budget).
- Independent evaluation: 1,200 (retained older start budget).
- Total: **4,572**. This is a conditional arithmetic update, not evidence that 3,072 episodes have been run.
- Old D=7 starting plan: 3,456+300+1,200=4,956, preserved as history, not today's current 3-property count.

## Important literature anchors and limits
- PhysCaP (2026): idea for joint torque-based mass sensing; reported approximately 38.1 ± 26.0 g MAE under its conditions. **Not** PiPER's experimentally verified mass resolution in this project.
- PokeFlex: comparison values for practical force–compression slopes; does not establish our sample distribution.
- Wiggle and Go!, Poke and Strike: active probing/information-value framing. They do not guarantee Sobol top-1 probing is optimal.
- See the full source section A8 for papers and precise scope of citations.

## Numbered research decision ledger
Source B1 retains items 1–20. Do not renumber them or mark pending tests completed. Important: items #1 mass resolution, #2 maximum velocity, and dependent friction #7 await separately collected results. #3 gripper force conversion/resolution remains unverified. #4/5 and #10–16 include approval-pending proposals. #6 excludes recovery probing; #8 excludes c and mu_grip as inferred input properties; #9 confirms current three tasks.

## Explicit user decisions 2026-11-02 / B3–B5 implementation authorization 2026-11-03

This section supersedes conflicting earlier pending/proposal labels above; historical text is preserved. Core physical samples:45³mm132.75g squishy and50×60×50mm35g silicone doll;50³mm77.82g wood separate robustness. Uniform physical domains:m10–200g,k_eff.1–1N/mm,mu_table_eff.1–1. Lift:grip command.3–2N,height.3–.7H,acceleration.05–.2m/s²;50mm/4s;J=R_hold×approved10%-tolerance shape sigmoid. Push:speed10–50mm/s,height.2–.8H,offset±.15W;distance is not an action;70mm object goal,+.3s after release;sigmoid r5mm/s2mm,fall0. Insertion:grip command.3–3N,height.7–.85H,tilt±10°,gap.9W,depth15mm/speed10mm/s;+ .3s after release;J=clip(depth/15mm)×sameShape,fullyout0,no extra pose score.

User also approved D435i common front-face/EE alignment and the6D/Task Saltelli N128/1024Task/3072total pipeline,development441/independent882/4395initial budget,98 common scenarios/Task across C conditions,Task mini-batch MLP,0/3/1 information barrier,1000/1/100 property combinations,8-start Adam lr.03/max50 with[0,1] normalization and same action domains/settings. These pipeline/sensor parts are NOT implemented or executed by B3–B5. No unmeasured actual truth may enter action selection.

User explicitly confirmed on2026-11-03: the grip-force research action is the SUM of the two fingers' contact normal forces, in N. Lift.3–2N and Insertion.3–3N are bilateral totals, not per-finger values and not position-actuator outputs. Active research config/CLI now enforce sum. This resolves the earlier pending question. The virtual k_eff compression protocol separately records per-face compression force; it is not silently doubled by the task-action convention.


## Explicit user decision 2026-11-03 — softer stiffness prior

User-confirmed; supersedes the earlier0.1N/mm lower bound: independent uniform physical domains are mass10–200g, effective stiffness0.01–1.0N/mm, table friction0.1–1.0. Gripper friction remains the controlled value0.5. The representative material-change request targets k_eff0.01N/mm and table friction1.0 while preserving each saved task's mass, geometry, action, actual timestep and controller. k_eff is mapped through the existing virtual compression calibration, not assigned directly to Young's modulus. No change to action domains, scores or permission to collect Saltelli/training/evaluation datasets.
