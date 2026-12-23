"""Opt-in observation for a future approved Push episode, just after each mj_step."""
import csv

import mujoco
import numpy as np


class PushStepTelemetry:
    def __init__(self, stream):
        self.writer = csv.writer(stream)
        self.writer.writerow(('step','time_s','phase','state_finite','warning_count',
            'target_x_m','target_y_m','target_z_m','wrist_x_m','wrist_y_m','wrist_z_m',
            'wrist_vx_m_s','wrist_vy_m_s','wrist_vz_m_s','wrist_speed_m_s'))
        self.model = None

    def __call__(self, model, data, step, phase, command):
        if self.model is None:
            self.model = model
            self.wrist = model.body('link6').id
            self.scratch = mujoco.MjData(model)
            self.jacobian = np.empty((3, model.nv))
        if model is not self.model:
            raise ValueError('Use a separate telemetry writer per episode')
        finite = bool(np.isfinite(data.qpos).all() and np.isfinite(data.qvel).all())
        row = [step, float(data.time), phase, finite, int(data.warning.number.sum()), *command]
        if finite:
            self.scratch.qpos[:] = data.qpos
            mujoco.mj_kinematics(model, self.scratch)
            mujoco.mj_comPos(model, self.scratch)
            mujoco.mj_jacBody(model, self.scratch, self.jacobian, None, self.wrist)
            velocity = self.jacobian @ data.qvel
            row.extend([*self.scratch.xpos[self.wrist], *velocity, float(np.linalg.norm(velocity))])
        else:
            row.extend([None] * 7)
        self.writer.writerow(row)
