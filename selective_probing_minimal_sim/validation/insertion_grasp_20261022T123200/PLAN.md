# Approved grasp-based Insertion implementation ledger

Current user instruction is binding: pre-compression command fraction, grasp height ratio, insertion tilt (about closing axis); keep original grasp/transport/downward insertion. Earlier horizontal C rejected. Local older effort variable superseded for this development by explicit user instruction; final research ranges/score not set.15mm/.01m/s from local approved decisions.

1. Geometry with actual collision meshes and full IK paths; inspect upper distal-pad grasp, tilt and plain two-wall placement only. No special grasp fixtures/tools.
2. One physically meaningful baseline precompression and upper grasp; only reasoned small alternatives. Material/servo/solver/contact unchanged.
3. Transport before slot entry; real state/shape/contact diagnostics. Test .5/.25ms, repeat and Lift/Push regression when candidate runnable. Initial native target<=8, hard bounded audit<=10 only if evidence warrants and recorded. Never full grid.
4. Independent static review required by executing-plans; RED/GREEN tests; report/status and preservation verification.

Non-Git root: additive files, isolated validation and hashes replace worktree/commits. Preserve all old evidence and model. Fixture candidates are simple fixed parallel boxes + floor, no fixtures holding object or relief cuts that assume new hardware. If this is insufficient, report and stop rather than redesign task/model.

Ruling: pre-compression means commanded jaw gap W0*(1-c), not guaranteed actual compression. Tilt axis is the gripper closing axis; fixed top approach orientation/fore-aft contact alignment are setup, not extra learned actions. No actual hardware force claim.

Geometry: exact Ry90 upright orientation crosses near-zero wrist joint. SVD smallest value~1e-9, residual~12micrometers lateral. Use explicit numerical position20micrometers/angular10microradians thresholds; record achieved errors rather than pretending physically exact. These are IK computation tolerances, not task success/contact tolerances.

Trial1 (.20/.95/5deg, far slot) lifted object33.35mm then raw contact loss during lift, maximum penetration2.612mm. New trial2 .25/.95/5deg, simple same walls atx.51/mouthz.375, lift40mm (10mm lower fixture), carries40mm instead90mm. Changes are action plus scene placement, not material/gain. This is feasibility search, not isolated causal attribution. No full grid.
Review fixes: bilateral contact guard, actual table collision guard, measured closing-axis tilt and direct test registration RED3errors→GREEN13.

Trial2 aborted actual robot-table contact during approach at .6835s. Audit found trial1 also had12 recorded table-contact frames: trial1 is not a clean valid transport test. Keep raw evidence, do not call it a physical insertion success. Fix path by20mm open-gripper preapproach raise before reorientation; no collision masks/gains changed. RED clearance order→GREEN14. Trial3 same candidateB values with path fix.

Trial3 clean approach/lift but bilateral loss during transport; actual25% command gives only9.23% band compression atgrasp and maxpenetration3.224mm. Increasing action further would exacerbate ambiguous contact. Trial4 separate diagnostic pad solref .005/1 instead .02/1, no material/mu/gain/solver change. Latest user expressly authorizes necessary contact-setting comparisons without permanent adoption. This changes normal compliance and tangent regularization together, no individual causal attribution. Config isolated, default original unchanged. Native running count4 new+2 regressions=6.

Trial4 diagnostic pad .005 reached rawdepth15 but maxslotpenetration4.110mm; physical success rejected. Audit found actual-pose resets erased remaining tilt command after tilt. RED pure tilt target ref test, persist absolute Rtilt through align/insert. Trial5 additionally isolated slot solref .005/1, pad .005 retained, material and table original; default config untouched. This trial changes slot contact and fixes command tracking simultaneously, so no single-factor causal claim. Bounded audit goal9 native total (7 grasp tests+2 regressions) rather than8, justified by slot penetration diagnosis; hardmax10 remains.

Canonical new CLI default now candidateB actions/nearby scene, original contacts retained; old new-config text archived under source_v1. Diagnostic overrides remain only local validation configs. Final comparison two native episodes reserved; total9 including2 unchanged Lift/Push. No additional grid.

Final5deg stronger-slot condition inverted at entry lip in .5ms, identical .5ms replay, and .25ms. Preserve numerical_invalid, not success. Last native budget slot tilt0 only, same pad/slot diagnostic and other actions: test corner-first loading. Total10 incl2 unchanged regressions, no further runs or grid/mesh changes.

FINAL: bounded verification ended after10 native runs (8 new grasp Insertion,2 unchanged regressions).56 fast tests pass. Same final5deg/.5ms invalid trajectory exactly repeats; Lift/Push match prior arrays. verification.json evidence_checks_passed:1009/1010 existing files unchanged, only authorized status doc updated with before backup. All runtime source/config hashes matched snapshots. Default contacts unchanged; diagnostic overrides remain explicit separate files.
Outcome: geometric grasp-based path exists in simple shortened-wall candidate; original contacts fail transport; pad-only raw depth crossing rejected for4.110mm penetration; stronger-slot5deg at both dt and0deg all invert elements. No accepted physically valid insertion success. No more simulations; mesh/material/gripper/tool/task changes not performed. Property/Sobol work deferred. Report/status updated with explicit user instruction precedence and pending research approvals.
