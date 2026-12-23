import sys,json
from pathlib import Path
sys.path.insert(0,'minimal_scene');sys.path.insert(0,'/tmp');sys.path.insert(0,'data_collection/saltelli_20261103T205659/sampler_packages')
import numpy as np,mujoco
from scipy.optimize import least_squares
from grasp_insertion_geometry import rotation_vector
from try_trust_ik import trust
out=Path('/tmp/ik_stab_out').read_text().strip();out=Path(out)
for ID in ['I60_P01','I60_P05']:
 r=json.loads((out/'diagnostics'/f'{ID}.json').read_text());m=mujoco.MjModel.from_xml_path(f'validation/insertion_lift60_20261108T221351/{ID}/scene.xml');d=mujoco.MjData(m);bid=mujoco.mj_name2id(m,mujoco.mjtObj.mjOBJ_BODY,'link6');goal=np.array(r['endpoint']);R=np.array(r['R_endpoint']);rng=np.random.default_rng(103)
 best=None
 def fun(q):
  d.qpos[:6]=q;mujoco.mj_fwdPosition(m,d);return np.r_[(d.xpos[bid]-goal)/2e-5,rotation_vector(d.xmat[bid].reshape(3,3)@R.T)/1e-5]
 for n in range(16):
  seed=rng.uniform(m.jnt_range[:6,0]+1e-7,m.jnt_range[:6,1]-1e-7);res=least_squares(fun,seed,bounds=(m.jnt_range[:6,0]+1e-7,m.jnt_range[:6,1]-1e-7),max_nfev=150);ee=fun(res.x)
  info=dict(pos_m=float(np.linalg.norm(ee[:3])*2e-5),rot_rad=float(np.linalg.norm(ee[3:])*1e-5),q=res.x.tolist())
  if best is None or np.linalg.norm(ee)<best[0]:best=(np.linalg.norm(ee),info)
 print(ID,'broad_search_best',best[1],flush=True)
 for dx,dz in [(0,.04),(.094,.04),(.094,.06)]:
  q,info=trust(m,np.array([0,.5,-.3,0,-.2,0]),goal+[dx,0,dz],R);print(ID,'workspace',dx,dz,info,flush=True)
