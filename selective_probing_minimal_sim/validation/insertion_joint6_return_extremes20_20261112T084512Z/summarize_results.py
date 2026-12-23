"""Summarize this completed 20-case validation from saved artifacts only."""
from pathlib import Path
import collections,csv,json,shlex,zipfile
import numpy as np

OUT=Path(__file__).resolve().parent
ROOT=OUT.parents[1]
REPLAY_KEYS=('time_s','qpos','qvel','ctrl','vertices','phase')

def readj(p):return json.loads(p.read_text())

def summarize(inp):
    sid=inp['sample_id'];p=OUT/'episodes/insertion'/sid
    assert all((p/n).is_file() for n in ('scene.xml','summary.json','trajectory.npz','action.json','configuration.json','calibration.json'))
    s=readj(p/'summary.json');a=readj(p/'action.json');c=readj(p/'configuration.json');cal=readj(p/'calibration.json')
    sample=readj(OUT/'rows'/f'{sid}.json')['sample']
    actual=dict(zip(sample['columns'],sample['values']))
    assert sample['sample_id']==sid and sample['task']==s['task']==a['task']=='insertion'
    for k,v in inp.items():
        if k!='sample_id':assert actual[k]==v,(sid,k,actual[k],v)
    for k in ('mass_kg','keff_N_mm','mu_table'):assert c['properties'][k]==inp[k],(sid,k)
    for k in ('grip_force_N','height_ratio','tilt_deg'):
        assert a['action'][k]==c['actions']['insertion'][k]==inp[k],(sid,k)
    assert cal['target_keff_N_mm']==inp['keff_N_mm'] and cal['profile']['mass_kg']==inp['mass_kg']
    archive=p/'trajectory.npz'
    with zipfile.ZipFile(archive) as z:bad=z.testzip()
    finite_keys=[]
    with np.load(archive,allow_pickle=False) as tr:
        assert all(k in tr.files for k in REPLAY_KEYS),(sid,tr.files)
        frames=len(tr['time_s']);assert frames>0
        for k in REPLAY_KEYS:assert len(tr[k])==frames,(sid,k)
        phase_array=tr['phase'];phases=list(dict.fromkeys(str(x) for x in phase_array))
        return_frames=int(np.count_nonzero(phase_array=='tilt_return'))
        for k in tr.files:
            value=tr[k]
            if np.issubdtype(value.dtype,np.number):
                assert np.isfinite(value).all(),(sid,k,'nonfinite')
                finite_keys.append(k)
        terminal_joint6=float(tr['qpos'][-1,5]);last_time=float(tr['time_s'][-1])
    assert bad is None,(sid,bad)
    ret=s.get('joint6_return',{})
    events=[json.loads(line) for line in (p/'events.jsonl').read_text().splitlines() if line]
    failures=[e for e in events if e.get('type') in ('physical_failure','physical_stop')]
    return_phase_entered=any(e.get('type')=='phase_enter' and e.get('phase')=='tilt_return' for e in events)
    reason=s.get('failure_reason') or next((e.get('reason') for e in failures),None)
    gates=[]
    for path in sorted(p.glob('path_*.json')):
        record=readj(path);gate=record.get('gate',{})
        if gate and not gate.get('pass',False):
            reasons=[]
            if gate.get('min_robot_table_distance_m',0)<0:reasons.append('predicted_robot_table_collision')
            if gate.get('first_self_collision'):reasons.append('predicted_robot_self_collision')
            if gate.get('max_ik_position_error_m',0)>=2e-5:reasons.append('planned_fk_position_tolerance')
            if gate.get('max_ik_rotation_error_rad',0)>=1e-5:reasons.append('planned_fk_rotation_tolerance')
            first=gate.get('first_fixture_collision') or {}
            policy=record.get('tool_fixture_precheck_policy')
            if gate.get('min_robot_fixture_distance_m',0)<0:
                if not policy:reasons.append('predicted_robot_fixture_collision')
                elif first.get('robot_geom') and not first['robot_geom'].startswith(('link7_','link8_')):
                    reasons.append('predicted_other_robot_fixture_collision')
            if not reasons:reasons.append('unresolved_blocking_component_in_saved_gate')
            gates.append(dict(file=path.name,gate=gate,blocking_reasons=reasons,
                              tool_fixture_precheck_policy=policy))
    r={**inp,'actual_calibrated_keff_N_mm':cal['keff_N_mm'],'status':s['status'],'J':s.get('J'),
       'score_valid':s.get('score_valid'),'evaluation_complete':s.get('evaluation_complete'),
       'joint6_return_status':ret.get('status','not_recorded'),'joint6_return_performed':ret.get('status')=='completed',
       'joint6_return_attempted':ret.get('status') in ('started','completed'),
       'tilt_return_phase_entered':return_phase_entered,'tilt_return_frame_count':return_frames,
       'tilt_return_execution_recorded':return_frames>0,
       'joint6_return_target_rad':ret.get('target_rad'),'joint6_return_actual_start_rad':ret.get('actual_start_rad'),
       'joint6_return_actual_end_rad':ret.get('actual_end_rad'),'terminal_saved_joint6_rad':terminal_joint6,
       'tilt_return_phase_present':'tilt_return' in phases,'recorded_phases':','.join(phases),
       'failure_reason':reason,'error_kind':s.get('error_kind'),'error':s.get('error'),
       'termination_phase':s.get('termination_phase'),'planned_path_gate_rejection_count':len(gates),
       'planned_path_gate_block_reasons':','.join(dict.fromkeys(reason for g in gates for reason in g['blocking_reasons'])),
       'numerically_valid':s.get('numerically_valid'),'trajectory_crc_ok':True,'trajectory_finite_numeric_arrays':True,
       'trajectory_frames':frames,'trajectory_last_time_s':last_time,'inputs_correspondence_verified':True,
       'scene_exists':True,'summary_exists':True,'trajectory_exists':True,'episode_path':str(p)}
    return r,dict(row=r,joint6_return=ret,planned_path_gate_rejections=gates,physical_events=failures,
                  finite_numeric_trajectory_keys=finite_keys,summary=s)

def main():
    progress=readj(OUT/'progress.json')
    assert progress['counts']['finished']==20 and progress['counts']['running']==0,progress
    with (OUT/'inputs.csv').open() as f:inputs=list(csv.DictReader(f))
    assert [r['sample_id'] for r in inputs]==[f'I{i:02d}' for i in range(1,21)]
    for r in inputs:
        for k in r:
            if k!='sample_id':r[k]=float(r[k])
    paths=[OUT/n for n in ('results_with_inputs.csv','results_with_inputs.json','final_summary.json')]
    assert not any(p.exists() for p in paths),'Never overwrite derived outputs'
    results=[summarize(r) for r in inputs];rows=[r for r,d in results]
    scores=[r['J'] for r in rows]
    python='/home/rllab/selective_probing_sim/.venv/bin/python'
    def command(indices):return shlex.join([python,'-B',str(ROOT/'minimal_scene/replay_episode.py'),
        *[str(OUT/'episodes/insertion'/f'I{i:02d}') for i in indices]])
    final=dict(planned=20,finished=20,status_counts=dict(collections.Counter(r['status'] for r in rows)),
       score_counts=dict(J_gt_0=sum(j is not None and j>0 for j in scores),J_equal_1=sum(j==1 for j in scores),
                         J_equal_0=sum(j==0 for j in scores),J_null=sum(j is None for j in scores)),
       joint6_return_status_counts=dict(collections.Counter(r['joint6_return_status'] for r in rows)),
       joint6_return_completed=[r['sample_id'] for r in rows if r['joint6_return_performed']],
       joint6_return_execution_recorded=[r['sample_id'] for r in rows if r['tilt_return_execution_recorded']],
       ik_error=[r['sample_id'] for r in rows if r['error_kind']=='ik'],
       numerical_invalid=[r['sample_id'] for r in rows if r['status']=='numerical_invalid'],
       planned_path_gate_rejected=[r['sample_id'] for r in rows if r['planned_path_gate_rejection_count']],
       all20_inputs_correspondence_verified=all(r['inputs_correspondence_verified'] for r in rows),
       all20_scene_summary_trajectory_present=True,all20_trajectory_crc_and_finite_numeric_arrays=True,
       viewer_commands=dict(all20=command(range(1,21)),negative_odd10=command(range(1,21,2)),
                            positive_even10=command(range(2,21,2)),single_I01=command([1])),
       notes=['This directory only; historical m15/p15 runs are not included.',
              'No simulations, integration, retries or source edits during summarization.',
              'J is preserved verbatim; null remains unscored and zero is not reinterpreted.',
              'Return performed means recorded joint6_return.status=completed. Started and not_reached are retained separately.',
              'Return started metadata can precede a failed path precheck; phase-enter event and saved tilt_return frame count separately establish recorded execution.',
              'Actual end is the recorded return summary value; terminal saved joint6 is separate and does not imply return completion.',
              'Planned gate rejection is recorded separately from IK/numerical errors. No contact/depth/pose analysis requested or performed.'])
    with paths[0].open('x',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
    with paths[1].open('x') as f:json.dump([d for r,d in results],f,indent=2,allow_nan=False)
    with paths[2].open('x') as f:json.dump(final,f,indent=2,allow_nan=False)
    print(json.dumps(final,indent=2))

if __name__=='__main__':main()
