import sys;sys.path.insert(0,'data_collection/saltelli_20261103T205659/sampler_packages');sys.path.insert(0,'minimal_scene')
from scipy.optimize import least_squares
import mujoco,numpy as np,json
from grasp_insertion_geometry import rotation_vector
m=mujoco.MjModel.from_xml_path('validation/zero_home_validation_20261104/push/scene.xml');d=mujoco.MjData(m);bid=mujoco.mj_name2id(m,mujoco.mjtObj.mjOBJ_BODY,'link6');mujoco.mj_fwdPosition(m,d);origin=d.xpos[bid].copy();R=d.xmat[bid].reshape(3,3).copy()
for dx,dz in [(0,.05),(.05,.03),(.05,.05),(.05,.07),(.07,.05),(.07,.07)]:
 target=origin+[dx,0,dz]
 def res(q):
  d.qpos[:6]=q;mujoco.mj_fwdPosition(m,d);return np.r_[(d.xpos[bid]-target)/2e-5,rotation_vector(d.xmat[bid].reshape(3,3)@R.T)/1e-5]
 r=least_squares(res,[0,.5,-.5,0,.1,0],bounds=(m.jnt_range[:6,0],m.jnt_range[:6,1]),max_nfev=200,xtol=1e-12,ftol=1e-12,gtol=1e-10)
 e=res(r.x);print(dx,dz,'pos',np.linalg.norm(e[:3])*2e-5,'rot',np.linalg.norm(e[3:])*1e-5,'q',r.x.tolist(),flush=True)
