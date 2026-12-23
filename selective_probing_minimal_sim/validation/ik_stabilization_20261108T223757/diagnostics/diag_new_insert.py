from pathlib import Path
import json,sys
sys.path.insert(0,'minimal_scene');sys.path.insert(0,'data_collection/saltelli_20261103T205659/sampler_packages')
import numpy as np,mujoco
import grasp_insertion_geometry as g
from insertion_observation import InsertionObserver
from scipy.optimize import least_squares
out=Path(Path('/tmp/ik_stab_out').read_text().strip());p=out/'round1/I60_P06';m=mujoco.MjModel.from_xml_path(str(p/'scene.xml'));d=mujoco.MjData(m)
with np.load(p/'final_state.npz') as a:d.qpos[:]=a['qpos'];d.ctrl[:]=a['ctrl']
mujoco.mj_forward(m,d);f=json.loads((p/'action.json').read_text())['fixture'];o=InsertionObserver(m,d,f);st=o.state(d);b=o.wrist;origin=o.s.xpos[b].copy();R0=o.s.xmat[b].reshape(3,3).copy();R=np.array(json.loads((p/'path_align.json').read_text())['segment']['items'][-1]['R']);delta=np.array([0,0,-.015+st['inside_leading_depth_m']]);gap=float(json.loads((p/'summary.json').read_text())['phase_end']['align']['command_gap_m'])
print('ACTUAL',origin,'delta',delta,'q',d.qpos[:6],'CMD',d.ctrl[:6],flush=True)
for mode in ['actual','command']:
 s=mujoco.MjData(m);q=d.qpos[:6].copy() if mode=='actual' else d.ctrl[:6].copy();s.qpos[:6]=q;mujoco.mj_fwdPosition(m,s);p0=s.xpos[b].copy();r0=s.xmat[b].reshape(3,3).copy();goal=p0+delta
 try:
  seg=g.pose_segment(m,q,p0,r0,goal,R,gap,'insert');print(mode,'PASS','endpoint',goal.tolist(),flush=True)
 except Exception as e:print(mode,'FAIL',str(e),flush=True)
Rnom=g.axis_rotation([0,1,0],np.radians(10))@np.array([[0.,0.,1.],[0.,1.,0.],[-1.,0.,0.]])
for dy in [0,.0014-origin[1]]:
 start=origin+[0,dy,0];q=g.solve_pose(m,d.qpos[:6],start,Rnom)
 try:
  seg=g.pose_segment(m,q,start,Rnom,start+delta,Rnom,gap,'insert');print('NOMINAL_AXIS',dy,'PASS',flush=True)
 except Exception as e:print('NOMINAL_AXIS',dy,'FAIL',str(e),flush=True)
