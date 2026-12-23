from pathlib import Path
import json,sys
sys.path.insert(0,'minimal_scene');import numpy as np,mujoco
import grasp_insertion_geometry as g
from insertion_observation import InsertionObserver
out=Path(Path('/tmp/ik_stab_out').read_text().strip());p=out/'round4/REP_I60';m=mujoco.MjModel.from_xml_path(str(p/'scene.xml'));d=mujoco.MjData(m)
with np.load(p/'final_state.npz') as a:d.qpos[:]=a['qpos'];d.ctrl[:]=a['ctrl']
mujoco.mj_forward(m,d);fix=json.loads((p/'action.json').read_text())['fixture'];o=InsertionObserver(m,d,fix);st=o.state(d);b=o.wrist;p0=o.s.xpos[b].copy();R=np.array(json.loads((p/'path_align.json').read_text())['segment']['items'][-1]['R']);target=p0+[0,0,-.015+st['inside_leading_depth_m']];gap=float(json.loads((p/'summary.json').read_text())['phase_end']['align']['command_gap_m'])
seg=g.joint_tilt_segment(m,d.qpos[:6],target,R,gap,'insert');points=np.array([x['p'] for x in seg['items']]);dev=max(float(np.linalg.norm(g.rotation_vector(np.array(x['R'])@R.T))) for x in seg['items']);report=dict(max_R_deviation_deg=float(np.degrees(dev)),max_xy_deviation_m=float(np.linalg.norm(points[:,:2]-p0[:2],axis=1).max()),z_monotone=bool(np.all(np.diff(points[:,2])<=1e-8)),target_m=target.tolist(),gate=g.collision_gate(m,d,[seg]));print(report);(out/'diagnostics/insert_joint_route.json').write_text(json.dumps(report,indent=2))
