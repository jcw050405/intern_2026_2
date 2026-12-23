from pathlib import Path
import csv,json,math,sys
import numpy as np
import mujoco
OUT=Path(__file__).resolve().parent;ROOT=OUT.parents[1];EP=OUT/'episodes/insertion/I01'
sys.path.insert(0,str(ROOT/'minimal_scene'))
from push_observation import contact_group

def main():
 assert json.loads((OUT/'progress.json').read_text())['counts']['finished']==1
 s=json.loads((EP/'summary.json').read_text());events=[json.loads(x) for x in (EP/'events.jsonl').read_text().splitlines()]
 with (EP/'metrics.csv').open() as f:metrics=list(csv.DictReader(f))
 contact=[r for r in metrics if float(r.get('robot_fixture_contacts') or 0)>0]
 with np.load(EP/'trajectory.npz',allow_pickle=False) as a:
  R=a['object_fit_R'][-1];center=a['center'][-1];last_vertices=a['vertices'][-1].copy()
  rpy=[math.degrees(math.atan2(R[2,1],R[2,2])),math.degrees(math.atan2(-R[2,0],math.hypot(R[0,0],R[1,0]))),math.degrees(math.atan2(R[1,0],R[0,0]))]
  old=ROOT/'validation/insertion_joint_roles_20261112T072041Z/episodes/insertion/I01'
  with np.load(old/'trajectory.npz',allow_pickle=False) as b:
   n=len(b['time_s']);same={k:bool(np.array_equal(a[k][:n],b[k])) for k in ['time_s','phase','qpos','vertices','arm_reference_qpos']}
 m=mujoco.MjModel.from_xml_path(str(EP/'scene.xml'));d=mujoco.MjData(m)
 with np.load(EP/'final_state.npz') as a:mujoco.mj_setState(m,d,a['integration'],mujoco.mjtState.mjSTATE_INTEGRATION)
 mujoco.mj_fwdPosition(m,d)
 assert np.max(np.abs(d.flexvert_xpos-last_vertices))<1e-12
 actual=[]
 for c in d.contact:
  if c.dist>0 or c.exclude or np.any(c.flex>=0):continue
  names=[mujoco.mj_id2name(m,mujoco.mjtObj.mjOBJ_GEOM,int(g)) for g in c.geom]
  if not any(n and n.startswith('insertion_') for n in names):continue
  if not any(contact_group(m,int(g)) in ['tool','other_robot'] for g in c.geom):continue
  actual.append(dict(geom_names=names,distance_m=float(c.dist),time_state_s=float(d.time)))
 last=metrics[-1]
 out=dict(status=s['status'],J=s.get('J'),failure_reason=s.get('failure_reason'),error_kind=s.get('error_kind'),error=s.get('error'),
  insert_entered=any(e.get('type')=='phase_enter' and e.get('phase')=='insert' for e in events),
  termination_phase=s['termination_phase'],evaluation_complete=s['evaluation_complete'],numerically_valid=s['numerically_valid'],
  first_current_robot_slot_contact_time_s=float(contact[0]['time_state_s']) if contact else None,
  final_current_actual_contacts=actual,final_left_depth_mm=float(last['left_depth_m'])*1000,
  final_right_depth_mm=float(last['right_depth_m'])*1000,final_effective_depth_mm=float(last['effective_depth_m'])*1000,
  depth_source='last saved state; not a completed post-release evaluation' if not s['evaluation_complete'] else 'completed evaluation',
  final_object_center_world_m=center.tolist(),final_object_fit_R_world=R.tolist(),final_object_rpy_ZYX_deg=rpy,
  object_pose_definition='best-fit rigid orientation from deformed vertices; roll/pitch/yaw with R=Rz(yaw)Ry(pitch)Rx(roll)',
  preceding_trajectory_bitwise_equal_to_previous=same,frames_unchanged_before_insert=n,
  path_insert_gate=json.loads((EP/'path_insert.json').read_text())['gate'],
  path_insert_policy=json.loads((EP/'path_insert.json').read_text()).get('tool_fixture_precheck_policy'))
 (OUT/'contact_pose_result.json').write_text(json.dumps(out,indent=2)+'\n');print(json.dumps(out,indent=2))
if __name__=='__main__':main()
