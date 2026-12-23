# DECISIONS.md

## 2026-10-17 — ChatGPT / Codex division of responsibility
Decision:
- ChatGPT project conversations handle research reasoning, experimental methodology, paper interpretation, and presentation-level decisions.
- Codex CLI handles local Ubuntu execution: repository inspection, shell commands, code edits, tests, and log/data inspection.

Reason:
The previous workflow required the user to manually copy commands into the terminal and return screenshots after every step, creating unnecessary latency and manual work.

## 2026-10-17 — Persistent project context
Decision:
Use repository Markdown files as persistent context for Codex:
- `AGENTS.md`
- `PROJECT_STATUS.md`
- `EXPERIMENT_PLAN.md`
- `DECISIONS.md`

These files are the shared project state between sessions.

## 2026-10-17 — Current experiment priority
Decision:
The active pre-experiment is joint-effort-based payload mass estimation and mass resolution.

Deferred:
- maximum end-effector velocity experiment
- gripper force/effort resolution experiment

## 2026-10-17 — Physical robot execution policy
Decision:
Codex may autonomously perform passive inspection and feedback reading, but any command that may physically move PiPER requires explicit user approval immediately before execution.

## 2026-10-17 — Mass-estimation methodology
Decision:
Use matched empty/loaded joint effort and a PhysCaP-style Jacobian/gravity formulation as the starting methodology.

Do not infer mass resolution from a single reference mass.

Calibration and validation data must be separated.

## Pending decisions
These must be resolved from actual measurements rather than guessed:
- exact payload grid
- number of independent trials
- settling/recording duration
- which joints are most informative
- final statistical criterion for "mass resolution"
- whether static-pose or matched-trajectory measurements provide better repeatability
