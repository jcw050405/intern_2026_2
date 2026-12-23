# Approved CPU physical validation
Status: completed within the bounded diagnostic scope. Measurement fixes verified; contact/grasp physical validity remains unresolved as detailed in REPORT.md.
Original environment 3.13.0, no GPU, no material/friction/gain tuning. Original source/data/benchmark hashes preserved.
Sequence: measurement regression; baseline same-input traces; isolated observer correction; compression/Lift/Push dt 1/.5/.25 ms as needed; bounded Newton accuracy checks; arm holding and force diagnostics; tests and report. Initial cap 30 short episode/diagnostic executions, no full task implementation or Sobol.
Use source copies and unique run directories. Research decisions remain unchanged.

Final evidence: REPORT.md, analysis.json, verification.json. 22 diagnostic attempts (21 completed, one pre-step implementation failure), six existing regression episodes; no additional parameter sweep. Original checked files unchanged. Corrections live only under working/minimal_scene.
