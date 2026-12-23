# Approved Push minimal implementation — inline execution ledger

Scope: existing MuJoCo3.13.0, PiPER/flex material/contact/actuator settings unchanged. Preserve original Lift/Grasp/Push, common modules and raw data. New Push uses legacy solve_offset and path interpolation, existing Push wide table, Lift FlexObserver and EpisodeLog through thin adapter.

Tasks: additive push_task.py, push_observation.py, config/push_task_development.json and two focused test modules; fast tests first; one initial run then repeat/.25ms/regression; report/status update; fresh verification.

Budget: six actual episodes (Push .5ms x3, Push .25ms x1, original Push x1, existing Lift x1), ceiling eight including error reruns. Python orchestrates subprocesses; long stdout/stderr only in local files. No GPU, Sobol or physical tuning.

Ledger:
- Original hashes/environment captured; clean nested robot Git. New files only; no project Git initialization.
- TDD RED missing modules, GREEN 19/19 (new Push nine + existing Lift/common ten).
- Ruling: if complete robot contact is lost during pushing, record actual early release, stop remaining push command, observe .3s at last command. Continuing to push and declaring a later release would mislabel the physical event. Planned/executed command distances are separate; default contact-maintained trajectory is unchanged. Cost: abnormal early-loss cases intentionally differ from legacy blind continuation.
- Recontact invalidates the first-release .3s measurement rather than restarting indefinitely. No final score or success threshold is assigned.
