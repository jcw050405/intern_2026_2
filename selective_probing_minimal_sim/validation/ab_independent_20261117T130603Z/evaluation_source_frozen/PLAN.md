# A/B frozen independent evaluation

User authorization: 588 new Lift/Push task episodes (98 scenarios × 2 tasks ×
3 conditions), 2026-11-17. Do not modify A/B, simulator, task scores or controls.

Design seed 2026111703. One shared set of 98 properties: 84 fresh independent
uniform draws plus 8 property corners and 6 face centers, shuffled before execution.
Boundary cases are a declared stress stratum, so the pooled mean is not an
unbiased continuous-prior mean. Reject exact training-property/6D duplicates.

Reuse B selectors and seed 20261117. C0 no information, C1 all three true
properties as noise-free virtual estimates, C2 mass only as a noise-free virtual
estimate. These are ideal-information comparisons, not sensor performance.
Freeze all 588 selections before running. Use pointwise f(theta_true,u) for MLP
accuracy; retain conditional expected f separately for action-selection metadata.
No additional random-action task episodes; no whole-6D accuracy claim.

Reuse collect_parallel.execute_worker/run_coordinator, their cache locking,
EpisodeExecutor, safety checks, full lossless episode logs and durable receipts.
Six workers, one BLAS thread each, original base config and .5ms timestep.
The executor's required virtual stiffness calibration is retained and recorded
as calibration overhead, not extra task-score evaluation samples.

Abort new scheduling after 3 consecutive null outcomes in the same Task/C group;
valid J=0 resets the streak. Drain already-running rows. Existing infrastructure,
input-integrity and disk guards remain. No failed-row retry or automatic resume.

Report original nulls and derived Push-null->0 separately. Never impute Lift
null or pending rows. Paired differences use common defined pairs and report n.
Preserve A/B and original collection files. Only new files in this directory.

Plan: unit-test design/stop/score handling; freeze and check inputs; review the
wrapper; execute up to 588 task episodes; analyze actual outcomes and check
initial states within each completed task/scenario triple. No retraining/Sobol.
