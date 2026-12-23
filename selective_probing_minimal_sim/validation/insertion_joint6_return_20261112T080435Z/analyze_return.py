from pathlib import Path
import json,math
import numpy as np
OUT=Path(__file__).resolve().parent;ROOT=OUT.parents[1];EP=OUT/'episodes/insertion/I01'
def main():
 assert json.loads((OUT/'progress.json').read_text())['counts']['finished']==1
 s=json.loads((EP/'summary.json').read_text());events=[json.loads(x) for x in (EP/'events.jsonl').read_text().splitlines()]
 old=ROOT/'validation/insertion_insert_precheck_off_20261112T074402Z/episodes/insertion/I01'
 with np.load(EP/'trajectory.npz',allow_pickle=False) as a,np.load(old/'trajectory.npz',allow_pickle=False) as b:
  same={k:bool(np.array_equal(a[k],b[k])) for k in ['time_s','phase','qpos','vertices','arm_reference_qpos']}
  q=a['qpos'][:,:6];ref=a['arm_reference_qpos'];phase=a['phase'];t=a['time_s']
  final6=math.degrees(float(q[-1,5]));ix=np.flatnonzero(phase=='tilt_return')
  untilt=dict(frames=len(ix),target_rad=0.,actual_angles_rad=q[ix,5].tolist(),time_s=t[ix].tolist(),
   held_position_joints_commands=(bool(np.all(np.abs(ref[ix[:,None],[1,2,4]]-ref[ix[0],[1,2,4]])<1e-12)) if len(ix) else None),
   first_return_joint6_deg=math.degrees(float(q[ix[0],5])) if len(ix) else None,
   last_return_joint6_deg=math.degrees(float(q[ix[-1],5])) if len(ix) else None)
  stages={name:dict(entered=bool(np.any(phase==name))) for name in ['approach_clearance','approach','close','grasp_settle','lift','transport','tilt','align','insert','tilt_return','release','post_release','done']}
  for e in events:
   if e.get('type')=='motion_settle' and e.get('settled') and e['phase'] in stages:stages[e['phase']]['motion_settled']=True
 result=dict(status=s['status'],J=s.get('J'),error=s.get('error'),error_kind=s.get('error_kind'),stop_phase=s['termination_phase'],stop_time_s=s['simulated_seconds'],
  joint6_return=s['joint6_return'],return_observations=untilt,stages=stages,
  final_actual_joint6_deg=final6,whole_trajectory_bitwise_equal_to_previous=same)
 (OUT/'return_stage_result.json').write_text(json.dumps(result,indent=2)+'\n');print(json.dumps(result,indent=2))
if __name__=='__main__':main()
