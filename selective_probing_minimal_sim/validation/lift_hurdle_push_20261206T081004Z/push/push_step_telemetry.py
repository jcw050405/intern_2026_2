"""Record Push control and state immediately after each integration step."""
import csv

import mujoco
import numpy as np


JOINTS = tuple(f'joint{i}' for i in range(1, 7))
AXES = 'xyz'
HEADER = (
    'step', 'time_s', 'applied_effort_time_s', 'phase', 'command_speed_m_s',
    'push_command_active', 'state_finite', 'warning_count',
    *(f'target_link6_{axis}_m' for axis in AXES),
    *(f'link6_{axis}_m' for axis in AXES),
    *(f'link6_v{axis}_m_s' for axis in AXES), 'link6_speed_m_s',
    *(f'target_minus_actual_{axis}_m' for axis in AXES), 'tracking_error_m',
    *(f'pad_mid_{axis}_m' for axis in AXES),
    *(f'pad_mid_v{axis}_m_s' for axis in AXES), 'pad_mid_speed_m_s',
    *(f'object_center_{axis}_m' for axis in AXES),
    *(f'object_v{axis}_m_s' for axis in AXES), 'object_speed_m_s',
    *(f'{joint}_ctrl_rad' for joint in JOINTS), 'gripper_ctrl_m',
    *(f'{joint}_actuator_torque_Nm' for joint in JOINTS),
    'gripper_actuator_generalized_force_N', 'stop_status', 'stop_reason',
)


class PushStepTelemetry:
    def __init__(self, stream, speed):
        self.writer = csv.writer(stream)
        self.writer.writerow(HEADER)
        self.model = None
        self.speed = speed
        self.pending = None

    def _setup(self, model):
        self.model = model
        self.wrist = model.body('link6').id
        self.pads = [model.geom(f'link{i}_collision_0').id for i in (7, 8)]
        self.scratch = mujoco.MjData(model)
        self.jacobian = np.empty((3, model.nv))
        self.mass = model.body_mass[model.flex_vertbodyid]
        self.arm_actuators = [model.actuator(joint).id for joint in JOINTS]
        self.gripper = model.actuator('gripper').id
        self.arm_dofs = [int(model.joint(joint).dofadr[0]) for joint in JOINTS]
        self.gripper_dof = int(model.joint('joint7').dofadr[0])

    def __call__(self, model, data, step, phase, command):
        if self.model is None:
            self._setup(model)
        if model is not self.model:
            raise ValueError('Use a separate telemetry writer per episode')
        if self.pending is not None:
            self.writer.writerow(self.pending)
        finite = bool(np.isfinite(data.qpos).all() and np.isfinite(data.qvel).all())
        row = [step, float(data.time), float(data.time-model.opt.timestep), phase,
               self.speed, phase == 'push', finite, int(data.warning.number.sum()), *command]
        if finite:
            self.scratch.qpos[:] = data.qpos
            mujoco.mj_kinematics(model, self.scratch)
            mujoco.mj_comPos(model, self.scratch)
            mujoco.mj_flex(model, self.scratch)
            mujoco.mj_jacBody(model, self.scratch, self.jacobian, None, self.wrist)
            velocity = self.jacobian @ data.qvel
            position = self.scratch.xpos[self.wrist]
            error = command - position
            pad_velocity = np.zeros(3)
            for pad in self.pads:
                mujoco.mj_jacGeom(model, self.scratch, self.jacobian, None, pad)
                pad_velocity += self.jacobian @ data.qvel / len(self.pads)
            pad_position = self.scratch.geom_xpos[self.pads].mean(axis=0)
            center = np.average(self.scratch.flexvert_xpos, axis=0, weights=self.mass)
            object_velocity = np.average(data.qvel[-model.nflexvert*3:].reshape(-1, 3),
                                         axis=0, weights=self.mass)
            row.extend([*position, *velocity, np.linalg.norm(velocity),
                        *error, np.linalg.norm(error),
                        *pad_position, *pad_velocity, np.linalg.norm(pad_velocity),
                        *center, *object_velocity, np.linalg.norm(object_velocity)])
        else:
            row.extend([None] * 25)
        row.extend([*data.ctrl[self.arm_actuators], data.ctrl[self.gripper],
                    *data.qfrc_actuator[self.arm_dofs], data.qfrc_actuator[self.gripper_dof],
                    None, None])
        self.pending = row

    def finish(self, summary):
        if self.pending is not None:
            self.pending[-2:] = (summary['status'], summary.get('error') or
                                 summary.get('failure_reason') or summary.get('engineering_result'))
            self.writer.writerow(self.pending)
            self.pending = None
