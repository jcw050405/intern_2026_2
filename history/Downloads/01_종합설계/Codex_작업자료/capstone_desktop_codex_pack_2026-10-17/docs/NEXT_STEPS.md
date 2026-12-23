# First Codex session — read-only desktop audit

## Goal
Check what actually exists and runs on the **simulation desktop** before proposing any structural change. Do not install ROS or search for the actual PiPER laptop workspace on this machine.

## Suggested first session
From the *desktop terminal*, after installing this pack in the simulation project root:

```bash
cd ~/selective_probing_minimal_sim
codex
```

Choose `GPT-6.1-Sol` with Medium reasoning effort (`/model` in Codex).

Paste this prompt:

> Read `AGENTS.md`, `docs/RESEARCH_DECISIONS.md`, `docs/SIMULATION_TECHNICAL_STATUS.md`, and `docs/PROVENANCE_AND_OPEN_ITEMS.md` first. The documents distinguish confirmed research decisions, proposals awaiting approval, and old simulation development.
>
> This is my MuJoCo Ubuntu desktop, **not** the laptop connected to PiPER over CAN. Inspect `~/selective_probing_minimal_sim` and the real Python environment; confirm whether the scripts, configs, Git working trees and experimental result files described in the handoff actually exist. Check version and importability of MuJoCo, and inspect reproducible, quick tests if available.
>
> **For this first step do not modify code, do not install packages, do not run long simulations, and do not delete/move results.** Report actual inventory, mismatches with documentation, reusable components, and the smallest next engineering step towards the current Lift/Push/Insertion design. If something exists only in historical checkpoint ZIP files, identify exactly what is missing. Avoid asking me to copy terminal outputs you can inspect yourself.

Then send the summarized first report to your main research-planning ChatGPT conversation if the choice affects methodology. Routine local debugging can remain in Codex.

## After audit
1. Confirm which old assets are present (Menagerie PiPER, flex scene, logging, Push).
2. Check physical validity: excess contact penetration, object below tabletop, command vs actual pose/width.
3. Propose a migration plan from Grasp/Push/Drag to Lift/Push/Insertion, guarding pending action/score approval.
4. Incrementally test only approved tasks/parameters and preserve raw logs.
5. Do not start 3,072-run training until D=6 is accepted and the simulator executes validated score-bearing episodes with controlled inputs.

## When the work is on the real PiPER
Use a *separate Codex session on the laptop* with its own `AGENTS.md` and hardware-state documents once those sources are collected. Do not copy this desktop `AGENTS.md` to the laptop unchanged.
