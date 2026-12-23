import sys;sys.path.insert(0,'data_collection/saltelli_20261103T205659/sampler_packages');sys.path.insert(0,'minimal_scene')
from scipy.optimize import least_squares
from pathlib import Path
import numpy as np,mujoco,json
from grasp_insertion_geometry import rotation_vector
p=Path('validation/task_recovery_20261108/push_final/push');m=mujoco.MjModel.from_xml_path(str(p/'scene.xml'));d=mujoco.MjData(m);b=mujoco.mj_name2id(m,mujoco.mjtObj.mjOBJ_BODY,'link6')
with np.load(p/'trajectory.npz') as a:
 R=a['wrist_R'][0];j=np.flatnonzero(a['phase']=='lateral_align')[-1];d.qpos[:6]=a['ctrl'][j,:6];mujoco.mj_fwdPosition(m,d);start=d.xpos[b].copy()
target=start+[.08,0,0];answers=[]
def res(q):
 d.qpos[:6]=q;mujoco.mj_fwdPosition(m,d);return np.r_[(d.xpos[b]-target)/2e-5,rotation_vector(d.xmat[b].reshape(3,3)@R.T)/1e-5]
for q2,q3 in [(.3,-.2),(.6,-.3),(1.,-1.)]:
 for angle in [-1.5,0,1.5]:
  for q5 in [-.4,.4]:
   seed=[0,q2,q3,angle,q5,-angle]
   result=least_squares(res,seed,bounds=(m.jnt_range[:6,0]+1e-6,m.jnt_range[:6,1]-1e-6),max_nfev=250,xtol=1e-12,ftol=1e-12,gtol=1e-10)
   e=res(result.x);record=dict(position=float(np.linalg.norm(e[:3])*2e-5),rotation=float(np.linalg.norm(e[3:])*1e-5),q=result.x.tolist())
   if record['position']<1e-5 and record['rotation']<1e-5:answers.append(record)
print('start',start.tolist(),'end',target.tolist(),'solutions',json.dumps(answers))
Path('validation/task_recovery_20261108/diagnostics/push_full_path_endpoint_search.json').write_text(json.dumps(dict(start=start.tolist(),target=target.tolist(),solutions=answers,method='bounded diagnostic optimization, no physics'),indent=2))
