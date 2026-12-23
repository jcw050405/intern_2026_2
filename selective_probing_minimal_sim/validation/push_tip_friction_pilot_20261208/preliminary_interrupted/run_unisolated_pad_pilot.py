"""Pilot sweep of sliding friction on the two distal Push collision pads."""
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
        self.other_distal_solved = {}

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
        relevant = (np.isin(geoms,self.tool+[self.table]).any(axis=1)) & (address>=0)
        for i in np.flatnonzero(relevant):
            c = data.contact[int(i)]
            if not np.any(flex[i]>=0):
                if np.isin(geoms[i], self.distal).any():
                    normal.fill(0.)
                    mj.mj_contactForce(model,data,int(i),normal)
                    if np.linalg.norm(normal) > 1e-9:
                        pair = ' / '.join(model.geom(int(g)).name or f'geom#{g}' for g in geoms[i])
                        self.other_distal_solved[pair] = self.other_distal_solved.get(pair,0) + 1
                continue
            rigid = int(np.argmax(flex[i]<0))
            g = int(geoms[i,rigid])
            if g == self.table:
                self.pair_mu['table_flex'].add(tuple(map(float,c.friction[:2])))
                continue
            self.pair_mu['distal_flex' if g in self.distal else 'proximal_flex'].add(tuple(map(float,c.friction[:2])))
            if phase not in {'approach','push','release','post_release'}:
                continue
            normal.fill(0.)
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
    p.add_argument('mu',type=float,choices=MU[1:])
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
        found = set()
        for geom in tree.iter('geom'):
            name = geom.get('name')
            if name in DISTAL:
                friction = geom.get('friction').split()
                assert float(friction[0]) == .5
                geom.set('friction',' '.join([f'{a.mu:.9g}',*friction[1:]]))
                found.add(name)
        assert found == DISTAL
        tree.write(path,encoding='unicode')
        for geom in tree.iter('geom'):
            if geom.get('name') in DISTAL:
                friction = geom.get('friction').split()
                geom.set('friction',' '.join(['0.5',*friction[1:]]))
        assert ET.tostring(tree.getroot()) == ET.tostring(ET.parse(reference/'scene.xml').getroot())
        return path

    runner.build_scene = build_tip_scene
    observer=PilotObserver()
    result=runner.run('push',output,source,push_step_observer=observer)
    seen=observer.write(output)
    payload=dict(case=a.case,mu_distal=a.mu,reference=str(reference.relative_to(ROOT)),
        compared_xml='Only the sliding coefficient of the two distal pads differs',
        effective_mu=seen, other_distal_solved=observer.other_distal_solved)
    with (output/'friction_pilot.json').open('x') as f:
        json.dump(payload,f,indent=2,allow_nan=False)
    for name in ['configuration.json','calibration.json']:
        assert (output/name).read_bytes()==(reference/name).read_bytes()
    if seen['distal_flex']:
        assert seen['distal_flex']==[(a.mu,a.mu)]
    if seen['table_flex']:
        mt=json.loads(source.read_text())['properties']['mu_table']
        assert seen['table_flex']==[(mt,mt)]
    print(key,result['status'],result.get('failure_reason'),result.get('J'),seen,observer.other_distal_solved,flush=True)
    return int(result['status']=='execution_error')


if __name__=='__main__':
    raise SystemExit(main())
