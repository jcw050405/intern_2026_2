from pathlib import Path
import sys,json
sys.path.insert(0,'minimal_scene');import numpy as np,mujoco
import grasp_insertion_geometry as g
out=Path(Path('/tmp/ik_stab_out').read_text().strip());p=out/'round3/REP_I60';m=mujoco.MjModel.from_xml_path(str(p/'scene.xml'));d=mujoco.MjData(m)
with np.load(p/'final_state.npz') as ar:d.qpos[:]=ar['qpos'];d.ctrl[:]=ar['ctrl']
mujoco.mj_forward(m,d);b=mujoco.mj_name2id(m,mujoco.mjtObj.mjOBJ_BODY,'link6');p0=d.xpos[b].copy();R=np.array([[0.,0.,1.],[0.,1.,0.],[-1.,0.,0.]]);gap=float(json.loads((p/'summary.json').read_text())['phase_end']['grasp_settle']['command_gap_m'])
seg=g.joint_tilt_segment(m,d.qpos[:6],p0+[0,0,.06],R,gap,'lift');dev=max(float(np.linalg.norm(g.rotation_vector(np.array(x['R'])@R.T))) for x in seg['items']);gate=g.collision_gate(m,d,[seg]);report=dict(max_rotation_deviation_deg=float(np.degrees(dev)),min_z_from_start_m=min(x['p'][2]-p0[2] for x in seg['items']),max_xy_excursion_m=max(float(np.linalg.norm(np.array(x['p'])[:2]-p0[:2])) for x in seg['items']),gate=gate)
(out/'diagnostics/insertion_lift_joint_route.json').write_text(json.dumps(report,indent=2));print(report)
