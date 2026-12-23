# Approved small validation
Status: executing; no research conclusions.
Scope: unchanged PiPER visual-demo compression/release (3.5 s, dt=1 ms), CPU 1/2/4/6 workers, separate pinned GPU environment, short physics parity and bounded batches only.
Original code/config/data and CPU environment must remain unchanged. Benchmark source copies, generated XML, traces, installs and logs live here.
Checklist: inventory/hash; 12 identical episodes per CPU setting; GPU import/model/steps gate; parity on same controls; small throughput only if physics survives; timing breakdown; report and hash verification.
Ruling: use existing 3.5-second compression development episode, not obsolete task success or current final research evaluation.
Ruling: no git repository at project root; isolation is this new directory with source copies, not a worktree.
Ruling: benchmark scripts are bounded experimental probes, not a production parallelization pipeline.
