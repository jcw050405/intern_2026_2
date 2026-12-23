"""Display recorded qpos/vel/flex with no new physics. Close advances to next run."""
import argparse,json,time,subprocess,sys,threading
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "minimal_scene"))
import numpy as np
import mujoco
from mujoco import viewer
from replay_score_overlay import display_text,recorded_inputs,score_terms
from viewer_lifecycle import finish_passive_viewer

def presentation_score_terms(path,summary):
    if summary.get('J') is None:
        names={'lift':('R_hold','Q_shape'), 'push':('Q_pos','Fall multiplier'),
               'insertion':('Q_depth','Q_shape','Fully-out multiplier')}
        return tuple((name,None,4) for name in names[summary['task']])
    return score_terms(path,summary)


def presentation_text(summary,time_s,terms):
    def fmt(value):
        if value is None:return 'N/A (not evaluated)'
        number=float(value)
        return f'{number:.4e}' if 0<abs(number)<.0001 else f'{number:.6g}'
    j=summary.get('J')
    if j is None:
        state='invalid' if summary.get('status')=='numerical_invalid' else 'physical abort' if summary.get('status')=='physical_stop' else 'not evaluated'
        score=f'null ({state})'
    else:score=fmt(j)
    lines=[f'TASK: {summary["task"].upper()}',f'Time: {time_s:.3f} s',f'J: {score}']
    lines.extend(f'{name}: {fmt(value)}' for name,value,_ in terms)
    return '\n'.join(lines)

def replay(path,seconds=0,start_time=None):
    path=Path(path).resolve();m=mujoco.MjModel.from_xml_path(str(path/'scene.xml'));d=mujoco.MjData(m)
    with np.load(path/'trajectory.npz',allow_pickle=False) as a:
        frames={k:a[k] for k in ['time_s','qpos','qvel','ctrl','vertices']}
    summary=json.loads((path/'summary.json').read_text());paused=False;restart=False
    step_frame=0
    def key(k):
        nonlocal paused,restart,step_frame
        if k==32:paused=not paused
        if k==82:restart=True
        if k in (91,93,262,263):
            paused=True
            step_frame+=1 if k in (93,262) else -1
    print(f'Recorded replay: {path}; status={summary["status"]}; J={summary.get("J")}. No physics rerun.',flush=True)
    max_error=0.
    def restore(i):
        nonlocal max_error
        d.time=float(frames['time_s'][i]);d.qpos[:]=frames['qpos'][i];d.qvel[:]=frames['qvel'][i];d.ctrl[:]=frames['ctrl'][i]
        mujoco.mj_kinematics(m,d);mujoco.mj_comPos(m,d);mujoco.mj_flex(m,d)
        error=float(np.abs(d.flexvert_xpos-frames['vertices'][i]).max());max_error=max(max_error,error)
        if error>1e-12:raise ValueError(f'Flex replay mismatch {error} m')
    restore(0)
    terms=presentation_score_terms(path,summary)
    inputs=((),())
    threads_before=set(threading.enumerate())
    displayed=-1
    rendered=0
    with viewer.launch_passive(m,d,key_callback=key,show_left_ui=False,show_right_ui=False) as v:
        v.opt.flags[mujoco.mjtVisFlag.mjVIS_CONTACTPOINT]=False
        v.opt.flags[mujoco.mjtVisFlag.mjVIS_CONTACTFORCE]=False
        v.cam.lookat[:]=[.49,0,.39];v.cam.distance=.65;v.cam.azimuth=135;v.cam.elevation=-25
        start=previous=time.monotonic();cursor=float(frames['time_s'][0])
        if start_time is not None:cursor=float(np.clip(start_time,frames['time_s'][0],frames['time_s'][-1]))
        while v.is_running():
            now=time.monotonic()
            if seconds and now-start>=seconds:break
            if not paused:cursor+=now-previous
            previous=now
            if restart or cursor>frames['time_s'][-1]+1:cursor=float(frames['time_s'][0]);restart=False
            i=min(len(frames['time_s'])-1,max(0,int(np.searchsorted(frames['time_s'],cursor,side='right')-1)))
            if step_frame:
                i=min(len(frames['time_s'])-1,max(0,i+step_frame))
                cursor=float(frames['time_s'][i]);step_frame=0
            if i!=displayed:
                with v.lock():restore(i)
                displayed=i
                text=presentation_text(summary,d.time,terms)
                v.set_texts((None,None,text,''))
            v.sync();rendered+=1;time.sleep(.005)
        if seconds and rendered:
            print(f'Replay sync loop: {rendered/(time.monotonic()-start):.2f} updates/s',flush=True)
    finish_passive_viewer(v,threads_before)
    print(f'Checked rendered flex-coordinate error: {max_error}m; rendering thread joined',flush=True)

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('runs',nargs='+',type=Path);p.add_argument('--smoke-seconds',type=float,default=0)
    p.add_argument('--start-time',type=float,help='start replay at an episode time in seconds')
    a=p.parse_args()
    if len(a.runs)==1:
        replay(a.runs[0],a.smoke_seconds,a.start_time)
    else:
        # MuJoCo passive viewers own native rendering threads/GL contexts.
        # Isolate their lifetime per run; closing one child advances the next.
        for path in a.runs:
            command=[sys.executable,'-B',str(Path(__file__).resolve()),str(path),'--smoke-seconds',str(a.smoke_seconds)]
            if a.start_time is not None:command.extend(['--start-time',str(a.start_time)])
            subprocess.run(command,check=True)
if __name__=='__main__':main()
