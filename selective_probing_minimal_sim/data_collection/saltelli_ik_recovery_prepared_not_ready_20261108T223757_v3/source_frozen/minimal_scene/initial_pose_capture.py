"""Inspect/capture actual PiPER qpos without stepping physics or running a Task."""
import argparse
import hashlib
import json
from pathlib import Path
import queue
import threading
import time
import mujoco
import numpy as np
from build_piper_scene import DEFAULT_ROBOT


def load_state(scene,keyframe=None,opening=None):
    m=mujoco.MjModel.from_xml_path(str(Path(scene).resolve()));d=mujoco.MjData(m)
    if keyframe:
        key=mujoco.mj_name2id(m,mujoco.mjtObj.mjOBJ_KEY,keyframe)
        if key<0:raise ValueError('Unknown keyframe: '+keyframe)
        mujoco.mj_resetDataKeyframe(m,d,key)
    else:mujoco.mj_resetData(m,d)  # The model's real qpos0, not an inferred ctrl value.
    if opening is not None:
        if not 0<=opening<=.035:raise ValueError('Finger opening must be 0–0.035 m')
        for name,value in [('joint7',opening),('joint8',-opening)]:
            j=mujoco.mj_name2id(m,mujoco.mjtObj.mjOBJ_JOINT,name)
            if j<0:raise ValueError('Missing PiPER finger joint')
            d.qpos[m.jnt_qposadr[j]]=value
        g=mujoco.mj_name2id(m,mujoco.mjtObj.mjOBJ_ACTUATOR,'gripper')
        if g>=0:d.ctrl[g]=opening
    mujoco.mj_fwdPosition(m,d)
    return m,d


def pose_record(scene,m,d,initialization):
    mujoco.mj_fwdPosition(m,d)
    joints=[mujoco.mj_name2id(m,mujoco.mjtObj.mjOBJ_JOINT,f'joint{i}') for i in range(1,9)]
    if min(joints)<0:raise ValueError('Scene does not contain PiPER joint1–joint8')
    values=[float(d.qpos[m.jnt_qposadr[j]]) for j in joints]
    wrist=mujoco.mj_name2id(m,mujoco.mjtObj.mjOBJ_BODY,'link6')
    jp=np.zeros((3,m.nv));jr=jp.copy();mujoco.mj_jacBody(m,d,jp,jr,wrist)
    columns=[int(m.jnt_dofadr[j]) for j in joints[:6]]
    sv=np.linalg.svd(np.vstack([jp[:,columns],jr[:,columns]]),compute_uv=False)
    return dict(scene=str(Path(scene).resolve()),scene_sha256=hashlib.sha256(Path(scene).read_bytes()).hexdigest(),
                initialization=initialization,mujoco=mujoco.__version__,qpos=d.qpos.tolist(),ctrl=d.ctrl.tolist(),
                arm_qpos_rad=values[:6],finger_qpos_m=values[6:],
                wrist_position_world_m=d.xpos[wrist].tolist(),wrist_R_world=d.xmat[wrist].reshape(3,3).tolist(),
                jacobian_singular_values=sv.tolist(),
                jacobian_condition=float(sv[0]/sv[-1]) if sv[-1]>0 else None,
                task_initial_pose_approved=False,physics_steps=0)


def save_pose(output,scene,m,d,initialization):
    result=pose_record(scene,m,d,initialization)
    output=Path(output);output.parent.mkdir(parents=True,exist_ok=True)
    with output.open('x') as f:json.dump(result,f,indent=2,allow_nan=False)
    return result


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--scene',type=Path,default=DEFAULT_ROBOT/'scene.xml')
    p.add_argument('--keyframe',help='Omit to inspect raw model qpos0, as the default Viewer does')
    p.add_argument('--opening',type=float,help='Optional explicit finger opening; does not change arm qpos')
    p.add_argument('--output',type=Path)
    p.add_argument('--inspect-only',action='store_true')
    a=p.parse_args();m,d=load_state(a.scene,a.keyframe,a.opening)
    initialization='keyframe:'+a.keyframe if a.keyframe else 'model_default_qpos0_no_keyframe'
    print(json.dumps(pose_record(a.scene,m,d,initialization),indent=2),flush=True)
    if a.inspect_only:return
    if not a.output:p.error('--output is required for manual capture')
    if a.output.exists():raise FileExistsError('Refuse to overwrite '+str(a.output))
    from mujoco import viewer
    from viewer_lifecycle import finish_passive_viewer
    keys=queue.SimpleQueue();selected=0;initial=d.qpos.copy();ctrl=d.ctrl.copy();saved=False
    print('No physics. 1–6: select joint; Up/Down: ±1 deg; Right/Left: ±0.1 deg; '
          'R: restore initial pose; S: save actual qpos/ctrl and close. Mouse: camera.',flush=True)
    threads=set(threading.enumerate());v=viewer.launch_passive(m,d,key_callback=keys.put,show_left_ui=False,show_right_ui=False)
    try:
        v.cam.lookat[:]=[.10,0,.20];v.cam.distance=.75;v.cam.azimuth=135;v.cam.elevation=-20
        while v.is_running() and not saved:
            with v.lock():
                while not keys.empty():
                    key=keys.get()
                    if 49<=key<=54:selected=key-49
                    elif key==82:d.qpos[:]=initial;d.ctrl[:]=ctrl
                    elif key in [262,263,264,265]:
                        joint=mujoco.mj_name2id(m,mujoco.mjtObj.mjOBJ_JOINT,f'joint{selected+1}')
                        index=int(m.jnt_qposadr[joint]);step=np.deg2rad(1. if key in [264,265] else .1)
                        value=d.qpos[index]+step*(1 if key in [262,265] else -1)
                        if m.jnt_limited[joint]:value=np.clip(value,*m.jnt_range[joint])
                        d.qpos[index]=value
                        for actuator in range(m.nu):
                            if m.actuator_trnid[actuator,0]==joint:d.ctrl[actuator]=value
                    elif key==83:
                        save_pose(a.output,a.scene,m,d,initialization);saved=True
                        print('Saved actual pose:',a.output.resolve(),flush=True)
                d.qvel[:]=0;mujoco.mj_fwdPosition(m,d)
                values=[d.qpos[m.jnt_qposadr[mujoco.mj_name2id(m,mujoco.mjtObj.mjOBJ_JOINT,f'joint{i}')]] for i in range(1,7)]
                v.set_texts((None,None,'POSE CAPTURE — NO PHYSICS\nactual qpos(rad): '+np.array2string(np.asarray(values),precision=5),
                             f'Joint {selected+1} | 1–6 select | arrows adjust\nR reset | S save and close'))
            v.sync();time.sleep(.02)
    finally:finish_passive_viewer(v,threads)


if __name__=='__main__':main()
