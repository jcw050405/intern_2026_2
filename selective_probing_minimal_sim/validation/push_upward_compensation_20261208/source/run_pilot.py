"""Run one Push compensation condition using the frozen corrected setup."""
import argparse
import csv
import json
from pathlib import Path
import sys

import numpy as np

ROOT=Path(__file__).resolve().parents[3]
RUN=Path(__file__).resolve().parents[1]
PRIOR=ROOT/'validation/push_trajectory_correction_20261207'
FROZEN=ROOT/'data_collection/push_saltelli_final_20261206T111110Z/source_frozen/minimal_scene'
sys.path.extend([str(PRIOR/'source'),str(FROZEN)])
import research_tasks as runner
import research_spec
import push_action_spec
from trajectory_metrics import Measurements


class Recorder:
    def __init__(self,episode):
        self.episode=episode
        self.rows=[]
        self.measurements=None

    def __call__(self,m,d,live,step,phase,target,state):
        if phase not in ('approach','push','release','post_release'):
            return
        if self.measurements is None:
            ref=json.loads((self.episode/'push_horizontal_reference.json').read_text())
            self.measurements=Measurements(m,np.asarray(ref['wrist_R_world']))
        self.rows.append(self.measurements.measure(m,d,state,live.time,phase,target,live.ctrl,live.qvel))


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('speed',choices=('005','010','020'))
    p.add_argument('rise_mm',type=int,choices=(3,6,9,12))
    args=p.parse_args()
    case=f'grid_v{args.speed}_h075'
    out=RUN/'episodes'/f'{case}_z{args.rise_mm:02}'
    source=PRIOR/'configs'/f'{case}.json'
    reference=ROOT/'validation/push_contact_dynamics_20261207/episodes'/case
    research_spec.validate_action=push_action_spec.validate_action
    research_spec.ACTION_BOUNDS['push']=push_action_spec.ACTION_BOUNDS['push']
    recorder=Recorder(out)
    result=runner.run('push',out,source,push_state_observer=recorder,push_z_rise_m=args.rise_mm/1000.)
    for artifact in ('scene.xml','configuration.json','calibration.json'):
        assert (out/artifact).read_bytes()==(reference/artifact).read_bytes(),artifact
    for name in ('preapproach_raise','contact_height_align','push_preapproach','lateral_align'):
        file=f'path_{name}.json'
        assert (out/file).read_bytes()==(reference/file).read_bytes(),file
    if recorder.rows:
        with (out/'compensation_steps.csv').open('x',newline='') as f:
            writer=csv.DictWriter(f,list(recorder.rows[0]))
            writer.writeheader();writer.writerows(recorder.rows)
    payload=dict(reference=str(reference.relative_to(ROOT)),rise_mm=args.rise_mm,case=case,
                 source='post-step state; target before integration')
    (out/'compensation.json').write_text(json.dumps(payload,indent=2))
    print(out.name,result['status'],result['J'],result.get('failure_reason'),result.get('error'),flush=True)
    return int(result['status']=='execution_error')


if __name__=='__main__':
    raise SystemExit(main())
