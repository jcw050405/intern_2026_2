"""Analyze saved CPU diagnostics only; does not integrate any simulation."""
import csv
import hashlib
import json
from pathlib import Path
import numpy as np

HERE = Path(__file__).resolve().parent


def main():
    reports = {p.parent.name: json.loads(p.read_text()) for p in (HERE/'runs').glob('*/report.json')}
    def trajectory(name):
        return np.load(HERE/'runs'/name/'trajectory.npz')
    def rows(name):
        with (HERE/'runs'/name/'diagnostics.csv').open() as f:
            return list(csv.DictReader(f))
    result = {'scope': 'measured development conditions only; no final research validity claim',
              'runs': {}, 'before_after': {}}
    for name, report in sorted(reports.items()):
        if report['status'] != 'completed':
            result['runs'][name] = {'status': report['status'], 'error': report.get('error')}
            continue
        table = rows(name)
        r = {'status': report['status'], 'steps': report['steps'], 'wall_instrumented_s': report['wall_s'],
             'dt_ms': report['model']['dt']*1000,
             'maximum_applied_penetration_mm': report['applied_global_max_penetration_m']*1000,
             'min_node_bottom_mm': report['diagnostic_extrema']['node_bottom_m']['min']*1000,
             'min_collision_envelope_mm': report['diagnostic_extrema']['collision_bottom_m']['min']*1000,
             'min_volume_ratio': report['diagnostic_extrema']['volume_ratio_min']['min'],
             'max_inverted_tetrahedra': report['diagnostic_extrema']['inverted_tetrahedra']['max'],
             'max_warnings': report['diagnostic_extrema']['warning_total']['max'],
             'max_solver_iterations': report['diagnostic_extrema']['solver_iterations']['max'],
             'phase_bottom_mm': {ph: v['node_bottom_m']*1000 for ph,v in report['phase_end'].items()},
             'maximum_applied_penetration_by_pair_sampled_mm': {},
             'all_saved_states_finite': all(np.isfinite(trajectory(name)[k]).all() for k in ['qpos','qvel','ctrl','vertices'])}
        for group in ['table','finger7','finger8','other']:
            r['maximum_applied_penetration_by_pair_sampled_mm'][group] = max(float(v[group+'_penetration_m']) for v in table)*1000
        result['runs'][name] = r
    for task in ['compression','grasp','push']:
        base = trajectory(task+'_dt1'); final = trajectory(task+'_final')
        same_shape = base['qpos'].shape == final['qpos'].shape
        compare = {'same_saved_shape': same_shape,
                   'exact_equal': {k: bool(same_shape and np.array_equal(base[k],final[k])) for k in ['qpos','ctrl','vertices']},
                   'before_summary': reports[task+'_dt1']['summary'],
                   'after_summary': reports[task+'_final']['summary']}
        result['before_after'][task] = compare
        # Final source checks measure the changed endpoints, not just compilation.
        end = reports[task+'_final']['phase_end']
        summary = reports[task+'_final']['summary']
        if task == 'compression':
            np.testing.assert_allclose(summary['final_block_center_m'],final['vertices'][-1].mean(axis=0),atol=1e-14,rtol=0)
        elif task == 'grasp':
            assert abs(summary['actual_object_bottom_after_hold_m']-end['hold']['node_bottom_m']) < 1e-14
            assert abs(summary['actual_object_bottom_after_lift_m']-end['lift']['node_bottom_m']) < 1e-14
            assert all(compare['exact_equal'].values())
        else:
            assert abs(summary['object_bottom_above_table_m']-end['post_release']['node_bottom_m']) < 1e-14
            assert abs(summary['post_release_observation_s']-.3) < 1e-10
            assert summary['Q_pos'] is None
            assert end['post_release']['finger7_contacts'] == end['post_release']['finger8_contacts'] == 0
        compare['endpoint_regression_passed'] = True
    # Exact world-z decomposition: C=P+R*r, with fixed algebraic convention.
    report = reports['grasp_dt1']; tr = trajectory('grasp_dt1')
    indices = [np.flatnonzero(tr['phase']==ph)[-1] for ph in ['lift','hold']]
    endpoint = [report['phase_end'][ph] for ph in ['lift','hold']]
    center = [np.array([e['center_'+a] for a in 'xyz']) for e in endpoint]
    rel = [np.array([e['rel_'+a] for a in 'xyz']) for e in endpoint]
    rot = [tr['wrist_R'][i] for i in indices]
    pad = [center[i]-rot[i]@rel[i] for i in range(2)]
    terms = [(pad[1]-pad[0])[2], ((rot[1]-rot[0])@rel[0])[2], (rot[1]@(rel[1]-rel[0]))[2]]
    np.testing.assert_allclose(sum(terms),center[1][2]-center[0][2],atol=1e-14)
    ref = trajectory('grasp_final')['reference_vertices']; ref -= ref.mean(axis=0)
    rigid_bottom = [float((ref@tr['rigid_R'][i].T)[:,2].min()) for i in indices]
    deform_offset = [endpoint[j]['node_bottom_m']+.35-center[j][2]-rigid_bottom[j] for j in range(2)]
    result['grasp_hold_decomposition_mm'] = {
        'center_change': (center[1][2]-center[0][2])*1000,
        'pad_translation': terms[0]*1000, 'wrist_rotation_lever': terms[1]*1000,
        'object_relative_motion': terms[2]*1000,
        'bottom_change': (endpoint[1]['node_bottom_m']-endpoint[0]['node_bottom_m'])*1000,
        'rigid_shape_rotation_support_change': (rigid_bottom[1]-rigid_bottom[0])*1000,
        'nonrigid_bottom_residual_change': (deform_offset[1]-deform_offset[0])*1000,
        'wrist_rotation_degrees': float(np.degrees(np.arccos(np.clip((np.trace(rot[1]@rot[0].T)-1)/2,-1,1))))}
    hold = [r for r in rows('grasp_dt1') if r['phase']=='hold']
    tail = [r for r in hold if float(r['time_state_s']) >= float(hold[-1]['time_state_s'])-.5]
    result['grasp_forces'] = {'weight_N': .03*9.81,
        'end_normal_finger7_N': endpoint[1]['finger7_normal_sum_N'],
        'end_normal_finger8_N': endpoint[1]['finger8_normal_sum_N'],
        'end_vertical_support_N': sum(endpoint[1][g+'_force_z_N'] for g in ['finger7','finger8']),
        'tail_mean_vertical_support_N': float(np.mean([float(r['finger7_force_z_N'])+float(r['finger8_force_z_N']) for r in tail])),
        'max_friction_utilization': max(float(r[g+'_friction_util_max']) for r in hold for g in ['finger7','finger8'])}
    settle = rows('settle_dt1'); settle = [r for r in settle if float(r['time_state_s'])>=1.5]
    result['unloaded_table_tail'] = {'mean_support_N': float(np.mean([float(r['table_force_z_N']) for r in settle])),
        'mean_node_bottom_mm': float(np.mean([float(r['node_bottom_m'])*1000 for r in settle]))}
    result['arm_no_contact'] = {name: {k: v for k,v in list(reports[name]['phase_end'].values())[-1].items()
        if k in ['wrist_z','pad_mid_z','arm_error_max_rad','finger7_contacts','finger8_contacts']}
        for name in ['arm_hold_dt1','arm_loaded_state_no_contact']}
    # Full same-model trajectories at common recorded times, not just endpoints.
    result['grasp_dt_common_time'] = {}
    fine = trajectory('grasp_dt025')
    for name in ['grasp_dt1','grasp_dt05']:
        coarse = trajectory(name); mask = (coarse['time']>=fine['time'][0]) & (coarse['time']<=fine['time'][-1])
        ct = coarse['time'][mask]
        cz = coarse['vertices'][mask,:,2].mean(axis=1)
        fz = np.interp(ct,fine['time'],fine['vertices'][:,:,2].mean(axis=1))
        result['grasp_dt_common_time'][name] = {'center_z_rms_mm': float(np.sqrt(np.mean((cz-fz)**2))*1000),
            'center_z_max_mm': float(np.max(np.abs(cz-fz))*1000)}
    # Saved originals must remain byte-identical before documentation is added.
    original = json.loads((HERE/'original_hashes.json').read_text()); project=HERE.parent.parent
    changed = [name for name,h in original.items() if not (project/name).is_file() or hashlib.sha256((project/name).read_bytes()).hexdigest()!=h]
    assert not changed, changed
    result['preservation'] = {'checked_files': len(original), 'changed_originals': changed}
    result['execution_counts'] = {'diagnostic_attempts': len(reports), 'completed': sum(r['status']=='completed' for r in reports.values()),
                                  'existing_regression_episode_runs': 6, 'unit_tests_without_task_episodes': 3}
    assert all(r.get('all_saved_states_finite',True) and not r.get('max_warnings',0) and not r.get('max_inverted_tetrahedra',0) for r in result['runs'].values())
    (HERE/'analysis.json').write_text(json.dumps(result,indent=2))
    print(json.dumps({k:result[k] for k in ['grasp_hold_decomposition_mm','grasp_forces','unloaded_table_tail','arm_no_contact','grasp_dt_common_time','preservation','execution_counts']},indent=2))


if __name__=='__main__':
    main()
