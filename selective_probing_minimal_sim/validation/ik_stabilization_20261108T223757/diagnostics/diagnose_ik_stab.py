import sys,json,math
from pathlib import Path
sys.path.insert(0,'minimal_scene');sys.path.insert(0,'data_collection/saltelli_20261103T205659/sampler_packages')
import mujoco,numpy as np
from scipy.optimize import least_squares
import grasp_insertion_geometry as g
from push_observation import PushObserver
out=Path('/tmp/ik_stab_out').read_text().strip();out=Path(out);old=Path('validation/insertion_lift60_20261108T221351');reports={}
for ID in ['I60_P01','I60_P05','I60_P07','REP_I60','I60_P06']:
 p=old/ID;c=json.loads((p/'configuration.json').read_text());a=json.loads((p/'action.json').read_text())['action'];m=mujoco.MjModel.from_xml_path(str(p/'scene.xml'));d=mujoco.MjData(m)
 with np.load(p/'final_state.npz') as ar:d.qpos[:]=ar['qpos'];d.qvel[:]=ar['qvel'];d.ctrl[:]=ar['ctrl']
 mujoco.mj_forward(m,d);o=PushObserver(m,d);st=o.state(d);bid=o.wrist;p0=o.s.xpos[bid].copy();R0=o.s.xmat[bid].reshape(3,3).copy();seed=d.qpos[:6].copy();gap=float(json.loads((p/'summary.json').read_text())['phase_end'][json.loads((p/'summary.json').read_text())['termination_phase']]['command_gap_m']);W=H=.045;top=float(o.s.geom_xpos[o.table,2]+m.geom_size[o.table,2])
 if ID=='I60_P01':
  target=p0+[0,0,top+a['height_ratio']*H-o.s.geom_xpos[o.pads[0],2]];target[:2]+=np.array(json.loads((p/'scene_config.json').read_text())['piper_scene_development_only']['block_center_m'])[:2]-o.s.geom_xpos[[o.pads[0],o.pads[2]]].mean(axis=0)[:2];R=R0;phase='approach'
 elif ID in ['I60_P05','I60_P07']:target,R=g.grasp_target(m,d,st['center'],st['height_m']+top,a['height_ratio'],W,H);phase='approach'
 elif ID=='REP_I60':
  R=np.asarray(json.loads((p/'path_tilt.json').read_text())['segment']['items'][-1]['R']);mouth=np.asarray(json.loads((p/'action.json').read_text())['fixture']['mouth_world_m']);target=p0+np.r_[mouth[:2]-st['center'][:2],0.];phase='align'
 else:
  axis=o.s.xaxis[o.joint7].copy();axis*=1 if axis[1]>=0 else -1;target,R=g.tilt_target(np.array([[0.,0.,1.],[0.,1.,0.],[-1.,0.,0.]]),R0,axis,a['tilt_deg'],p0,st['center']);phase='tilt'
 scratch=mujoco.MjData(m);calls=[]
 def fk(q):scratch.qpos[:6]=q;mujoco.mj_fwdPosition(m,scratch);return scratch.xpos[bid].copy(),scratch.xmat[bid].reshape(3,3).copy()
 def traced(model,qseed,goal,Rgoal,*args):
  q=np.asarray(qseed).copy();hist=[];clips=0
  for it in range(400):
   pos,rot=fk(q);e=np.r_[goal-pos,g.rotation_vector(Rgoal@rot.T)];jp=np.zeros((3,m.nv));jr=jp.copy();mujoco.mj_jacBody(m,scratch,jp,jr,bid);J=np.vstack([jp[:,:6],jr[:,:6]]);sv=np.linalg.svd(J,compute_uv=False)
   hist.append(dict(iteration=it,q=q.tolist(),position_error_m=float(np.linalg.norm(e[:3])),rotation_error_rad=float(np.linalg.norm(e[3:])),sigma_min=float(sv[-1]),condition=float(sv[0]/max(sv[-1],1e-30))))
   if np.linalg.norm(e[:3])<2e-5 and np.linalg.norm(e[3:])<1e-5:break
   dq=J.T@np.linalg.solve(J@J.T+1e-6*np.eye(6),e);raw=q+np.clip(dq,-.08,.08);q=np.clip(raw,m.jnt_range[:6,0]+1e-6,m.jnt_range[:6,1]-1e-6);clips+=int(np.any(q!=raw))
  ok=hist[-1]['position_error_m']<2e-5 and hist[-1]['rotation_error_rad']<1e-5
  calls.append(dict(seed=np.asarray(qseed).tolist(),target=np.asarray(goal).tolist(),R=np.asarray(Rgoal).tolist(),success=ok,clipped_iterations=clips,history=hist))
  if not ok:raise g.IKError('diagnostic reproduced')
  return q
 original=g.solve_pose;g.solve_pose=traced
 try:g.task_pose_segment(m,seed,p0,R0,target,R,gap,phase)
 except g.IKError:pass
 finally:g.solve_pose=original
 fail=next(x for x in calls if not x['success']);goal=np.asarray(fail['target']);Rg=np.asarray(fail['R']);attempts=[]
 for which,goal2,R2 in [('failed_waypoint',goal,Rg),('endpoint',target,R)]:
  def residual(q):
   pp,rr=fk(q);return np.r_[(pp-goal2)/2e-5,g.rotation_vector(rr@R2.T)/1e-5]
  seeds=[seed,d.ctrl[:6].copy()]
  for sign in [-1,1]:
   qq=seed.copy();qq[1:3]=[.3,-.4];qq[3:]=[sign*1.4,-sign*.3,-sign*1.4];seeds.append(qq)
  best=None
  for qq in seeds:
   opt=least_squares(residual,np.clip(qq,m.jnt_range[:6,0]+1e-8,m.jnt_range[:6,1]-1e-8),bounds=(m.jnt_range[:6,0]+1e-8,m.jnt_range[:6,1]-1e-8),max_nfev=250,ftol=1e-11,xtol=1e-11,gtol=1e-10)
   er=residual(opt.x);r=dict(which=which,q=opt.x.tolist(),position_error_m=float(np.linalg.norm(er[:3])*2e-5),rotation_error_rad=float(np.linalg.norm(er[3:])*1e-5),nfev=opt.nfev)
   if best is None or np.linalg.norm(er)<best[0]:best=(np.linalg.norm(er),r)
  attempts.append(best[1])
 report=dict(id=ID,phase=phase,q_actual=seed.tolist(),q_cmd=d.ctrl[:6].tolist(),p_actual=p0.tolist(),R_actual=R0.tolist(),endpoint=target.tolist(),R_endpoint=R.tolist(),failed_call_index=calls.index(fail),old_calls=calls,alternative_bounded_search=attempts)
 (out/'diagnostics'/(ID+'.json')).write_text(json.dumps(report,indent=2));reports[ID]={k:v for k,v in report.items() if k!='old_calls'};reports[ID]['old_final']=fail['history'][-1];reports[ID]['clipped_iterations']=fail['clipped_iterations']
 print(ID,json.dumps(dict(failed_call=report['failed_call_index'],old_final=fail['history'][-1],clipped=fail['clipped_iterations'],alternatives=attempts)),flush=True)
(out/'diagnostics/summary.json').write_text(json.dumps(reports,indent=2))
