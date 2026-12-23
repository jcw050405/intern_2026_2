# Saltelli collection implementation plan

Approved scope: D=6,N=128,AB-only first/total-order design,1024 rows/task. No physical-model improvement,MLP or evaluation experiments.

- [ ] Update approved domains and Insertion height; test validation boundaries.
- [ ] Generate and freeze seeded12D Sobol A/B and AB_i rows; test matrix identities,counts,units and reproducibility.
- [ ] Persist sample/config/calibration/episode/result lineage; test valid-row reuse,invalid-row halt and exact ordered completeness. Existing calibration and CPU3.13 task runner remain unchanged.
- [ ] Run first A row once/task as retained pilot rows of the frozen design. Only launch remaining sequential headless rows if all pilots yield valid scores. Stop immediately during main collection on invalid/unscored rows,keeping rows and matrix ordering. No replacement/deletion/imputation.

Existing simulation environment is unchanged;SciPy1.16.3 is isolated under this collection for design generation only. Small unit tests use doubles rather than native task episodes. Original source snapshots and dataset source fingerprints prevent mixed-version resumes.
