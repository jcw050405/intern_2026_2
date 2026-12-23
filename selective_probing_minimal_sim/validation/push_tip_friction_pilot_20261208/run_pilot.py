"""Pilot sweep of effective Push object–gripper sliding friction."""
import argparse
import csv
import json
from pathlib import Path
import sys
import xml.etree.ElementTree as ET

import mujoco as mj
import numpy as np

RUN = Path(__file__).resolve().parent
ROOT = RUN.parents[1]
PRIOR = ROOT/'validation/push_trajectory_correction_20261207'
BASE = ROOT/'validation/push_contact_dynamics_20261207/episodes'
FROZEN = ROOT/'data_collection/push_saltelli_final_20261206T111110Z/source_frozen/minimal_scene'
sys.path[:0] = [str(PRIOR/'source'), str(FROZEN)]
import research_tasks as runner
import research_spec
import push_action_spec

CASES = ('grid_v020_h065', 'grid_v020_h075')
MU = (.5, .75, 1., 1.5, 2.)
DISTAL = {'link7_collision_0','link8_collision_0'}
TOOL = DISTAL | {'link7_collision_1','link8_collision_1'}


class PilotObserver:
    def __init__(self):
        self.samples = []
        self.pair_mu = {'distal_flex': set(), 'proximal_flex': set(), 'table_flex': set()}
        self.rigid_pad_mu = set()
        self.other_flex_geoms = set()
        self.rigid_table_solved = 0

    def __call__(self, model, data, step, phase, command):
        if step == 1:
            self.distal = [model.geom(n).id for n in sorted(DISTAL)]
            self.tool = [model.geom(n).id for n in sorted(TOOL)]
            self.table = model.geom('research_table').id
            self.wrist = model.body('link6').id
        geoms = data.contact.geom
        flex = data.contact.flex
        address = data.contact.efc_address
        normal = np.zeros(6)
        force = np.zeros(3)
        vertical_friction = 0.
        n_active = 0
        solved = address >= 0
        has_flex = (flex >= 0).any(axis=1)
        pad = np.isin(geoms,self.tool).any(axis=1)
        on_table = (geoms == self.table).any(axis=1)
        for which,mask in [('table_flex',solved & has_flex & on_table),
                           ('distal_flex',solved & has_flex & np.isin(geoms,self.distal).any(axis=1)),
                           ('proximal_flex',solved & has_flex & pad & ~np.isin(geoms,self.distal).any(axis=1))]:
            self.pair_mu[which].update(map(tuple,data.contact.friction[mask,:2]))
        self.rigid_pad_mu.update(map(tuple,data.contact.friction[solved & ~has_flex & pad & ~on_table,:2]))
        for i in np.flatnonzero(solved & ~has_flex & on_table):
            mj.mj_contactForce(model,data,int(i),normal)
            self.rigid_table_solved += int(np.linalg.norm(normal)>1e-9)
        for i in np.flatnonzero(solved & has_flex & ~pad & ~on_table):
            self.other_flex_geoms.update(int(g) for g in geoms[i] if g>=0)
        if phase in {'approach','push','release','post_release'}:
            for i in np.flatnonzero(solved & has_flex & pad):
                c = data.contact[int(i)]
                rigid = int(np.argmax(flex[i]<0))
                mj.mj_contactForce(model,data,int(i),normal)
                if np.linalg.norm(normal[:3]) <= 1e-9:
                    continue
                R = c.frame.reshape(3,3)
                sign = 2*rigid-1
                force += sign*(R.T @ normal[:3])
                vertical_friction += sign*(R[1:,2] @ normal[1:3])
                n_active += 1
        if phase in {'approach','push','release','post_release'}:
            self.samples.append(dict(time_s=float(data.time-model.opt.timestep),phase=phase,
                ee_z_m=float(data.xpos[self.wrist,2]),target_z_m=float(command[2]),
                ee_pitch_deg=float(np.degrees(np.arcsin(np.clip(data.xmat[self.wrist,8],-1,1)))),
                object_ee_Fx_N=float(force[0]),object_ee_Fy_N=float(force[1]),object_ee_Fz_N=float(force[2]),
                object_ee_friction_Fz_N=float(vertical_friction), active_contacts=n_active))

    def write(self, out):
        if self.samples:
            with (out/'friction_steps.csv').open('x',newline='') as f:
                writer = csv.DictWriter(f, list(self.samples[0]))
                writer.writeheader()
                writer.writerows(self.samples)
        return {k:sorted(v) for k,v in self.pair_mu.items()}


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('case',choices=CASES)
    p.add_argument('mu',type=float,choices=MU)
    a=p.parse_args()
    source = PRIOR/'configs'/f'{a.case}.json'
    reference = BASE/a.case
    key = f'{a.case}_mu{round(a.mu*100):03d}'
    output = RUN/'episodes'/key
    research_spec.validate_action = push_action_spec.validate_action
    research_spec.ACTION_BOUNDS['push'] = push_action_spec.ACTION_BOUNDS['push']
    build = runner.build_scene

    def build_tip_scene(robot, config, path):
        path = Path(build(robot,config,path))
        tree = ET.parse(path)
        assert ET.tostring(tree.getroot()) == ET.tostring(ET.parse(reference/'scene.xml').getroot())
        original = mj.MjModel.from_xml_path(str(path))
        pad = original.geom('link7_collision_0').id
        table = tree.find(".//geom[@name='research_table']")
        contact = tree.find(".//flexcomp[@name='block']/contact")
        friction = contact.get('friction').split()
        assert float(friction[0]) == .5 and table.get('priority') == '1'
        # The flex wins against gripper pads, and the table still wins
        # against the flex. Copy prior effective pad contact parameters.
        contact.set('friction',' '.join([f'{a.mu:.9g}',*friction[1:]]))
        contact.set('priority','2')
        for name in ('solref','solimp'):
            contact.set(name,' '.join(map(str,getattr(original,'geom_'+name)[pad])))
        table.set('priority','3')
        tree.write(path,encoding='unicode')
        return path

    runner.build_scene = build_tip_scene
    observer=PilotObserver()
    result=runner.run('push',output,source,push_step_observer=observer)
    seen=observer.write(output)
    payload=dict(case=a.case,mu_object_gripper=a.mu,reference=str(reference.relative_to(ROOT)),
        configuration='Flex sliding coefficient and priority, table priority. Preserved effective pad solref and solimp.',
        effective_mu=seen, rigid_pad_mu=sorted(observer.rigid_pad_mu),
        rigid_table_solved=observer.rigid_table_solved,other_flex_geoms=sorted(observer.other_flex_geoms))
    with (output/'friction_pilot.json').open('x') as f:
        json.dump(payload,f,indent=2,allow_nan=False)
    for name in ['configuration.json','calibration.json']:
        assert (output/name).read_bytes()==(reference/name).read_bytes()
    assert seen['distal_flex']==[(a.mu,a.mu)]
    assert not seen['proximal_flex'] or seen['proximal_flex']==[(a.mu,a.mu)]
    mt=json.loads(source.read_text())['properties']['mu_table']
    assert seen['table_flex']==[(mt,mt)]
    assert observer.rigid_pad_mu == {(.5,.5)}
    assert observer.rigid_table_solved==0 and not observer.other_flex_geoms
    if a.mu == .5:
        old = json.loads((reference/'summary.json').read_text())
        for field in ('J','status','steps','termination_phase'):
            assert result[field]==old[field], (field,result[field],old[field])
        with np.load(output/'trajectory.npz') as actual, np.load(reference/'trajectory.npz') as expected:
            for attr in ('qpos','qvel','ctrl','time_s'):
                np.testing.assert_array_equal(actual[attr],expected[attr])
    print(key,result['status'],result.get('failure_reason'),result.get('J'),seen,flush=True)
    return int(result['status']=='execution_error')


if __name__=='__main__':
    raise SystemExit(main())
