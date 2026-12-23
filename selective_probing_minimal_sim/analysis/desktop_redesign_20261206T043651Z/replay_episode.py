"""Display recorded qpos/vel/flex with no new physics. Close advances to next run."""
import argparse,json,time,subprocess,sys,threading
from pathlib import Path
from textwrap import wrap
import numpy as np
import mujoco
from mujoco import viewer
from viewer_lifecycle import finish_passive_viewer

MISSING = 'N/A (not recorded)'
# Audited frozen research_spec.py versions, in chronological order.
LIFT_MARGINS = {
    'ea361a15f251d8512afd5c47d15fdda76dafa4231311137b5909e3ecee9b447f': .10,
    '88bd465c406b2de91de7da4c1cc736e84eb6822acd55b3d6fca090578021d7e2': 0.,
}


def score_overlay(path, summary):
    def number(key, units='', scale=1.):
        value = summary.get(key)
        return MISSING if value is None else f'{value * scale:.6g}{units}'

    def flag(key):
        value = summary.get(key)
        return MISSING if value is None else ('yes' if value else 'no')

    score = 'null' if 'J' in summary and summary['J'] is None else number('J')
    rows = [('J', score), ('Status', summary.get('status', MISSING))]
    if summary['task'] == 'lift':
        compression = summary.get('max_compression_fraction')
        provenance_path = path / 'provenance.json'
        margin = None
        if provenance_path.is_file():
            sources = json.loads(provenance_path.read_text()).get('sources', {})
            margin = LIFT_MARGINS.get(sources.get('research_spec.py'))
        delta = (f'{max(0., compression - margin):.6g}'
                 if compression is not None and margin is not None else MISSING)
        rows.extend([
            ('R_hold', number('R_hold')), ('Q_shape', number('Q_shape')),
            ('Max compression (diagnostic)', number('max_compression_fraction', '%', 100.)),
            ('Score delta', delta), ('Hold start', number('hold_window_start_s', ' s')),
            ('Hold elapsed', number('hold_elapsed_s', ' s')),
        ])
    elif summary['task'] == 'push':
        rows.extend([
            ('Target XY error e', number('position_error_m', ' mm', 1000.)),
            ('Fallen', flag('fallen')), ('Release time', number('release_s', ' s')),
            ('Post-release window', number('post_release_s', ' s')),
            ('Recontact', flag('recontact')),
        ])
    rows.append(('Evaluation complete', flag('evaluation_complete')))
    for label, key in [('End phase', 'termination_phase'), ('Result', 'engineering_result'),
                       ('Failure', 'failure_reason'), ('Error', 'error')]:
        value = summary.get(key)
        if value:
            first, *rest = wrap(str(value), width=64)
            rows.append((label, first))
            rows.extend(('', part) for part in rest)
    return tuple('\n'.join(column) for column in zip(*rows))


def replay(path,seconds=0):
    path=Path(path).resolve();m=mujoco.MjModel.from_xml_path(str(path/'scene.xml'));d=mujoco.MjData(m)
    with np.load(path/'trajectory.npz',allow_pickle=False) as a:frames={k:a[k] for k in ['time_s','qpos','qvel','ctrl','vertices','phase']}
    summary=json.loads((path/'summary.json').read_text());paused=False;restart=False
    score_labels, score_values = score_overlay(path, summary)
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
    threads_before=set(threading.enumerate())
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
            v.set_texts([
                (None, None, f'RECORDED {summary["task"]}\n{score_labels}',
                 f'{frames["phase"][i]} / {d.time:.3f}s\n{score_values}'),
                (None, mujoco.mjtGridPos.mjGRID_BOTTOMLEFT,
                 'Space: pause | R: restart\nClose window: next run', None),
            ])
            v.sync();time.sleep(.005)
    finish_passive_viewer(v,threads_before)
    print(f'Checked rendered flex-coordinate error: {max_error}m; rendering thread joined',flush=True)

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('runs',nargs='+',type=Path);p.add_argument('--smoke-seconds',type=float,default=0)
    a=p.parse_args()
    if len(a.runs)==1:
        replay(a.runs[0],a.smoke_seconds)
    else:
        # MuJoCo passive viewers own native rendering threads/GL contexts.
        # Isolate their lifetime per run; closing one child advances the next.
        for path in a.runs:
            command=[sys.executable,'-B',str(Path(__file__).resolve()),str(path),'--smoke-seconds',str(a.smoke_seconds)]
            subprocess.run(command,check=True)
if __name__=='__main__':main()
