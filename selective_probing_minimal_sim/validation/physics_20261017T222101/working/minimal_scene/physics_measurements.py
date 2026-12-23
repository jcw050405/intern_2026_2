"""Same-time geometric observations; never change the integration state."""
import mujoco
import numpy as np


def current_observation(model,data,scratch):
    mujoco.mj_copyData(scratch,model,data)
    mujoco.mj_fwdPosition(model,scratch)
    return scratch


def table_clearances(vertices,pos,rotation,halfsize,radius):
    local=(vertices-pos)@rotation
    node=local[:,2]-halfsize[2]
    return node,node-radius


def rigid_fit(reference,vertices):
    a=reference-reference.mean(axis=0);b=vertices-vertices.mean(axis=0)
    u,_,vt=np.linalg.svd(a.T@b)
    sign=np.eye(3);sign[2,2]=np.linalg.det(vt.T@u.T)
    rotation=vt.T@sign@u.T
    residual=np.sqrt(np.mean(np.sum((a@rotation.T-b)**2,axis=1)))
    return rotation,float(residual)
