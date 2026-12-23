"""Geometry-preserving diagnostic interventions; never modify original models."""
import xml.etree.ElementTree as ET
import mujoco
import numpy as np


def force_on_side(contact, local_force, side):
    return contact.frame.reshape(3,3).T @ local_force * (1 if side==1 else -1)


def weld_xml(path, model, observed, mode):
    root=ET.parse(path).getroot()
    selected=list(range(1,7)) if mode=='arm' else (list(range(7,9)) if mode=='gripper' else list(range(1,9)))
    names={f'joint{i}' for i in selected}
    for body in root.find('worldbody').iter('body'):
        joints=[j for j in body.findall('joint') if j.get('name') in names]
        if not joints:continue
        bid=mujoco.mj_name2id(model,mujoco.mjtObj.mjOBJ_BODY,body.get('name'));parent=model.body_parentid[bid]
        rp=observed.xmat[parent].reshape(3,3);rb=observed.xmat[bid].reshape(3,3)
        pos=rp.T@(observed.xpos[bid]-observed.xpos[parent]);quat=np.zeros(4)
        mujoco.mju_mat2Quat(quat,(rp.T@rb).ravel())
        for field in ['euler','axisangle','xyaxes','zaxis']:body.attrib.pop(field,None)
        body.set('pos',' '.join(format(x,'.17g') for x in pos));body.set('quat',' '.join(format(x,'.17g') for x in quat))
        for j in joints:body.remove(j)
    for section in ['actuator','equality']:
        node=root.find(section)
        if node is not None:
            for entry in list(node):
                if any(entry.get(k) in names for k in ['joint','joint1','joint2']):node.remove(entry)
    key=root.find('keyframe')
    if key is not None:root.remove(key)
    return ET.tostring(root,encoding='unicode')


def map_state(old_model, old, model):
    data=mujoco.MjData(model);data.time=old.time
    for jid in range(model.njnt):
        name=mujoco.mj_id2name(model,mujoco.mjtObj.mjOBJ_JOINT,jid)
        if not name or not name.startswith('joint'):continue
        src=mujoco.mj_name2id(old_model,mujoco.mjtObj.mjOBJ_JOINT,name)
        qa=model.jnt_qposadr[jid];va=model.jnt_dofadr[jid];sq=old_model.jnt_qposadr[src];sv=old_model.jnt_dofadr[src]
        data.qpos[qa]=old.qpos[sq];data.qvel[va]=old.qvel[sv];data.qacc_warmstart[va]=old.qacc_warmstart[sv]
    count=old_model.nflexvert*3
    data.qpos[-count:]=old.qpos[-count:];data.qvel[-count:]=old.qvel[-count:];data.qacc_warmstart[-count:]=old.qacc_warmstart[-count:]
    for aid in range(model.nu):
        name=mujoco.mj_id2name(model,mujoco.mjtObj.mjOBJ_ACTUATOR,aid);src=mujoco.mj_name2id(old_model,mujoco.mjtObj.mjOBJ_ACTUATOR,name)
        data.ctrl[aid]=old.ctrl[src]
    mujoco.mj_fwdPosition(model,data)
    return data


def integration_state(model,data):
    mask=mujoco.mjtState.mjSTATE_INTEGRATION
    state=np.empty(mujoco.mj_stateSize(model,mask));mujoco.mj_getState(model,data,state,mask)
    return state


def restore(model,state):
    data=mujoco.MjData(model);mujoco.mj_setState(model,data,state,mujoco.mjtState.mjSTATE_INTEGRATION)
    return data
