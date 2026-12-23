# 2026-10-17 small CPU / GPU validation

Status: **executed engineering benchmark**, not validated research experiments or changes to research decisions.

Full report, raw logs and reproducible scripts: [benchmark report](../benchmarks/20261017T214053_minimal_gpu_validation/REPORT.md).

- Original CPU environment remains MuJoCo 3.13.0. Existing source/config/results/docs (53 hashed files) were unchanged; Menagerie remains at its previous revision.
- For the unchanged 3.5-second PiPER+flex visual-demo compression episode, CPU 1/2/4/6 workers measured 812/1582/3046/4368 aggregate steps/s including initialization and CSV output. Six workers delivered 5.38x single-worker throughput.
- Separate local environment with MuJoCo 3.16.0 + mujoco-warp 3.16.0 + Warp 1.18.0 executed the original 3D flex/discrete/Newton model on both RTX 2080 Ti cards. Elasticity, damping, actuators and independent table/pad friction application were observed in diagnostic GPU execution.
- Warm GPU physics-only throughput: batch1=357, batch6=1637, batch32=6637 steps/s. Two independent batch32 processes completed 64 episodes at 12802 steps/s from a shared ready barrier to both process exits. This GPU boundary omits the original full per-world CSV observation pipeline and must not be described as proven production speedup.
- CPU313 and CPU316 agree to roundoff in this replay. GPU differs: 0.318 mm final-center error, 0.519 mm maximum vertex error; sampled maximum penetration 1.278 mm versus CPU 1.058 mm. Both CPU and GPU have below-table vertices. Physical validity remains **unresolved**.
- Cold first GPU physics call took 155.6 s. A warm E-model replacement diagnostic took about .255 s, excluding full graph recapture. Flex stiffness has no per-world batch axis in the tested backend; filling batch32 is not guaranteed for continuous structured samples.
- Recommendation: **six CPU workers for the current heterogeneous workload**. GPU batch6 was slower even under a favorable physics-only boundary; further GPU expansion/optimization was stopped. GPU adoption remains conditional on a useful material-sharing batch structure and physical validation.
- Conditional 4,572 repetitions of this development episode extrapolate to about 61 min at six CPU workers. This is not a runtime prediction for final Lift/Push/Insertion.
- GPU contact readback requires canonical `contact.geom[]`; deprecated `geom1/geom2` were not populated by the tested copy API. Transient float-cast warnings were retained in logs and remain unresolved; no engine changes or warning suppression were applied.

No new research priors, task action ranges, scoring thresholds, success conclusions, or Sobol datasets were adopted or generated.
