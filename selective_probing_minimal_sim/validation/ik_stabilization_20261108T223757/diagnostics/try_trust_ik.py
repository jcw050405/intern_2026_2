import sys,json,math
from pathlib import Path
sys.path.insert(0,'minimal_scene');import numpy as np,mujoco
from grasp_insertion_geometry import rotation_vector
out=Path('/tmp/ik_stab_out').read_text().strip();out=Path(out)
def trust(m,seed,target,R,tolp=2e-5,tolr=1e-5):
 d=mujoco.MjData(m);bid=mujoco.mj_name2id(m,mujoco.mjtObj.mjOBJ_BODY,'link6');low=m.jnt_range[:6,0]+1e-6;high=m.jnt_range[:6,1]-1e-6
 def err(q):
  d.qpos[:6]=q;mujoco.mj_fwdPosition(m,d);return np.r_[target-d.xpos[bid],rotation_vector(R@d.xmat[bid].reshape(3,3).T)]
 candidates=[np.asarray(seed).copy()]
 for sign in [-1,1]:
  q=np.asarray(seed).copy();q[1:3]=[max(q[1],.15),min(q[2],-.2)];q[3:]=[sign*1.4,-sign*.3,-sign*1.4];candidates.append(q)
 logs=[]
 for seed2 in candidates:
  q=np.clip(seed2,low,high);lam=1e-6;hist=[]
  for it in range(250):
   e=err(q);cost=e@e;hist.append([float(np.linalg.norm(e[:3])),float(np.linalg.norm(e[3:]))])
   if hist[-1][0]<tolp and hist[-1][1]<tolr:return q,dict(success=True,iterations=it,attempts=len(logs)+1,residual=hist[-1])
   jp=np.zeros((3,m.nv));jr=jp.copy();mujoco.mj_jacBody(m,d,jp,jr,bid);J=np.vstack([jp[:,:6],jr[:,:6]])
   active=np.ones(6,bool);dq=np.zeros(6)
   for z in range(7):
    A=J[:,active];dq[:]=0;dq[active]=A.T@np.linalg.solve(A@A.T+lam*np.eye(6),e)
    outward=((q<=low+1e-7)&(dq<0))|((q>=high-1e-7)&(dq>0))
    if not np.any(outward&active):break
    active[outward]=False
   scale=min(1.,.15/max(np.max(np.abs(dq)),1e-30));dq*=scale
   accepted=False
   for ls in range(10):
    qnext=np.clip(q+dq*(.5**ls),low,high);en=err(qnext)
    if en@en<cost-1e-16:q=qnext;lam=max(1e-10,lam*.5);accepted=True;break
   if not accepted:
    lam=min(.1,lam*10)
    if lam>=.1:break
  logs.append(hist[-1])
 return None,dict(success=False,attempts=len(logs),residuals=logs)
if __name__=='__main__':
 for ID in ['I60_P01','I60_P05','REP_I60','I60_P06']:
  r=json.loads((out/'diagnostics'/f'{ID}.json').read_text());m=mujoco.MjModel.from_xml_path(f'validation/insertion_lift60_20261108T221351/{ID}/scene.xml');target=np.array(r['endpoint']);R=np.array(r['R_endpoint'])
  for shift in ([0,.01,.02,.03] if ID in ['I60_P01','I60_P05'] else [0]):
   q,info=trust(m,np.array(r['q_actual']),target+[shift,0,0],R);print(ID,'shift',shift,info,'q',q.tolist() if q is not None else None,flush=True)
