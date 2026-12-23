from pathlib import Path
import sys,json
sys.path.insert(0,sys.argv[1] if len(sys.argv)>1 else 'minimal_scene')
import numpy as np,mujoco
import grasp_insertion_geometry as g
from insertion_observation import InsertionObserver
out=Path(Path('/tmp/ik_stab_out').read_text().strip());p=out/'round4/REP_I60';m=mujoco.MjModel.from_xml_path(str(p/'scene.xml'));d=mujoco.MjData(m)
with np.load(p/'final_state.npz') as a:d.qpos[:]=a['qpos'];d.ctrl[:]=a['ctrl']
mujoco.mj_forward(m,d);fix=json.loads((p/'action.json').read_text())['fixture'];o=InsertionObserver(m,d,fix);st=o.state(d);b=o.wrist;p0=o.s.xpos[b].copy();R0=o.s.xmat[b].reshape(3,3).copy();R=np.array(json.loads((p/'path_align.json').read_text())['segment']['items'][-1]['R']);target=p0+[0,0,-.015+st['inside_leading_depth_m']];gap=float(json.loads((p/'summary.json').read_text())['phase_end']['align']['command_gap_m'])
seg=g.task_pose_segment(m,d.qpos[:6],p0,R0,target,R,gap,'insert');pts=np.array([x['p'] for x in seg['items']]);assert np.linalg.norm(pts[-1]-target)<2e-5;assert np.linalg.norm(pts[:,:2]-p0[:2],axis=1).max()<=.002;assert np.all(np.diff(pts[:,2])<=1e-8);assert max(np.linalg.norm(g.rotation_vector(np.array(x['R'])@R.T)) for x in seg['items'])<=np.radians(3);assert g.collision_gate(m,d,[seg])['pass'];print('PASS_BOUNDED_INSERT_SAME_ENDPOINT')
