"""Stopped-state IK diagnosis only: no mj_step or physics rollout."""
from pathlib import Path
import sys,json,numpy as np,mujoco,math
out=Path(__file__).resolve().parent
sys.path.insert(0,str(out.parents[1]/'minimal_scene'))
from grasp_insertion_geometry import tilt_target,axis_rotation,rotation_vector,solve_pose
p=out/'insertion_cube80';m=mujoco.MjModel.from_xml_path(str(p/'scene.xml'));d=mujoco.MjData(m)
a=np.load(p/'final_state.npz');d.qpos[:]=a['qpos'];mujoco.mj_fwdPosition(m,d)
bid=mujoco.mj_name2id(m,mujoco.mjtObj.mjOBJ_BODY,'link6');j=mujoco.mj_name2id(m,mujoco.mjtObj.mjOBJ_JOINT,'joint7')
p0=d.xpos[bid].copy();R0=d.xmat[bid].reshape(3,3).copy();axis=d.xaxis[j].copy();axis*=1 if axis[1]>=0 else -1
center=np.average(d.flexvert_xpos,axis=0,weights=m.body_mass[m.flex_vertbodyid]);Rg=np.array([[0.,0.,1.],[0.,1.,0.],[-1.,0.,0.]])
p1,R1=tilt_target(Rg,R0,axis,5.,p0,center);rot=rotation_vector(R1@R0.T);angle=np.linalg.norm(rot)
n=max(1,math.ceil(np.linalg.norm(p1-p0)/.001),math.ceil(angle/math.radians(1)))
q=d.qpos[:6].copy()
for i in range(n+1):
 f=i/n;R=axis_rotation(rot,angle*f)@R0 if angle>1e-10 else R0.copy();p=p0+(p1-p0)*f
 try:q=solve_pose(m,q,p,R)
 except RuntimeError as exc:
  print('failed segment',i,'/',n,'target',p,'angle',angle)
  np.savez(out/'failed_ik.npz',seed=q,target=p,R=R)
  for damping in [1e-6,1e-8,1e-10]:
   z=q.copy()
   for k in range(2000):
    d.qpos[:6]=z;mujoco.mj_fwdPosition(m,d)
    e=np.r_[p-d.xpos[bid],rotation_vector(R@d.xmat[bid].reshape(3,3).T)]
    if np.linalg.norm(e[:3])<2e-5 and np.linalg.norm(e[3:])<1e-5:break
    jp=np.zeros((3,m.nv));jr=jp.copy();mujoco.mj_jacBody(m,d,jp,jr,bid);J=np.vstack([jp[:,:6],jr[:,:6]])
    dq=J.T@np.linalg.solve(J@J.T+damping*np.eye(6),e)
    z=np.clip(z+np.clip(dq,-.08,.08),m.jnt_range[:6,0]+1e-6,m.jnt_range[:6,1]-1e-6)
   print('damping',damping,'iters',k,'pos',np.linalg.norm(e[:3]),'rot',np.linalg.norm(e[3:]),'q',z,'sigma_min',np.linalg.svd(J,compute_uv=False)[-1])
  break
