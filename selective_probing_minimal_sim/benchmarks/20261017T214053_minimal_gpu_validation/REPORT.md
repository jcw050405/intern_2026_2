# CPU / MuJoCo Warp small validation — 2026-10-17

Status: executed engineering validation; not final Lift/Push/Insertion experiments, physical calibration, Sobol analysis, or approval of research parameter ranges.

## Decision

Use unchanged MuJoCo 3.13.0 with six isolated CPU workers for the current heterogeneous research workload. GPU physics works on both RTX 2080 Ti cards, but the measured six-world GPU batch is slower than six CPU workers even before charging full observations and logging. The 32-world homogeneous GPU result is promising only for workloads that can actually fill batches sharing flex stiffness. No larger batches, engine patches, timestep changes, solver reductions, rigid substitutions, or production parallelization system were attempted.

## Scope and preservation

- Hardware: Intel i7-9700, 8 physical cores / 8 threads; 62 GiB RAM reported by Linux; RTX 2080 Ti x2, each 11,264 MiB, sm_75; NVIDIA 595.99.02, driver CUDA API 13.2. Both GPU devices were used independently; no single simulation was distributed between GPUs.
- Existing environment: `/home/rllab/selective_probing_sim/.venv`, Python 3.12.3, MuJoCo 3.13.0. No installation or edits in this environment.
- Isolated environment: `.venv-gpu/` here; MuJoCo 3.16.0, mujoco-warp 3.16.0, warp-lang 1.18.0. Complete package and hardware inventory: `environment.json`.
- Model: unchanged PiPER visual-demo compression/hold/release from `piper_integration_probe.py`; 3.5 simulated seconds, 3,500 steps, dt=1 ms, 30 mm / 30 g object, 64 flex vertices, 162 tetrahedra, 200 DOFs, seven actuators, E=10 kPa, Rayleigh damping=.01 s, gripper position kp=2000 N/m, discrete integrator, Newton solver, elliptic cone, sparse Jacobian. All parameters are historical engineering settings, not physical measurements or current final experiment choices.
- CPU episodes run from source/config copies in unique directories, with the original robot asset directory linked read-only by convention. Original fixed XML/CSV destinations therefore cannot collide. Every raw run directory is created with `exist_ok=False`.
- Original code/config/data/docs: `original_hashes.json` covers 53 existing files, including existing caches. Final comparison: zero changes. Menagerie revision is `4d038b3feae26ec82b46a4d586379114012a8ac7`, with no reported working-tree changes.
- No research decision source was edited. New documentation only.

## CPU measurements

Each worker setting ran 12 identical full headless development episodes (42,000 aggregate physics steps). Timings include process spawn/import, source copy, XML generation/compilation, state initialization, the unchanged episode's checks/observations and CSV logging. Each episode uses a fresh child process; this is conservative relative to a tuned persistent pool. BLAS/OMP thread limits were set to one. This is one 12-episode trial per setting, not a multi-trial confidence interval.

| Workers | Wall seconds / 12 episodes | Aggregate steps/s | Episodes/s | Aggregate sim-time / wall | Speedup | Parallel efficiency | Mean system CPU busy |
|---|---:|---:|---:|---:|---:|---:|---:|
| 1 | 51.7365 | 811.81 | 0.23194 | 0.81181 | 1.000x | 100.0% | 16.0% |
| 2 | 26.5487 | 1582.00 | 0.45200 | 1.58200 | 1.949x | 97.4% | 32.7% |
| 4 | 13.7897 | 3045.74 | 0.87021 | 3.04574 | 3.752x | 93.8% | 55.5% |
| 6 | 9.6144 | 4368.44 | 1.24812 | 4.36844 | 5.381x | 89.7% | 78.6% |

All 48 CSV files in the selected trials have the same SHA-256. The initial one-worker trial overlapped package preparation, and the initial two-worker trial briefly overlapped a diagnostic episode; neither is used above. Both were preserved and repeated cleanly as `cpu313_w1_clean` and `cpu313_w2_clean`. Four- and six-worker trials had no competing benchmark computation. Desktop/background activity was not terminated.

## GPU physics and throughput

The CPU313 reference records all 3,500 original control vectors and the pre-first-step state. CPU316 and GPU316 replays use the same generated XML, state, timestep, solver, and controls. Controls are float32 on GPU. A ten-step CUDA graph includes control assignment, actual `mjw.step` physics, and control-index increment. Warmup state is discarded before each measured trajectory. Rendering is never initialized.

Actual CUDA evidence: device `cuda:0` / `cuda:1`, CUDA-resident model/state arrays, GPU compute processes, and 303 first-step CUDA kernel events per probe. Raw event names and durations are in each GPU run's `cuda_first_step_events.json`; these include dynamics, elastic metric, constraint and solver kernels. All GPU run overflow masks were zero, and all saved final qpos arrays were finite.

| Execution | Worlds / completed episodes | Timed loop seconds | Aggregate steps/s | Episodes/s | Timing boundary |
|---|---:|---:|---:|---:|---|
| GPU0, single world | 1 | 9.8120 | 356.71 | 0.10192 | Warm physics loop; final readback/logging outside loop |
| GPU0, small batch | 6 | 12.8247 | 1637.47 | 0.46785 | Same |
| GPU0, homogeneous batch | 32 | 16.8758 | 6636.74 | 1.89621 | Same |
| GPU0 + GPU1 | 32+32 | 17.4973 | 12801.94 | 3.65770 | Common ready barrier through BOTH process exits, including final readback/save |

The simultaneous GPU kernels took 16.7525 s on GPU0 and 15.9909 s on GPU1. Both prepared processes were released by the same barrier, with physics start timestamps 7 ms apart. Including warm-cache process startup and preparation, the dual-GPU experiment took **21.0121 s / 64 episodes**, or 3.04586 episodes/s. GPU0's standalone 32-world process body took 19.7525 s including initialization; launcher time is recorded separately.

**These GPU numbers are not a demonstrated end-to-end speedup of the original research episode.** Throughput probes store final states instead of reproducing the original per-world CSV observation pipeline. CPU throughput above already includes that pipeline. GPU speeds therefore represent an optimistic comparison. The single-world parity run, with 10 ms host readback/contact reconstruction, took 12.8876 s rather than 9.8120 s. The raw field named `physics_only_steps_per_s` in that diagnostic report includes those observations; the analysis flags this boundary explicitly.

Sampled total device VRAM (includes display/desktop allocations): GPU0 32-world standalone peak 1,329 MiB; concurrent run GPU0 peak 1,418 MiB and GPU1 peak 483 MiB. Thus VRAM was not the observed bottleneck. Across process-body samples, GPU0 standalone batch32 averaged 85.6% utilization, and simultaneous batches averaged approximately 82% / 75% on GPU0/GPU1. One-second samples include initialization and background graphics; they are not exact process-only attribution. Raw samples: `utilization.jsonl`.

## Physical result comparison

Full trajectories were sampled every ten physics steps (10 ms); values below are sampled maxima/minima, not guaranteed intersample extrema. CPU313 and CPU316 agree to numerical roundoff: maximum vertex discrepancy 1.39e-12 mm, arm discrepancy 9.70e-17 rad. CPU316's replay loop with observations took 3.3179 s; CPU warning counters were all zero.

| Quantity | CPU313 / CPU316 | GPU316 |
|---|---:|---:|
| Maximum observed penetration | 1.05825 mm | 1.27785 mm |
| Minimum observed width y | 29.10551 mm | 29.27519 mm |
| Final width y | 30.19622 mm | 30.41586 mm |
| Minimum vertex height relative to tabletop | -0.50808 mm | -0.87339 mm |
| Peak total contact count | 112 | 64 |
| Final center displacement from CPU reference | — | 0.31845 mm |
| Maximum vertex discrepancy from CPU reference | — | 0.51854 mm |
| Maximum arm-joint discrepancy | — | 4.90e-5 rad |
| Maximum gripper-joint discrepancy | — | 0.18825 mm |

CPU already has penetration and below-table vertices. GPU agreement is not physical validation, and GPU exhibits larger penetration and a different contact set. No accepted physical-error budget, current task score, calibrated gripper force, or timestep convergence claim follows from these results. This compression episode does not test moving-arm Lift, Push release, or Insertion. No final research success labels were assigned.

## Feature diagnostics and integration findings

`model_switch_costs_canonical/report.json` is the authoritative five-case one-step diagnostic. All cases start from the same observed compressed pose and a 10 ms finite-difference velocity. These are diagnostic state/parameter perturbations, not final episodes or new approved priors.

- E 10→50 kPa changes GPU elastic-force norm from 0.200233 to 1.001167 (5x); corresponding CPU values are 0.200236 and 1.001180. 3D elasticity is active rather than removed.
- Damping .01→.1 s changes GPU damping-force norm from .00269302 to .02693022 (10x); CPU .00269302→.02693019. Damping is active.
- All seven actuator outputs are present; gripper output in the diagnostic compressed pose is -1.0252948 command-model force units on both backends (simulation actuator output, not real calibrated force).
- Actual GPU flex-table contacts carry mu=.5 initially, and mu≈.9 in the table-only perturbation; simultaneous finger-flex contacts retain mu=.5. This verifies independent coefficient application, not real dynamic-friction identification.
- The original discrete integrator and Newton solver work without changing timestep, contact model, mesh, or material law.
- **Contact readback trap:** `mjw.get_data_into` populates canonical `contact.geom[]`, but not deprecated `geom1/geom2`. The latter are separate fields, not updated aliases. The first diagnostic used these legacy fields and misclassified some coefficient observations. Its raw `model_switch_costs/` results are retained but excluded; the diagnostic was corrected to read `geom[]` and rerun in a new folder. The legacy research files remain untouched. Production GPU observation migration must account for this.
- Nonfatal `RuntimeWarning: overflow encountered in cast` appeared once in `gpu0_batch1_warm.log` and once in the first model-cost log during array conversion. It did not recur in the canonical diagnostic. Saved states remained finite and device overflow masks remained zero. The exact converted workspace field was not isolated; do not describe GPU execution as warning-free or production-validated. No engine patch or warning suppression was used.

## Initialization, replacement, and storage costs

| Cost | Measured result |
|---|---|
| Original XML generation, single CPU | Mean 1.48 ms |
| Original pre-loop compilation/setup, single CPU | Mean 239 ms; model and initial state setup included |
| CPU316 XML compilation | 232 ms in fresh replay process |
| CPU316 state initialization | 1.32 ms |
| Warp initialization | Approximately .61–1.03 s across probes |
| First cold `mjw.step` (JIT + first execution) | **155.571 s** |
| First step in a fresh process with disk cache | Approximately .71–.72 s |
| GPU model/data creation | Approximately .13–.15 s |
| Ten-step graph capture | Approximately .12–.14 s |
| Replacement E=50 kPa model, same process | CPU compile .08657 s + CPU init .00648 s + GPU put .13287 s + cached first step .02952 s = **.25544 s** |
| Other warm replacements | Approximately .215–.243 s in this one-step diagnostic; full graph recapture/episode logging not included |
| CSV write+close, 351 rows / 100,499 bytes | Median **2.440 ms**, five trials, page cache, no fsync |

The 155.6 s cold compile must not be charged to every identical episode. Conversely the tiny CSV result is not a durable-write latency measurement. Raw NPZ/JSON saves and separate launcher timing boundaries are available in the reports.

Runtime shapes confirm `flex_stiffness=(3888,)` and `flex_damping=(1,)`, without a world axis; `body_mass=(1,74)` and `geom_friction=(1,89,...)` have a broadcastable model-field axis. Model replacement was measured; arbitrary heterogeneous per-world flex stiffness was **not implemented**. Directly changing E alone is not equivalent to setting calibrated k_eff.

In provisional D=6 A/B/AB first-order/total-order sampling, without incidental duplicate k values, one A.k appears in six rows and one B.k in two rows per base pair. Thus the 32-identical-stiffness benchmark is not automatically available to the intended score dataset. Actual frozen sampling, model calibration, and duplicate groups remain to be inspected; no Sobol dataset was generated here. Reordering jobs may preserve IDs/rows, but binning k to fill batches would change the experiment and was not done.

## Conditional 4,572-episode arithmetic

These extrapolations are **estimates from measured rates**, not measured 4,572-run experiments and not estimates for unimplemented final Lift/Push/Insertion. They assume repetitions of this exact 3.5-second developmental compression episode.

| Rate extrapolated | Estimated time |
|---|---:|
| CPU313, one worker, complete episode boundary | 5 h 28.5 min |
| CPU313, two workers | 2 h 48.6 min |
| CPU313, four workers | 1 h 27.6 min |
| CPU313, six workers | **1 h 1.1 min** |
| GPU0, single-world warm physics only | 12 h 27.7 min |
| GPU0, six-world warm physics only | **2 h 42.9 min** |
| GPU0, 32-world homogeneous warm physics only | 40.2 min |
| Dual GPU 32+32, post-ready through process exits | 20.8 min |

The GPU estimates omit cold compilation, new material-model preparation and equivalent per-world trajectory logging; the homogeneous cases also require fillable equal-stiffness batches. They are optimistic bounds, not actual Sobol campaign predictions. Full task budgets require real episode durations, priors/calibration, scores, and a frozen task implementation.

## Additional work before any formal GPU adoption

1. Approve a physical-error budget and resolve contact/penetration differences against calibrated and timestep-tested models.
2. Define the real material grouping from the exact structured sample matrix; preserve every row and original sample ID.
3. If small heterogeneous batches remain dominant, retain CPU execution. Per-world elasticity support would be backend work outside this validation's scope.
4. Only if a useful homogeneous workload exists: implement equivalent GPU observations using canonical contact fields, actual per-world logging, reset/reuse and graph/model-cache management; then compare end-to-end, repeated trials and moving-arm task episodes.
5. Investigate the transient array-conversion warning before treating the GPU runner as reliable infrastructure.

The current recommendation is six CPU workers with isolated artifacts. The small-GPU-batch slowdown triggered the requested stop on further GPU optimization. The retained code is a benchmark probe, not a general scheduler or final research implementation.

## Artifacts and reproduction

- `cpu_bench.py`: copied unchanged development episodes and CPU pool measurements.
- `replay_probe.py`, `gpu_kernels.py`: bounded CPU/GPU same-control replay and ten-step graph.
- `model_cost_probe.py`: one-step coefficient/force and replacement-cost diagnostic.
- `monitor.py`, `utilization.jsonl`: one-second hardware samples (monitor stopped).
- `analyze.py`, `analysis.json`: reproducible aggregation and original-file checks.
- `cpu313_reference/episode_000/replay.npz`: original controls, initial state, CPU trajectory.
- CPU/GPU run subdirectories: XML/config/source copies, CSV/NPZ traces, JSON metrics and CUDA events.
- `*_launcher.json`, `*.log`: timing boundaries, exit codes, compiler logs and warnings.
- `storage_probe/`: independent CSV serialization timing.

Use unique `--label` values when reproducing probes; raw directories deliberately refuse reuse. No commands should target original experiment output paths. Self-review checked timing boundaries, state resets, all CPU output hashes, original hashes, both GPU device IDs, finite states and overflow flags; limitations above remain explicit.
