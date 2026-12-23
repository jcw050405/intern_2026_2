# CODEX_START_HERE.md

This file is for the user.

## Recommended model
Default:
- GPT-6.1-Sol
- Medium reasoning effort

Use GPT-6-Astra only when:
- the problem spans many subsystems and Sol repeatedly fails
- a difficult architecture/debugging decision is needed
- the task is unusually ambiguous or high-stakes for the project

Use GPT-6-Luna for:
- simple file edits
- extraction
- repetitive low-complexity cleanup

Older GPT-5.6 models are not needed for this project unless there is a specific compatibility reason.

## First Codex session
Start Codex from the actual PiPER working directory.

For the previously used ROS workspace:

```bash
cd ~/agx_arm_ws
codex
```

Then select GPT-6.1-Sol with `/model`.

Paste this as the first prompt:

> Read AGENTS.md, PROJECT_STATUS.md, EXPERIMENT_PLAN.md, and DECISIONS.md first.
>
> I am new to Codex CLI. Take responsibility for local inspection, terminal commands, code edits, tests, and reading outputs whenever you can do them yourself.
>
> First, do not change code and do not move the robot. Inspect the current workspace, Git status, ROS 2 environment, CAN state, relevant PiPER packages, nodes/topics, and any existing logging/experiment scripts. Then compare what you find with PROJECT_STATUS.md.
>
> Update PROJECT_STATUS.md if the local state differs.
>
> After inspection, propose the smallest next step toward the joint-effort-based mass-resolution pre-experiment.
>
> Passive feedback reading is allowed. Before any command that may physically move PiPER, explain the expected motion and ask me for explicit approval.

## Sessions
You do not need to create "chat sections" in advance.

A practical pattern is:
- one Codex session for one substantial task
- start a fresh session for a different task
- resume an old session when continuing the same task

Useful terminal commands:

```bash
codex
codex resume
codex resume --last
```

The persistent Markdown files keep important project context available even when sessions are separated.
