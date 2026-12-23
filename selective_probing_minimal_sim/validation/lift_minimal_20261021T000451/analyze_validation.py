"""Analyze artifacts only. No physics stepping, no modification of raw records."""
import csv
import json
from pathlib import Path
import numpy as np
import mujoco

HERE=Path(__file__).resolve().parent
ROOT=HERE.parent.parent


def main():
    ledger=json.loads((HERE/'executions.json').read_text());assert len(ledger)<=8
    assert all(x['returncode']==0 for x in ledger)
    names=[x['label'] for x in ledger if x['label'].startswith('lift_')]
    baseline=mujoco.MjModel.from_xml_path(str(ROOT/'validation/grasp_cause_20261017T224441/runs/reference_full/scene.xml'))
    result={'scope':'engineering Lift, final assessment pending','execution_count':len(ledger),'lift':{},'model_invariants':{}}
    arrays={}
    for name in names:
        folder=HERE/name;s=json.loads((folder/'summary.json').read_text());assert s['status']=='completed';assert s['research_success'] is None and s['J_Lift'] is None
        with (folder/'metrics.csv').open() as f:rows=list(csv.DictReader(f))
        a=np.load(folder/'trajectory.npz');arrays[name]=a
        transitions=[json.loads(x) for x in (folder/'events.jsonl').read_text().splitlines()]
        phase_events=[x for x in transitions if x['type']=='phase_enter']
        phases=[x['phase'] for x in phase_events]
        assert phases[:6]==['initial','initial_settle','approach','close','grasp_settle','rise']
        assert phases[-1]=='done' and phases[-2] in ['hold','observe_failure']
        for i,event in enumerate(phase_events[:-1]):
            end=s['phase_end'][event['phase']]['time_state_s']
            assert abs(end-phase_events[i+1]['time_s'])<1e-10
        if s['target_in_rise_s'] is None:assert phases[-2]=='observe_failure'
        else:assert phases[-2]=='hold'
        start=phase_events[-2]['time_s'];end=phase_events[-1]['time_s']
        assert abs(end-start-4)<1e-8
        assert np.all(np.diff(a['time_s'])>=-1e-12)
        for key in ['qpos','qvel','ctrl','vertices','pad_pos','pad_R','object_fit_R','actuator_output']:assert np.isfinite(a[key]).all()
        assert not any(s['warning_counters'])
        assert max(int(x['inverted_tetrahedra']) for x in rows)==0
        m=mujoco.MjModel.from_xml_path(str(folder/'scene.xml'))
        invariant={}
        for attr in ['body_mass','body_inertia','body_gravcomp','geom_size','geom_friction','geom_solref','geom_solimp','geom_priority',
                     'flex_radius','flex_stiffness','flex_damping','dof_frictionloss','eq_solref','eq_solimp',
                     'actuator_gainprm','actuator_biasprm','actuator_forcerange','actuator_ctrlrange']:
            invariant[attr]=bool(np.array_equal(getattr(m,attr),getattr(baseline,attr)))
        assert all(invariant.values()),invariant
        for attr in ['integrator','solver','impratio','iterations','tolerance','noslip_iterations']:assert getattr(m.opt,attr)==getattr(baseline.opt,attr)
        result['model_invariants'][name]=invariant
        final=s['phase_end'][phases[-2]];rise=s['phase_end']['rise']
        terminal=[x for x in rows if x['phase']==phases[-2]]
        force_errors=[float(x['force_projection_error_N']) for x in rows if x['force_projection_error_N']]
        balance_errors=[float(x['momentum_error_N']) for x in rows if x['momentum_error_N']]
        assert max(force_errors)<1e-10
        assert s['max_applied_penetration_m']<float('inf')
        i=np.flatnonzero(a['phase']=='rise')[-1];j=np.flatnonzero(a['phase']==phases[-2])[-1]
        center=a['center'];pad=a['pad_pos'][:,[0,2]].mean(axis=1);R=a['wrist_R'];rel=a['relative_center']
        decomp={'center_change_mm':float((center[j,2]-center[i,2])*1000),'pad_translation_mm':float((pad[j,2]-pad[i,2])*1000),
            'rotation_lever_mm':float(((R[j]-R[i])@rel[i])[2]*1000),'relative_change_mm':float((R[j]@(rel[j]-rel[i]))[2]*1000)}
        assert abs(decomp['center_change_mm']-sum(decomp[k] for k in ['pad_translation_mm','rotation_lever_mm','relative_change_mm']))<1e-10
        result['lift'][name]={'dt_ms':m.opt.timestep*1000,'status':s['status'],'engineering_result':s['engineering_result'],
            'rise_end_bottom_mm':rise['object_bottom_m']*1000,'end_bottom_mm':final['object_bottom_m']*1000,
            'max_bottom_mm':s['maximum_bottom_m']*1000,'target_in_rise_s':s['target_in_rise_s'],'late_crossing_s':s['late_target_crossing_s'],
            'phase_order':phases,'observation_duration_s':end-start,'physical_steps':s['steps'],
            'bilateral_absence_intervals':s['bilateral_contact_absence_intervals'],'max_applied_penetration_mm':s['max_applied_penetration_m']*1000,
            'min_volume_ratio_observed':min(float(x['volume_ratio_min']) for x in rows),
            'maximum_force_projection_error_N':max(force_errors),'maximum_momentum_error_N':max(balance_errors),
            'end_pad_gap_mm':final['pad_gap_m']*1000,'end_command_gap_mm':final['command_gap_m']*1000,
            'end_coupling_error_mm':final['coupling_error_m']*1000,'end_support_z_N':final['support_z_N'],
            'end_capacity_upper_z_N':final['capacity_upper_z_N'],'weight_N':final['weight_N'],
            'end_tangent_speed_mm_s':final['tangent_speed_weighted_m_s']*1000,
            'decomposition':decomp,'wall_seconds_excluding_final_archive':s['wall_seconds']}
    reference=arrays['lift_dt05_a'];result['repeat_exact']={}
    for name in names:
        if name=='lift_dt025':continue
        equal={key:bool(np.array_equal(reference[key],arrays[name][key])) for key in ['time_s','phase','qpos','qvel','ctrl','vertices','actuator_output']}
        assert all(equal.values()),(name,equal)
        result['repeat_exact'][name]=equal
    coarse=result['lift']['lift_dt05_a'];fine=result['lift']['lift_dt025']
    result['dt_difference']={key:coarse[key]-fine[key] for key in ['rise_end_bottom_mm','end_bottom_mm','max_bottom_mm','max_applied_penetration_mm']}
    result['legacy_regression']={name:'passed original episode assertions in isolated source copy' for name in ['legacy_grasp','legacy_push']}
    result['classification_caveat']='target_not_reached is bounded-rise only; late observation crossings are separate. No research pass/fail, slip threshold or J_Lift assigned.'
    (HERE/'analysis.json').write_text(json.dumps(result,indent=2))
    print(json.dumps({'executions':len(ledger),'lift':{k:{key:v[key] for key in ['dt_ms','engineering_result','rise_end_bottom_mm','end_bottom_mm','max_bottom_mm','late_crossing_s']} for k,v in result['lift'].items()},'dt_difference':result['dt_difference'],'repeats_exact':True},indent=2))


if __name__=='__main__':main()
