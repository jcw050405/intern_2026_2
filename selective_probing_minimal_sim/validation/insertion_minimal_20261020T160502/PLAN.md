# Approved Insertion minimal implementation ledger

Approved brief: current user request, geometry before runner. Preserve all existing sources/data/model/env. Add fixture only. Position-servo engineering baseline, no effort claims. 15mm depth, 10mm/s insertion and gap-closing targets. Narrow27mm candidate only. Independent static review at end required by executing-plans. No Git root; hashes and isolated results replace commits/worktree. Keep validation records rather than delete workspace per user preservation instruction.

1. RED/GREEN geometry helpers; inspect existing shape/relative pose and forward kinematic corridor, wide then narrow. Gate before runner.
2. If wide passes, additive scene, observation, runner/tests. Current material and servo unchanged.
3. Six bounded native episodes, max8. If narrow blocked, do not run collision path; use wide for repeat/dt validation and document budget ruling.
4. Analyze, independent static review, fixes/tests; report/status update and preservation verification.

Ruling: geometric kinematics may use an ideal rigid carried pose in scratch data only, explicitly no claim of maintained physical grasp. Actual simulation never teleports after initialization. Narrow gate failure is recorded, no geometry/controller redesign without approval.

Task1 complete: geometry tests5/5. Wide42mm min clearance2.485mm; narrow27mm max overlap4.986mm, stop before physics.
Ruling: replace blocked narrow native runs with wide repeats/dt; six episodes remain (wide.5ms x3, wide.25ms x1, Lift x1, Push x1). Narrow will have zero-step gate record, not counted as physics episode. No grasp/fixture redesign.

Task2 complete: additive runner/observer/config and failure tests. Initial physical wide run stopped at6.16s in transfer_up, no object transport. No tuning.
Task3 complete: six baseline native episodes plus one post-review regression =7<=8. Narrow gate0step. Three initial .5ms runs and final fixed .5ms arrays exactly identical; dt.25 same raw preparation failure. Lift/Push exact prior trajectories.
Task4 review: NaN clock/archive logging and force frame provenance RED→GREEN; direct-test registration fixed after count reproduction. Final fast suite37/37. No further native runs. Documentation and preservation verification pending.
Ruling: physical preparation failure terminates experiment rather than teleport/regrasp; later insertion phases remain unexercised in native runs. No claim of dynamic slot validation or physical accuracy.

Final observation audit: full rotation angle was mislabeled as tilt; yaw-only unit test RED→GREEN and separate metrics added. Eighth and last native episode reserved to verify final observation code. Earlier raw files retained with definition caveat. Final test target38, no more physics runs.

Final state: verified8 native episodes (ceiling reached),38 unique fast tests PASS. Five .5ms arrays exactly equal including both fixes. Physics/native and file/provenance checks PASS in verification.json. Original797/798 tracked files unchanged; only authorized technical status doc changed after matching backup. New status/report saved. No additional simulations.
Earlier Task4 “37/no further” entry records the prior checkpoint; final measurement-definition audit superseded it with the eighth approved correction check. No runtime scope expansion or physics tuning.
Outcome: bounded implementation/diagnosis complete; real insertion unvalidated. Narrow fixed nominal grasp blocked. Wide transport preparation failed. Further grasp/fixture/approach redesign requires separate approval and was not performed.
