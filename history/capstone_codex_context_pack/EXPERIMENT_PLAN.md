# EXPERIMENT_PLAN.md

## Experiment
PiPER joint-effort-based payload mass estimation and mass-resolution pre-experiment

## Objective
Determine whether PiPER internal joint effort feedback can support useful payload mass estimation and determine the smallest practically distinguishable payload-mass difference under controlled conditions.

## Scope
In scope:
- joint effort acquisition
- baseline subtraction
- payload mass estimation
- repeatability analysis
- mass-resolution analysis

Out of scope for this experiment:
- maximum end-effector velocity
- gripper force / effort resolution

## Core principle
Use matched empty and loaded measurements so that payload-induced effort is isolated as much as possible.

A PhysCaP-style estimator should be implemented around:

\[
\Delta \tau = \tau_{loaded} - \tau_{empty}
\]

and the vertical/gravity component of the manipulator Jacobian.

The exact estimator must be derived from the actual joint ordering, frame convention, robot model, and available feedback. Codex must inspect the local robot description and existing code rather than hard-coding assumptions.

## Phase A — Local environment verification
Codex should autonomously:
- inspect the workspace/repository
- inspect Git status
- identify PiPER ROS packages
- identify launch/config files
- inspect CAN interface state
- list relevant ROS 2 nodes/topics
- identify the exact topic/message fields containing joint effort
- locate any existing logging or analysis scripts

No physical motion is required in this phase.

## Phase B — Passive data pipeline
Build or verify a script that records at minimum:
- timestamp
- joint position
- joint effort
- payload label / mass
- trial ID
- condition: empty or loaded

Preferred output:
- CSV for analysis
- rosbag2 when preserving raw ROS streams is useful

The script should make repeated experiments easy and reproducible.

## Phase C — Static or matched-pose measurement
Use the same robot pose for empty and loaded conditions.

For each condition:
- allow settling time
- record multiple samples over a fixed window
- compute mean, standard deviation, and drift indicators

Do not confuse multiple samples from one trial with independent experimental repetitions.

## Phase D — Independent repetitions
Repeat loading/unloading as independent trials.

The number of trials and payload grid should be chosen after inspecting:
- observed noise
- drift
- baseline stability
- the payload range relevant to the research

The project has particular interest in approximately 40 g and lighter differences, but the final grid must be justified by measured noise rather than assumed in advance.

## Phase E — Estimation and calibration
Implement the mass estimator using:
- baseline-subtracted effort
- robot kinematics / Jacobian
- gravity direction and unit consistency

Keep:
- calibration payloads
- validation payloads

separate.

Do not report calibrated force/torque accuracy unless the sensor/driver scaling is verified.

## Phase F — Mass-resolution evaluation
Resolution should be treated as an empirical distinguishability problem.

For neighboring payload levels, compare:
- estimated-mass distributions
- mean difference
- within-condition variability
- between-trial variability

Define the practical resolution criterion explicitly before reporting a final value.

Possible criteria may include confidence-interval separation, classification accuracy, or an effect-size/noise threshold, but the final choice should be documented in `DECISIONS.md`.

## Required outputs
Create or maintain:
- raw data
- processed data
- analysis script/notebook
- summary plot(s)
- concise experiment report

Recommended directory convention if it fits the existing repository:
- `data/raw/`
- `data/processed/`
- `scripts/`
- `reports/`
- `logs/`

Do not restructure an established repository merely to match this convention.
