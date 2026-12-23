"""Read completed archives only; no stepping, retries, or source/result rewrites."""
from pathlib import Path
import collections,csv,gzip,json,math,shlex,zipfile
import mujoco
import numpy as np

OUT=Path(__file__).resolve().parent
ROOT=OUT.parents[1]
CARRY={'lift','transport','tilt','align','insert'}

def readj(path):
    return json.loads(path.read_text())

def number(row,key):
    value=row.get(key)
    return float(value) if value not in ('',None) else None

def summarize(inp):
    sid=inp['sample_id'];p=OUT/'episodes/insertion'/sid;s=readj(p/'summary.json')
    with (p/'metrics.csv').open() as f:metrics=list(csv.DictReader(f))
    events=[json.loads(line) for line in (p/'events.jsonl').read_text().splitlines() if line]
    release=next((e['time_s'] for e in events if e.get('type')=='phase_enter' and e.get('phase')=='release'),math.inf)
    carrying=[r for r in metrics if r['phase'] in CARRY and number(r,'time_state_s')<release]
    losses=[r for r in carrying if min(number(r,'finger7_contacts_current'),number(r,'finger8_contacts_current'))<=0]
    failures=[e for e in events if e.get('type') in ('physical_failure','physical_stop')]
    reason=s.get('failure_reason') or next((e.get('reason') for e in failures),None)
    established=bool(s.get('force_settled'))
    if reason and reason.startswith('bilateral_contact_lost_'):grip='lost_before_intentional_release'
    elif losses:grip='sampled_bilateral_absence_before_intentional_release'
    elif established and carrying:grip='maintained_during_recorded_carry_until_release_or_stop'
    elif reason in ('bilateral_force_not_established','grip_force_target_not_settled'):grip='not_established_or_not_settled'
    else:grip='unknown_no_established_carry_record'
    rotations=[r for r in metrics if number(r,'object_rotation_from_initial_rad') is not None]
    maximum=max(rotations,key=lambda r:number(r,'object_rotation_from_initial_rad')) if rotations else {}
    if s.get('evaluation_complete') and 'evaluated_left_depth_m' in s:
        depth_source='summary_evaluation_after_confirmed_release';left=s['evaluated_left_depth_m'];right=s['evaluated_right_depth_m'];depth=s['evaluated_depth_m']
    else:
        depth_source='terminal_recorded_metrics_unevaluated';last=metrics[-1] if metrics else {}
        left=number(last,'left_depth_m');right=number(last,'right_depth_m');depth=number(last,'effective_depth_m')
    model=mujoco.MjModel.from_xml_path(str(p/'scene.xml')) # Compile saved scene; never integrate.
    def geom_kind(gid):
        body=int(model.geom_bodyid[gid]);original=mujoco.mj_id2name(model,mujoco.mjtObj.mjOBJ_BODY,body)
        while body:
            name=mujoco.mj_id2name(model,mujoco.mjtObj.mjOBJ_BODY,body)
            if name in ('link7','link8'):return 'gripper',original
            if name=='base_link':return 'arm',original
            body=int(model.body_parentid[body])
        return 'other',original
    contact_counts=collections.Counter();contacts_by_geom=collections.Counter();first_contacts={}
    with gzip.open(p/'contacts.jsonl.gz','rt') as f:
        for line in f:
            c=json.loads(line)
            if c.get('group')!='robot_fixture':continue
            gid=c['robot_geom_id'];name=mujoco.mj_id2name(model,mujoco.mjtObj.mjOBJ_GEOM,gid) or f'geom_{gid}'
            kind,body=geom_kind(gid)
            # Logged candidates at positive distance or zero normal load are retained separately.
            actual=c.get('dist_m',1)<=0
            contact_counts[kind+'_logged_records']+=1
            if actual:
                contact_counts[kind+'_penetrating_records']+=1;contacts_by_geom[name]+=1
                if c.get('local_force_N',[0])[0]>0:contact_counts[kind+'_penetrating_loaded_records']+=1
                first_contacts.setdefault(kind,dict(geom=name,body=body,fixture=c['geom'],phase=c['phase'],time_force_s=c['time_force_s'],dist_m=c['dist_m']))
    gates=[]
    for path in sorted(p.glob('path_*.json')):
        gate=readj(path).get('gate',{})
        if gate and not gate.get('pass',False):gates.append(dict(file=path.name,gate=gate))
    archive=p/'trajectory.npz'
    with zipfile.ZipFile(archive) as z:bad=z.testzip()
    with np.load(archive,allow_pickle=False) as a:
        times=a['time_s'];frames=len(times);last_time=float(times[-1])
        tilt_indices=np.flatnonzero(a['phase']=='tilt')
        if len(tilt_indices):
            ti=int(tilt_indices[-1]);rotation=a['object_fit_R'][ti]
            lateral_lean=math.degrees(math.atan2(-float(rotation[1,2]),float(rotation[2,2])))
            tilt_time=float(times[ti])
        else:lateral_lean=tilt_time=None
        last_vertices=a['vertices'][-1].copy()
    max_current_fixture=max((number(r,'robot_fixture_contacts') or 0 for r in metrics),default=0)
    final_current_contacts=[];flex_error=None
    if max_current_fixture:
        data=mujoco.MjData(model)
        with np.load(p/'final_state.npz',allow_pickle=False) as a:
            mujoco.mj_setState(model,data,a['integration'],mujoco.mjtState.mjSTATE_INTEGRATION)
        mujoco.mj_fwdPosition(model,data) # Static contact reconstruction, NO integration or force solve.
        flex_error=float(np.max(np.abs(data.flexvert_xpos-last_vertices)))
        assert flex_error<1e-12,(sid,flex_error)
        fixture_ids={mujoco.mj_name2id(model,mujoco.mjtObj.mjOBJ_GEOM,n) for n in ('insertion_wall_left','insertion_wall_right','insertion_floor')}
        for c in data.contact:
            if c.dist>0 or c.exclude or np.any(c.flex>=0):continue
            fixture_sides=[i for i,gid in enumerate(c.geom) if int(gid) in fixture_ids]
            if not fixture_sides:continue
            gid=int(c.geom[1-fixture_sides[0]]);kind,body=geom_kind(gid)
            if kind=='other':continue
            final_current_contacts.append(dict(kind=kind,body=body,geom=mujoco.mj_id2name(model,mujoco.mjtObj.mjOBJ_GEOM,gid),
                fixture=mujoco.mj_id2name(model,mujoco.mjtObj.mjOBJ_GEOM,int(c.geom[fixture_sides[0]])),dist_m=float(c.dist),time_state_s=float(data.time)))
    gripper_seen=contact_counts['gripper_penetrating_records']>0 or any(c['kind']=='gripper' for c in final_current_contacts)
    arm_seen=contact_counts['arm_penetrating_records']>0 or any(c['kind']=='arm' for c in final_current_contacts)
    mapping_unknown=bool(max_current_fixture and not final_current_contacts)
    baseline=next((r for r in reversed(metrics) if r['phase']=='grasp_settle'),None)
    displacements=[]
    if baseline:
        for r in carrying:
            displacements.append(math.sqrt(sum((number(r,'relative_'+axis+'_m')-number(baseline,'relative_'+axis+'_m'))**2 for axis in 'xyz')))
    cal=readj(p/'calibration.json')
    row={**inp,'actual_calibrated_keff_N_mm':cal['keff_N_mm'],'status':s['status'],'J':s.get('J'),
        'failure_reason':reason,'error_kind':s.get('error_kind'),'error':s.get('error'),'termination_phase':s.get('termination_phase'),
        'evaluation_complete':s.get('evaluation_complete'),'score_valid':s.get('score_valid'),'numerically_valid':s.get('numerically_valid'),
        'fully_out':s.get('fully_out'),'Q_depth':s.get('Q_depth'),'Q_shape':s.get('Q_shape'),
        'grip_pre_intentional_release':grip,'grip_force_settled':established,'grasp_force_sum_N':s.get('grasp_force_sum_N'),
        'recorded_carry_samples':len(carrying),'sampled_bilateral_absence_count_pre_release':len(losses),
        'first_sampled_bilateral_absence_phase':losses[0]['phase'] if losses else None,
        'intentional_release_start_s':None if math.isinf(release) else release,
        'max_sampled_relative_displacement_from_grasp_settle_mm':1000*max(displacements) if displacements else None,
        'depth_source':depth_source,'left_depth_mm':None if left is None else left*1000,
        'right_depth_mm':None if right is None else right*1000,'effective_depth_mm':None if depth is None else depth*1000,
        'max_sampled_object_rotation_deg':math.degrees(number(maximum,'object_rotation_from_initial_rad')) if maximum else None,
        'max_rotation_phase':maximum.get('phase'),'max_rotation_time_s':number(maximum,'time_state_s'),
        'tilt_phase_recorded':bool(len(tilt_indices)),'last_tilt_signed_lateral_lean_deg':lateral_lean,
        'last_tilt_frame_time_s':tilt_time,
        'gripper_slot_actual_contact_records':contact_counts['gripper_penetrating_records'],
        'arm_slot_actual_contact_records':contact_counts['arm_penetrating_records'],
        'gripper_slot_actual_loaded_contact_records':contact_counts['gripper_penetrating_loaded_records'],
        'arm_slot_actual_loaded_contact_records':contact_counts['arm_penetrating_loaded_records'],
        'max_current_robot_fixture_contact_count':max_current_fixture,
        'final_current_gripper_fixture_contacts':sum(c['kind']=='gripper' for c in final_current_contacts),
        'final_current_arm_fixture_contacts':sum(c['kind']=='arm' for c in final_current_contacts),
        'actual_gripper_slot_interference':'yes' if gripper_seen else 'unknown_robot_slot_contact_unmapped' if mapping_unknown else 'no_recorded_evidence',
        'actual_arm_slot_interference':'yes' if arm_seen else 'unknown_robot_slot_contact_unmapped' if mapping_unknown else 'no_recorded_evidence',
        'final_static_reconstruction_flex_error_m':flex_error,
        'robot_slot_logged_contact_records':sum(v for k,v in contact_counts.items() if k.endswith('_logged_records')),
        'planned_path_gate_rejection_count':len(gates),'max_applied_penetration_mm':1000*s.get('max_applied_penetration_m',0),
        'min_observed_volume_ratio':s.get('min_observed_volume_ratio'),'warning_total':sum(s.get('warning_counters',[])),
        'trajectory_exists':True,'trajectory_crc_ok':bad is None,'trajectory_frames':frames,'trajectory_last_time_s':last_time,
        'episode_path':str(p)}
    details=dict(row=row,first_actual_fixture_contacts=first_contacts,actual_fixture_contacts_by_robot_geom=dict(contacts_by_geom),
        robot_fixture_contact_counts=dict(contact_counts),final_current_fixture_contacts_static_reconstruction=final_current_contacts,
        planned_path_gate_rejections=gates,physical_events=failures,
        sampled_bilateral_absence_times_s=[number(r,'time_state_s') for r in losses],summary=s)
    return row,details

def main():
    progress=readj(OUT/'progress.json')
    assert progress['counts']['finished']==20 and progress['counts']['running']==0,progress
    with (OUT/'inputs.csv').open() as f:inputs=list(csv.DictReader(f))
    assert len(inputs)==20
    for r in inputs:
        for k in r:
            if k!='sample_id':r[k]=float(r[k])
    outputs=[OUT/name for name in ('results_with_inputs.csv','results_with_inputs.json','final_summary.json')]
    assert not any(p.exists() for p in outputs),'Never overwrite derived results'
    results=[summarize(r) for r in inputs];rows=[r for r,d in results]
    groups={
        'ik_execution_error':[r['sample_id'] for r in rows if r['error_kind']=='ik'],
        'numerical_invalid':[r['sample_id'] for r in rows if r['status']=='numerical_invalid'],
        'safety_geometry_or_environment_stop':[r['sample_id'] for r in rows if r['status']=='geometry_blocked' or r['failure_reason']=='robot_environment_contact'],
        'grip_loss_before_intentional_release':[r['sample_id'] for r in rows if 'lost_' in r['grip_pre_intentional_release'] or r['sampled_bilateral_absence_count_pre_release']],
        'grip_not_established_or_settled':[r['sample_id'] for r in rows if r['grip_pre_intentional_release']=='not_established_or_not_settled'],
        'robot_slot_actual_contact':[r['sample_id'] for r in rows if r['max_current_robot_fixture_contact_count'] or r['gripper_slot_actual_contact_records'] or r['arm_slot_actual_contact_records']],
        'gripper_slot_actual_contact':[r['sample_id'] for r in rows if r['actual_gripper_slot_interference']=='yes'],
        'arm_slot_actual_contact':[r['sample_id'] for r in rows if r['actual_arm_slot_interference']=='yes'],
        'planned_path_gate_rejection':[r['sample_id'] for r in rows if r['planned_path_gate_rejection_count']],
        'valid_score':[r['sample_id'] for r in rows if r['score_valid']],
        'J_equal_1':[r['sample_id'] for r in rows if r['J']==1],
    }
    python='/home/rllab/selective_probing_sim/.venv/bin/python'
    commands=[shlex.join([python,'-B',str(ROOT/'minimal_scene/replay_episode.py'),
        *[str(OUT/'episodes/insertion'/f'I{case:02d}_{suffix}') for case in range(1,11)]]) for suffix in ('m15','p15')]
    summary=dict(planned=20,finished=20,status_counts=dict(collections.Counter(r['status'] for r in rows)),
        groups_can_overlap=True,groups=groups,group_counts={k:len(v) for k,v in groups.items()},
        all_20_trajectory_crc_ok=all(r['trajectory_crc_ok'] for r in rows),viewer_commands=commands,
        notes=['No new simulations or integration performed. Saved scenes compiled for geom IDs; where current contacts exist, final integration state restored and mj_fwdPosition called for static contact reconstruction, with saved flex vertex match verified.',
        'Object rotation maxima and relative displacement maxima are sampled metrics, not continuous-time maxima.',
        'Signed lateral lean at the last saved tilt frame is atan2(-object_fit_R[1,2],object_fit_R[2,2]) in degrees; positive means top toward -y; null means no tilt frame.',
        'Grip assessment excludes intentional release and subsequent observation. Unknown means no established carry evidence.',
        'Depth source distinguishes evaluated post-release depths from terminal unevaluated metrics.',
        'Positive endpoint depths alone do not prove aperture entry: the recorded fully_out flag is retained and can force J=0.',
        'Actual fixture contacts require recorded dist<=0; loaded counts additionally require positive applied normal force. Counts are logged records, not unique events.',
        'Force contacts are t-dt; current robot_fixture metrics are t. Final static current-contact mapping prevents missing a collision first detected at stop time. Historical current contacts without a recoverable mapped contact remain unknown for gripper versus arm.',
        'Planned collision-gate rejections are separate from actual robot fixture contacts.',
        'J is preserved verbatim. Rotation, relative movement and grip loss are observations, not a causal attribution or success override.'],
        J1_observations=[{k:r[k] for k in ('sample_id','J','max_sampled_object_rotation_deg','max_rotation_phase','max_sampled_relative_displacement_from_grasp_settle_mm','grip_pre_intentional_release','left_depth_mm','right_depth_mm')} for r in rows if r['J']==1])
    with outputs[0].open('x',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
    with outputs[1].open('x') as f:json.dump([d for r,d in results],f,indent=2,allow_nan=False)
    with outputs[2].open('x') as f:json.dump(summary,f,indent=2,allow_nan=False)
    print(json.dumps(summary,indent=2))

if __name__=='__main__':main()
