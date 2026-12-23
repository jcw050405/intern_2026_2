# AGENTS.md

## Project
POSTECH capstone design project ("종합설계") on task-aware selective probing for deformable-object manipulation.

Primary stack:
- AgileX PiPER
- ROS 2 Jazzy
- CAN communication
- MuJoCo
- Python
- Intel RealSense D435i may be used in later/related experiments

## Current priority
The current priority is the PiPER pre-experiment for:
1. estimating payload mass from PiPER joint effort feedback
2. measuring practical mass resolution

Do not switch scope to:
- maximum end-effector velocity experiment
- gripper effort/force-resolution experiment

Those are separate later tasks.

## Working style
Act as the execution agent on the Ubuntu machine.

When possible:
- inspect the repository yourself
- run diagnostic commands yourself
- read command output yourself
- edit files yourself
- run tests yourself
- save useful logs and numerical data to files
- summarize only the important result to the user

Do not ask the user to manually copy terminal output back to ChatGPT when the same information can be inspected locally.

## Safety / physical robot rules
Reading state and feedback is allowed.

Before any command that may physically move PiPER:
1. explain the expected physical motion
2. state which command/process will cause the motion
3. ask for explicit user approval
4. execute only after approval

Do not:
- reinstall the robot stack without a concrete reason
- change firmware
- resume obsolete Drag experiments
- make unrelated code changes

## Experimental integrity
Always distinguish:
- simulation values
- ROS/driver command values
- feedback values
- motor/joint effort or torque-like values
- calibrated physical force/torque

Do not claim an absolute physical force in N or torque accuracy unless the conversion/calibration is verified.

For mass estimation, preserve the intended methodology:
- compare empty vs loaded measurements under the same or matched pose/trajectory
- use baseline-subtracted joint effort/torque
- use the vertical Jacobian / gravity relation when implementing the PhysCaP-style estimator
- keep calibration data and validation data separate
- distinguish repeated samples within one grasp from independent re-grasps/trials

## Repository discipline
Before modifying files:
- inspect existing structure
- run `git status` if this is a Git repository
- do not overwrite unrelated user changes

After meaningful changes:
- summarize modified files
- report tests/commands run
- update `PROJECT_STATUS.md`
- record important methodological or architectural decisions in `DECISIONS.md`

Prefer the smallest correct change over a large rewrite.

## Communication
The user is new to Codex CLI.

Therefore:
- do the work yourself when tools/local access permit it
- ask the user only for actions that genuinely require physical interaction, approval, credentials, or unavailable information
- keep user instructions concrete and short
