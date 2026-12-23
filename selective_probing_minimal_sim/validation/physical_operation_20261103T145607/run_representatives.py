"""Bounded representative checks. No sweep or training dataset."""
from pathlib import Path
import json,sys
ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/'minimal_scene'))
from research_tasks import run
out=Path(__file__).resolve().parent
base=json.loads((ROOT/'minimal_scene/config/research_b3_b5.json').read_text())
cal=ROOT/'validation/research_b3_b5_20261103T134443/calibration_squishy_band/calibration.json'
base['calibration']=str(cal)
# These are independent, approved action-domain representative conditions.
base['actions']['lift']['grip_force_N']=2.
base['actions']['insertion']['grip_force_N']=3.
base['execution']['arm_bias_compensation']=True
cfg=out/'bias_only.json';cfg.write_text(json.dumps(base,indent=2))
for task in ['lift','push']:
 s=run(task,out/(task+'_bias'),cfg)
 print(task,'bias',{k:s.get(k) for k in ['status','engineering_result','R_hold','final_bottom_m','max_applied_penetration_m','error']},flush=True)
base['contact_model']={'solref':[.004,1.]}
cfg=out/'contact_4ms.json';cfg.write_text(json.dumps(base,indent=2))
for task in ['lift','push']:
 s=run(task,out/(task+'_contact'),cfg)
 print(task,'contact',{k:s.get(k) for k in ['status','engineering_result','R_hold','final_bottom_m','max_applied_penetration_m','error']},flush=True)
