# PROJECT_STATUS.md

Last initialized: 2026-10-17

## Research objective
Develop and evaluate task-aware selective probing for deformable-object manipulation using PiPER and proprioceptive sensing.

The broader research direction currently uses:
- tasks: Lift, Push, Insertion
- controlled near-identical deformable objects for core experiments
- task-dependent probing rather than probing every physical property
- PiPER internal feedback as an important sensing source

## Current active task
PiPER joint-effort-based payload mass estimation and practical mass-resolution pre-experiment.

This is the only active pre-experiment in the current scope.

Deferred to separate work:
- maximum end-effector velocity measurement
- gripper effort / compression-force resolution experiment

## Known software/hardware context
Known from prior work:
- Ubuntu 24.04
- ROS 2 Jazzy
- workspace previously used: `~/agx_arm_ws`
- `agx_arm_ros` was prepared for ROS 2
- CAN tooling and ROS development tooling were installed
- PiPER follower-arm work uses CAN communication

The exact current connection state, active CAN interface, launched nodes, and live topics must be verified locally by Codex at the beginning of the next session. Do not assume they are active merely because they worked in an earlier session.

## Mass-estimation methodology
Current intended method is based on a PhysCaP-style approach:

1. collect empty / baseline joint effort at a fixed or matched pose/trajectory
2. collect loaded joint effort with the payload
3. compute baseline-subtracted effort
4. map the gravity-induced load through the vertical Jacobian
5. estimate payload mass from the resulting relationship
6. evaluate repeatability and distinguishable mass differences

Important:
- a single reference mass is not enough to establish mass resolution
- mass resolution requires multiple nearby payload levels and repeated trials
- repeated samples inside one grasp are not equivalent to independent trials
- calibration and validation sets should be separated

## Current evidence quality
Do not treat previous partial checks as a completed mass-resolution experiment.

Before continuing, Codex should verify:
- repository/workspace state
- CAN interface state
- relevant ROS 2 nodes
- available PiPER feedback topics
- whether effort values are changing sensibly
- whether any existing data-logging scripts already exist
- whether there are uncommitted local changes

## Immediate next milestone
Create a reproducible local pipeline that can:
1. read and log the relevant PiPER joint states/effort
2. tag each trial with payload mass and trial ID
3. save machine-readable data (CSV or rosbag2)
4. compute baseline-subtracted effort
5. later estimate mass and quantify practical resolution

Physical robot motion must not be initiated without explicit user approval.
