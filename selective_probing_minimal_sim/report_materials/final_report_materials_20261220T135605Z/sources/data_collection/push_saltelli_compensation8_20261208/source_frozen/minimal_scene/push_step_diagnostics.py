"""Summarize post-step Push kinematics using independent MuJoCo scratch data."""
import argparse
from pathlib import Path

import mujoco
import numpy as np


class PushStepDiagnostics:
    def __init__(self):
        self.model = None
        self.episode_steps = 0
        self.push_steps = 0
        self.valid_push_steps = 0
        self.warning_count = 0
        self.nonfinite_push_steps = 0
        self.peak = np.full(5, -np.inf)
        self.sum = np.zeros(4)
        self.tracking_squared_sum = 0.

    def __call__(self, model, data, step, phase, command):
        self.episode_steps = step
        self.warning_count = int(data.warning.number.sum())
        if phase != 'push':
            return
        self.push_steps += 1
        if not (np.isfinite(data.qpos).all() and np.isfinite(data.qvel).all()):
            self.nonfinite_push_steps += 1
            return
        if self.model is None:
            self.model = model
            self.wrist = model.body('link6').id
            self.pads = [model.geom(f'link{i}_collision_0').id for i in (7, 8)]
            self.scratch = mujoco.MjData(model)
            self.jacobian = np.empty((3, model.nv))
            self.vertex_mass = model.body_mass[model.flex_vertbodyid]
            self.vertex_mass = self.vertex_mass / self.vertex_mass.sum()
            self.vertex_dofs = model.body_dofadr[model.flex_vertbodyid, None] + np.arange(3)
        if model is not self.model:
            raise ValueError('Use a separate diagnostic observer for each Push episode')
        self.scratch.qpos[:] = data.qpos
        mujoco.mj_kinematics(model, self.scratch)
        mujoco.mj_comPos(model, self.scratch)
        mujoco.mj_jacBody(model, self.scratch, self.jacobian, None, self.wrist)
        wrist_velocity = self.jacobian @ data.qvel
        pad_velocity = np.zeros(3)
        for pad in self.pads:
            mujoco.mj_jacGeom(model, self.scratch, self.jacobian, None, pad)
            pad_velocity += self.jacobian @ data.qvel / len(self.pads)
        object_velocity = self.vertex_mass @ data.qvel[self.vertex_dofs]
        tracking_error = float(np.linalg.norm(command - self.scratch.xpos[self.wrist]))
        components = np.array([*map(np.linalg.norm, (wrist_velocity, pad_velocity, object_velocity)),
                               tracking_error, wrist_velocity[0]])
        self.valid_push_steps += 1
        self.peak = np.maximum(self.peak, components)
        self.sum += [wrist_velocity[0], pad_velocity[0], object_velocity[0], tracking_error]
        self.tracking_squared_sum += tracking_error**2

    def summarize(self, configuration, summary):
        count = self.valid_push_steps
        dt = configuration['execution']['timestep_s']
        speed = configuration['actions']['push']['speed_m_s']
        planned = round(configuration['execution']['push_command_distance_m'] / speed / dt)
        mean_fields = ('mean_wrist_vx_m_s', 'mean_pad_mid_vx_m_s', 'mean_object_vx_m_s',
                       'mean_wrist_tracking_error_m')
        peak_fields = ('max_wrist_speed_m_s', 'max_pad_mid_speed_m_s', 'max_object_speed_m_s',
                       'max_wrist_tracking_error_m', 'max_wrist_vx_m_s')
        return dict(
            task='push', status=summary['status'], termination_phase=summary['termination_phase'],
            error=summary.get('error'), failure_reason=summary.get('failure_reason'),
            commanded_speed_m_s=speed, dt_s=dt,
            planned_push_steps=planned, observed_push_steps=self.push_steps,
            finite_push_steps=count, nonfinite_push_steps=self.nonfinite_push_steps,
            episode_steps=self.episode_steps, final_warning_count=self.warning_count,
            push_duration_s=self.push_steps * dt,
            rms_wrist_tracking_error_m=(self.tracking_squared_sum / count)**0.5 if count else None,
            **{key: float(value / count) if count else None
               for key, value in zip(mean_fields, self.sum)},
            **{key: float(value) if count else None for key, value in zip(peak_fields, self.peak)},
        )


def main():
    import json
    import push_action_spec
    import research_spec
    from collect_saltelli import atomic_json, digest

    # Keep the exact historical score provider used by research_tasks. Supply
    # the approved domain through the prepared validation function alone.
    research_spec.validate_action = push_action_spec.validate_action
    from research_tasks import run

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--task', choices=['push'], required=True)
    parser.add_argument('--config', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    config = json.loads(args.config.read_text())
    diagnostic = PushStepDiagnostics()
    rise = config['execution']['push_z_rise_m']
    if rise != .008:
        raise ValueError('The frozen Push run requires a fixed 8 mm rise')
    summary = run('push', args.output, args.config, push_step_observer=diagnostic, push_z_rise_m=rise)
    payload = diagnostic.summarize(config, summary)
    payload['push_z_rise_m'] = rise
    payload['action_validator_sha256'] = digest(push_action_spec.__file__)
    payload['score_provider_sha256'] = digest(research_spec.__file__)
    atomic_json(args.output / 'push_step_diagnostics.json', payload)
    print(json.dumps({key: summary.get(key) for key in ('task', 'status', 'J', 'error')}))
    return int(summary['status'] in ('numerical_invalid', 'execution_error'))


if __name__ == '__main__':
    raise SystemExit(main())
