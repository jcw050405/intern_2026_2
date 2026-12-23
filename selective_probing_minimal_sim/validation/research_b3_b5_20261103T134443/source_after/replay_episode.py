"""Display recorded qpos/vel/flex with no new physics. Close advances to next run."""
import argparse,json,time
from pathlib import Path
import numpy as np
import mujoco
from mujoco import viewer

def replay(path,seconds=0):
    path=Path(path).resolve();m=mujoco.MjModel.from_xml_path(str(path/'scene.xml'));d=mujoco.MjData(m)
    with np.load(path/'trajectory.npz',allow_pickle=False) as a:frames={k:a[k] for k in ['time_s','qpos','qvel','ctrl','vertices','phase']}
    summary=json.loads((path/'summary.json').read_text());paused=False;restart=False
    def key(k):
        nonlocal paused,restart
        if k==32:paused=not paused
        if k==82:restart=True
    print(f'Recorded replay: {path}; status={summary["status"]}; J={summary.get("J")}. No physics rerun.',flush=True)
    max_error=0.
    def restore(i):
        nonlocal max_error
        d.time=float(frames['time_s'][i]);d.qpos[:]=frames['qpos'][i];d.qvel[:]=frames['qvel'][i];d.ctrl[:]=frames['ctrl'][i]
        mujoco.mj_kinematics(m,d);mujoco.mj_comPos(m,d);mujoco.mj_flex(m,d)
        error=float(np.abs(d.flexvert_xpos-frames['vertices'][i]).max());max_error=max(max_error,error)
        if error>1e-12:raise ValueError(f'Flex replay mismatch {error} m')
    restore(0)
    with viewer.launch_passive(m,d,key_callback=key,show_left_ui=False,show_right_ui=False) as v:
        v.cam.lookat[:]=[.49,0,.39];v.cam.distance=.65;v.cam.azimuth=135;v.cam.elevation=-25
        start=previous=time.monotonic();cursor=float(frames['time_s'][0])
        while v.is_running():
            now=time.monotonic()
            if seconds and now-start>=seconds:break
            if not paused:cursor+=now-previous
            previous=now
            if restart or cursor>frames['time_s'][-1]+1:cursor=float(frames['time_s'][0]);restart=False
            i=min(len(frames['time_s'])-1,max(0,int(np.searchsorted(frames['time_s'],cursor,side='right')-1)))
            with v.lock():restore(i)
            v.set_texts((None,None,f'RECORDED {summary["task"]}: {frames["phase"][i]} / {d.time:.3f}s\nstatus={summary["status"]}, J={summary.get("J")}\nReplay is not proof of valid physics', 'Space: pause | R: restart\nClose window: next run'))
            v.sync();time.sleep(.005)
    print(f'Checked rendered flex-coordinate error: {max_error}m',flush=True)

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('runs',nargs='+',type=Path);p.add_argument('--smoke-seconds',type=float,default=0)
    a=p.parse_args()
    for path in a.runs:replay(path,a.smoke_seconds)
if __name__=='__main__':main()
