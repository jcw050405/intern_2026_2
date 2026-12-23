# Approved cause isolation

Status: completed. 17 attempts, 15 completed and two engine-unsupported NoSlip conditions. No further simulations planned in this scope. See REPORT.md, analysis.json, verification.json.

Scope: PiPER + 3D flex, MuJoCo 3.13.0 only. Original source/data and previous validation immutable. No mass/elasticity/friction/gain changes. No task success claims.

Use 0.5 ms, supported by prior 0.25 ms comparison. Prepare one full reused Grasp replay with full integration-state snapshots (close/lift). Check replay against old saved trajectory. Branch 4-second holds from exact lift state. Restart reference must match uninterrupted trajectory.

Hypotheses and bounded interventions:

1. Reference, arm-only welded at measured lift pose, gripper-only welded, both welded: isolate robot/control effects. This is an ideal diagnostic apparatus, not a realizable PiPER controller. Welding removes selected joints and bakes exact measured body transforms, rather than adding soft equality constraints or resetting robot qpos every step.
2. Pad-only solref .01/1; pad-only solimp .95/.99/.0001/.5/2; both; both with welded robot. Keep table unchanged. Hold-only switches share original lift state; one full-prefix replay with both checks initialization history.
3. Normal stiffness-only and damping-only changes can be represented by direct solref values. Positive .02/1 corresponds to direct -2500/-100 under the documented scaling. Use -10000/-100 (stiffness 4x) and -2500/-200 (damping 2x), not a misleading change of damping ratio. These coefficients are constraint-space parameters, not material modulus or calibrated N/m. First validate direct-format equivalence in a small regression.
4. noslip_iterations=10 reference and welded holds diagnose soft-friction drift; not a permanent solver choice. Check warnings, force balance and computational cost.

Initial ceiling 20 diagnostic episodes; target 14 including full preparations. No broad sweep. Save complete actual models/states/configuration, contact force axes/time, per-joint errors/limits, contact velocities, material nodes in pad-local coordinates, tetra deformation and balance residuals. Stop with limitations if physical calibration is missing.

Evidence-driven addition within ceiling: measured soft finger-coupling error 0.548 mm explains nearly half of final gap-command mismatch. Add equality solref .005/1 (only in one diagnostic) to isolate this contributor. NoSlip rejected by discrete+flex engine; do not patch engine. Add impratio=100 with free and welded robot to probe friction regularization instead. Total target 17 attempts, including unsupported cases.
