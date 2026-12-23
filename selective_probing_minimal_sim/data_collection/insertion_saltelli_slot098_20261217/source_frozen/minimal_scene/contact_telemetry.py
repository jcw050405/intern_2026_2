"""Read-only MuJoCo contact snapshots and side conventions for native replay."""
from pathlib import Path

import mujoco as mj
import numpy as np

CONTACT_DTYPE = np.dtype([
    ('geom', 'i4', (2,)), ('flex', 'i4', (2,)), ('elem', 'i4', (2,)), ('vert', 'i4', (2,)),
    ('address', 'i4'), ('exclude', 'i4'), ('dim', 'i4'), ('distance', 'f8'),
    ('position', 'f8', (3,)), ('frame', 'f8', (3, 3)), ('wrench', 'f8', (6,)),
])
FORCE_EPS = 1e-9


def contact_snapshot(model, data, *, solved):
    """Copy native contact buffers. Call with solved=True only after a real solve."""
    rows = np.empty(data.ncon, dtype=CONTACT_DTYPE)
    wrench = np.zeros(6)
    for i, contact in enumerate(data.contact):
        row = rows[i]
        for name in ('geom', 'flex', 'elem', 'vert', 'exclude', 'dim'):
            row[name] = getattr(contact, name)
        row['address'] = contact.efc_address
        row['distance'] = contact.dist
        row['position'] = contact.pos
        row['frame'] = contact.frame.reshape(3, 3)
        wrench.fill(0)
        if solved and contact.efc_address >= 0:
            mj.mj_contactForce(model, data, i, wrench)
        row['wrench'] = wrench if solved else np.nan
    return rows


def force_on_side(rows, side):
    """Local +normal acts on side 1. The opposite wrench acts on side 0."""
    sign = 2 * np.asarray(side) - 1
    frame, wrench = rows['frame'], rows['wrench']
    force = np.einsum('...ji,...j->...i', frame, wrench[..., :3]) * sign[..., None]
    torque = np.einsum('...ji,...j->...i', frame, wrench[..., 3:]) * sign[..., None]
    normal = frame[..., 0, :] * sign[..., None]
    normal_force = normal * wrench[..., :1]
    return force, torque, normal, normal_force, force - normal_force


class ContactGroups:
    def __init__(self, model):
        self.model = model
        self.names = tuple(model.geom(i).name or f'geom#{i}' for i in range(model.ngeom))
        self.flex_names = tuple(mj.mj_id2name(model,mj.mjtObj.mjOBJ_FLEX,i) or f'flex#{i}' for i in range(model.nflex))
        self.groups = []
        for i, name in enumerate(self.names):
            body = int(model.geom_bodyid[i])
            group = 'table' if name == 'research_table' else 'environment'
            while body:
                if model.body(body).name in ('link6', 'link7', 'link8'):
                    group = 'ee'
                    break
                if model.body(body).name == 'base_link':
                    group = 'robot'
                    break
                body = int(model.body_parentid[body])
            self.groups.append(group)

    def sides(self, row):
        return tuple('object' if f >= 0 else self.groups[g] if g >= 0 else 'environment'
                     for g, f in zip(row['geom'], row['flex']))

    def identify(self, row):
        a, b = self.sides(row)
        kinds = {a, b}
        robots = {'ee', 'robot'}
        robot = next((i for i, k in enumerate((a, b)) if k in robots), None)
        if 'object' in kinds:
            if a == b:
                return ('Object self' if row['flex'][0] == row['flex'][1] else 'Object / object'), None
            if robot is not None:
                return ('EE / object' if 'ee' in kinds else 'Robot / object'), robot
            return ('Object / table' if 'table' in kinds else 'Object / environment'), None
        if a in robots and b in robots:
            return 'Robot self', None
        if robot is not None:
            return ('Robot / table' if 'table' in kinds else 'Robot / environment'), robot
        return 'Other', None

    def pair(self, row):
        return ' / '.join(self.flex_names[f] if f >= 0 else
                          self.names[g] if g >= 0 else '?' for g, f in zip(row['geom'], row['flex']))


class StepContactRecorder:
    """Capture an original solve and its interval endpoints without another solve.

    Call immediately after mj_step. This recorder targets single-stage
    integrators whose contact/kinematic buffers refer to the start of the step.
    The first callback saves an interval endpoint for the following callback.
    """
    ARM_FIELDS = ('qacc', 'qfrc_actuator', 'qfrc_bias', 'qfrc_gravcomp', 'qfrc_passive',
                  'qfrc_constraint', 'qfrc_smooth')

    def __init__(self, phases=None):
        self.phases = phases
        self.previous = None
        self.states = []
        self.contacts = []
        self.offsets = [0]

    def seed(self,data):
        if self.previous is not None:
            raise ValueError('Seed the recorder before the first step')
        self.previous = (float(data.time),data.qpos.copy(),data.qvel.copy())

    def __call__(self, model, data, step, phase, target_position):
        before = self.previous
        after = (float(data.time), data.qpos.copy(), data.qvel.copy())
        self.previous = after
        if before is None or (self.phases is not None and phase not in self.phases):
            return
        if model.opt.integrator == mj.mjtIntegrator.mjINT_RK4:
            raise ValueError('RK4 stage timestamps require separate telemetry')
        if not np.isfinite(data.qpos).all():
            return
        if not self.states:
            self.arm = [model.joint(f'joint{i}').dofadr[0] for i in range(1, 7)]
        rows = contact_snapshot(model, data, solved=True)
        self.contacts.append(rows)
        self.offsets.append(self.offsets[-1] + len(rows))
        self.states.append(dict(
            time_s=before[0], state_end_s=after[0], step=step, phase=phase,
            qpos=before[1], qvel=before[2], qpos_end=after[1], ctrl=data.ctrl.copy(),
            target_pos=np.asarray(target_position).copy(), vertices=data.flexvert_xpos.copy(),
            **{name: getattr(data, name)[self.arm].copy() for name in self.ARM_FIELDS},
        ))

    def write(self, path):
        if not self.states:
            raise ValueError('No solved steps recorded')
        arrays = {k: np.stack([state[k] for state in self.states]) for k in self.states[0]}
        with Path(path).open('xb') as stream:
            np.savez_compressed(stream, **arrays, contacts=np.concatenate(self.contacts),
                                offsets=np.asarray(self.offsets), source='original solved wrench, step start')
