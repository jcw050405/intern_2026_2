"""Compare replay-compatible Push compensation episodes without new simulation."""
import argparse
import csv
import json
import math
from pathlib import Path
import sys

import mujoco as mj
import numpy as np

RUN=Path(__file__).resolve().parents[1]
ROOT=RUN.parents[1]
PRIOR=ROOT/'validation/push_contact_dynamics_20261207/episodes'
BASE_CONFIG=ROOT/'validation/push_trajectory_correction_20261207'
FROZEN=ROOT/'data_collection/push_saltelli_final_20261206T111110Z/source_frozen/minimal_scene'
sys.path.append(str(FROZEN))
from push_observation import PushObserver
from trajectory_metrics import Measurements

SPEEDS=('005','010','020')
LEVELS=(0,3,6,9,12)
OUT=RUN/'analysis'
PHASES=('approach','push','release','post_release')


def json_at(p):
    return json.loads(p.read_text())


def write_csv(path,rows):
    with path.open('w',newline='') as f:
        writer=csv.DictWriter(f, list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def reconstruct_baseline(episode,rotation):
    model=mj.MjModel.from_xml_path(str(episode/'scene.xml'))
    state=mj.MjData(model)
    observer=PushObserver(model,state)
    measure=Measurements(model,rotation)
    rows=[]
    with np.load(episode/'contact_steps.npz',allow_pickle=False) as z:
        raw={k:z[k] for k in ('phase','qpos_end','qvel','state_end_s','target_pos','ctrl')}
    with np.load(episode/'final_state.npz',allow_pickle=False) as z:
        final_velocity=z['qvel']
    for i,phase in enumerate(raw['phase']):
        if phase not in PHASES:
            continue
        state.qpos[:]=raw['qpos_end'][i]
        velocity=raw['qvel'][i+1] if i+1<len(raw['phase']) else final_velocity
        state.qvel[:]=velocity
        state.time=float(raw['state_end_s'][i])
        mj.mj_fwdPosition(model,state)
        contacts=observer._contact_state(state)
        rows.append(measure.measure(model,state,contacts,float(state.time),str(phase),raw['target_pos'][i],raw['ctrl'][i],velocity))
    return rows


def read_csv(path):
    with path.open(newline='') as f:
        return [{k: (v if k=='phase' else float(v)) for k,v in row.items()} for row in csv.DictReader(f)]


def trajectory_stats(rows,prefix,contact):
    z=np.array([r[f'{prefix}_z_m']-contact[f'{prefix}_z_m'] for r in rows])*1000
    x=np.array([r[f'{prefix}_x_m']-contact[f'{prefix}_x_m'] for r in rows])*1000
    error=np.array([r[f'{prefix}_z_m']-r[f'target_{prefix}_z_m'] for r in rows])*1000
    slope=float(np.polyfit(x,z,1)[0]) if np.ptp(x)>1e-8 else None
    return dict(max_drop_mm=max(0.,float(-z.min())),max_rise_mm=max(0.,float(z.max())),
                max_abs_mm=float(np.abs(z).max()),rms_mm=float(np.sqrt(np.mean(z*z))),
                end_delta_mm=float(z[-1]),xz_slope_mm_per_mm=slope,
                xz_slope_deg=math.degrees(math.atan(slope)) if slope is not None else None,
                tracking_rms_mm=float(np.sqrt(np.mean(error*error))),
                tracking_max_abs_mm=float(np.abs(error).max()))


def summarize(episode,speed,rise):
    summary=json_at(episode/'summary.json')
    config=json_at(episode/'configuration.json')
    pose=json_at(episode/'push_horizontal_reference.json')
    rotation=np.asarray(pose['wrist_R_world'])
    events=[json.loads(line) for line in (episode/'events.jsonl').read_text().splitlines()]
    event=lambda kind:next((e for e in events if e['type']==kind),None)
    t0=event('first_contact')['time_s']
    data=reconstruct_baseline(episode,rotation) if rise==0 else read_csv(episode/'compensation_steps.csv')
    contact=min((r for r in data if r['phase']=='approach'),key=lambda r:abs(r['time_s']-t0))
    assert abs(contact['time_s']-t0)<1e-8
    during=[r for r in data if r['phase']=='push']
    after=[r for r in data if r['phase'] in ('release','post_release')]
    dx=np.array([r['target_link_x_m']-contact['target_link_x_m'] for r in during])
    dy=np.array([r['target_link_y_m']-contact['target_link_y_m'] for r in during])
    dz=np.array([r['target_link_z_m']-contact['target_link_z_m'] for r in during])
    speed_value=config['actions']['push']['speed_m_s']
    L=config['execution']['push_command_distance_m']
    np.testing.assert_allclose(dx,np.minimum(L,speed_value*np.array([r['time_s']-t0 for r in during])),atol=2e-11,rtol=0)
    np.testing.assert_allclose(dy,0.,atol=1e-12)
    np.testing.assert_allclose(dz,rise/1000.*dx/L,atol=1e-12)
    assert all(abs(r['target_pitch_deg'])<1e-10 for r in during+after)
    if after:
        np.testing.assert_allclose([r['target_link_z_m'] for r in after],during[-1]['target_link_z_m'],atol=1e-12)
    hits=[r['object_tool_contacts']>0 for r in during]
    gaps=[];run_len=0
    for hit in hits:
        run_len=0 if hit else run_len+1
        gaps.append(run_len)
    dt=config['execution']['timestep_s']
    error=summary.get('position_error_m')
    qpos=(1+math.exp(-2.5))/(1+math.exp(min(700.,(error*1000-5)/2))) if error is not None else None
    fallen=summary.get('fallen')
    with np.load(episode/'trajectory.npz') as a:
        end_center=a['center'][-1].tolist()
    base_center=summary.get('phase_end',{}).get('settle',{})
    baseline=[base_center.get('center_'+axis+'_m') for axis in 'xyz']
    final_shift=[x-y for x,y in zip(end_center,baseline)] if None not in baseline else None
    phases={'push':[contact,*during]}
    if after:
        phases['release_and_post_release']=after
        for phase in ('release','post_release'):
            part=[r for r in after if r['phase']==phase]
            if part:
                phases[phase]=part
    metrics={phase:{k:trajectory_stats(rows,k,contact) for k in ('link','tcp')} for phase,rows in phases.items()}
    for r in data:
        r['time_from_contact_s']=r['time_s']-t0
        for part in ('link','tcp'):
            r[f'{part}_horizontal_deviation_m']=r[f'{part}_z_m']-contact[f'{part}_z_m']
            r[f'{part}_x_from_contact_m']=r[f'{part}_x_m']-contact[f'{part}_x_m']
            r[f'{part}_z_tracking_error_m']=r[f'{part}_z_m']-r[f'target_{part}_z_m']
    write_csv(OUT/f'v{speed}_z{rise:02}_trajectory.csv',data)
    scored_shift=summary.get('actual_displacement_m')
    return dict(speed_m_s=speed_value,speed_id=speed,rise_mm=rise,episode=str(episode.relative_to(ROOT)),
                case_source='recorded baseline' if rise==0 else 'new pilot',status=summary['status'],
                phase=summary['termination_phase'],failure_reason=summary.get('failure_reason') or summary.get('error'),
                table_collision=event('robot_table_contact') is not None,
                numerical_failure=summary['status']=='numerical_invalid',J=summary['J'],Q_pos=qpos,
                fall_multiplier=None if fallen is None else int(not fallen),
                first_contact_s=t0,push_end_s=during[-1]['time_s'],
                last_evaluation_s=summary.get('score_observation_time_s'),
                command_x_progress_mm=dx[-1]*1000,achieved_command_z_rise_mm=dz[-1]*1000,
                mean_actual_link_vx_m_s=float(np.mean([r['link_vx_m_s'] for r in during])),
                min_pitch_deg=float(min(r['actual_pitch_deg'] for r in during)),
                max_pitch_deg=float(max(r['actual_pitch_deg'] for r in during)),target_pitch_deg=0.,
                push_tool_contact_fraction=float(np.mean(hits)),max_push_tool_gap_s=max(gaps)*dt,
                tool_contact_end_gap_s=gaps[-1]*dt,
                min_table_gap_mm=1000*min(r['table_clearance_m'] for r in data),
                min_table_gap_push_mm=1000*min(r['table_clearance_m'] for r in during),
                min_table_gap_release_mm=1000*min(r['table_clearance_m'] for r in after) if after else None,
                final_error_mm=None if error is None else 1000*error,
                scored_displacement_mm=None if scored_shift is None else [x*1000 for x in scored_shift],
                final_object_center_m=end_center,final_observed_displacement_m=final_shift,metrics=metrics)


def flat(row):
    scalar={k:v for k,v in row.items() if not isinstance(v,(dict,list))}
    for phase,parts in row['metrics'].items():
        for part,stats in parts.items():
            scalar.update({f'{phase}_{part}_{k}':v for k,v in stats.items()})
    return scalar


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--baseline-only',action='store_true')
    args=parser.parse_args()
    OUT.mkdir(exist_ok=True)
    runs=[]
    for speed in SPEEDS:
        case=f'grid_v{speed}_h075'
        existing=PRIOR/case
        old=BASE_CONFIG/'episodes'/case
        for key in ('configuration.json','scene.xml','calibration.json'):
            assert (existing/key).read_bytes()==(old/key).read_bytes(),key
        assert json_at(existing/'configuration.json')==json_at(BASE_CONFIG/'configs'/f'{case}.json')
        assert json_at(existing/'scene_config.json')['mu_grip']==.50
        levels=(0,) if args.baseline_only else LEVELS
        for rise in levels:
            ep=existing if not rise else RUN/'episodes'/f'{case}_z{rise:02}'
            row=summarize(ep,speed,rise)
            runs.append(row)
            print(speed,rise,row['status'],row['J'],round(row['metrics']['push']['link']['rms_mm'],3),
                  round(row['metrics']['push']['tcp']['rms_mm'],3),row['push_tool_contact_fraction'],flush=True)
    target='baseline' if args.baseline_only else 'results'
    (OUT/f'{target}.json').write_text(json.dumps(runs,indent=2,allow_nan=False))
    facts=[flat(r) for r in runs]
    fields=list(dict.fromkeys(k for row in facts for k in row))
    with (OUT/f'{target}.csv').open('w',newline='') as f:
        writer=csv.DictWriter(f,fields)
        writer.writeheader();writer.writerows(facts)


if __name__=='__main__':
    main()
