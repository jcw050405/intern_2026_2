"""Read completed search artifacts; create additive comparison evidence only.

No simulation, trajectory decompression, or source imports. While the search is
running this command prints its state and writes no report artifacts.
"""
import argparse
import csv
import json
from pathlib import Path
import shlex
import sys


def read(path, default=None):
    return json.loads(path.read_text()) if path.exists() else default


def write_new(path, value):
    with path.open('x') as stream:
        json.dump(value, stream, indent=2, allow_nan=False)
        stream.write('\n')


def main(directory):
    out = Path(directory).resolve()
    timing = read(out / 'timing.json', {})
    if not timing.get('end_unix') or not (out / 'final_summary.json').exists():
        print(json.dumps(dict(status='search_ongoing_no_report_files_written',
                              progress=read(out / 'search_progress.json', {}))))
        return 0
    targets = ['comparative_results.json', 'comparative_results.csv', 'recommendation_evidence.json']
    if any((out / name).exists() for name in targets):
        raise FileExistsError('Refusing to overwrite an existing comparison report')
    selected = read(out / 'selected_results.json')
    states = read(out / 'search_state.json')
    manifest = read(out / 'collection_manifest.json')
    previous = Path(manifest['original_collection'])
    repo = out.parent.parent
    assert len(selected) == 20 and {r['case_id'] for r in selected} == {f'I{i:02d}' for i in range(1, 21)}
    assert all(c['terminal'] for c in states.values())
    result_rows, json_rows = [], []
    for record in selected:
        cid, diag = record['case_id'], record['diagnostic']
        original = record['original_inputs']
        old_episode = previous / 'episodes/insertion' / cid
        new_episode = Path(diag['episode_path'])
        new_summary = read(new_episode / 'summary.json', {})
        old_summary = read(old_episode / 'summary.json', {})
        cal_path = diag.get('actual_cal', {}).get('calibration_path')
        calibration = read(Path(cal_path), {}) if cal_path else {}
        depths, pose, descent, grip = (diag[key] for key in ('final_depth', 'pose', 'descent', 'grip'))
        inserted = new_summary.get('phase_end', {}).get('insert', {})
        row = dict(case_id=cid,
                   mass_kg=original['mass_kg'], requested_keff_N_mm=original['keff_N_mm'],
                   actual_cal_keff_N_mm=calibration.get('keff_N_mm'),
                   actual_cal_young_pa=calibration.get('young_pa'), mu_table=original['mu_table'],
                   old_force_N=original['grip_force_N'], new_force_N=record['new_force_N'],
                   old_height_ratio=original['height_ratio'], new_height_ratio=record['height_ratio'],
                   tilt_deg=original['tilt_deg'], descent_scale=record['descent_scale'],
                   original_status=record['original_status'], original_J=record['original_J'],
                   selected_id=record['selected_id'], category=diag['category'], status=diag['status'], J=diag['J'],
                   score_valid=diag['score_valid'], real_grasp=diag['real_grasp'], real_carry=diag['real_carry'],
                   insert_entered=diag['insert_entered'], null_resolved=diag['null_resolved'],
                   path_resolved=diag['path_resolved'], task_success=diag['task_success'],
                   old_null_to_valid_A_or_B=bool(record['original_J'] is None and diag['category'] in 'AB' and diag['score_valid']),
                   old_null_to_normal_A=bool(record['original_J'] is None and diag['category'] == 'A' and diag['path_resolved']),
                   terminal_reason=record['terminal_reason'], attempts=record['attempts'],
                   actual_settle_normal_sum_N=grip['normal_sum_N'], force_settled=grip['force_settled'],
                   center_lift_mm=None if grip['center_lift_m'] is None else 1000 * grip['center_lift_m'],
                   max_relative_slip_mm=None if grip['max_relative_slip_m'] is None else 1000 * grip['max_relative_slip_m'],
                   contact_fraction=grip['carry_contact_fraction'], established_then_loss=grip['established_then_loss'],
                   first_loss_phase=grip['first_loss_phase'],
                   baseline_signed_descent_mm=mm(descent['baseline_signed_descent_m']),
                   commanded_signed_descent_mm=mm(descent['commanded_signed_descent_m']),
                   actual_signed_descent_mm=mm(descent['actual_insert_signed_descent_m']),
                   insert_endpoint_left_depth_mm=mm(inserted.get('left_depth_m')),
                   insert_endpoint_right_depth_mm=mm(inserted.get('right_depth_m')),
                   evaluated_left_depth_mm=mm(depths['left_m']), evaluated_right_depth_mm=mm(depths['right_m']),
                   evaluated_effective_depth_mm=mm(depths['evaluated_m']),
                   old_evaluated_effective_depth_mm=mm(old_summary.get('evaluated_depth_m')),
                   final_zyx_yaw_deg=component(pose['final_zyx_deg'], 0),
                   final_zyx_pitch_deg=component(pose['final_zyx_deg'], 1),
                   final_zyx_roll_deg=component(pose['final_zyx_deg'], 2),
                   max_sampled_rotation_deg=pose['max_sampled_rotation_deg'],
                   joint6_return_status=diag['return_status'], error_kind=diag['error_kind'],
                   error_phase=diag['error_phase'], gate_cause=diag['gate_cause'], reason=diag['reason'],
                   max_applied_penetration_mm=mm(new_summary.get('max_applied_penetration_m')),
                   min_observed_volume_ratio=new_summary.get('min_observed_volume_ratio'),
                   calibration_path=cal_path, original_episode_path=str(old_episode), selected_episode_path=str(new_episode))
        command = shlex.join([sys.executable, '-B', str(repo / 'minimal_scene/replay_episode.py'), str(old_episode), str(new_episode)])
        row['viewer_command'] = command
        result_rows.append(row)
        json_rows.append(dict(**row, full_diagnostic=diag,
                              calibration=dict(status=calibration.get('status'), target_keff_N_mm=calibration.get('target_keff_N_mm'),
                                               actual_keff_N_mm=calibration.get('keff_N_mm'), r2=calibration.get('r2'))))
    candidates = {}
    for cid, state in states.items():
        for record in state['history']:
            key = record['height'], record['scale']
            item = candidates.setdefault(key, dict(height_ratio=key[0], descent_scale=key[1], attempted_cases=[],
                                                   A=[], B=[], C=[], D=[], positive_J_clean_path=[]))
            diag = record['diagnostic']; item['attempted_cases'].append(cid); item[diag['category']].append(cid)
            if diag['path_resolved'] and diag['J'] is not None and diag['J'] > 0:
                item['positive_J_clean_path'].append(cid)
    common = []
    for item in candidates.values():
        item['coverage'] = len(set(item['attempted_cases']))
        item['untested_cases'] = sorted(set(states) - set(item['attempted_cases']))
        item['validated_all_20_clean_paths'] = item['coverage'] == 20 and len(item['A']) == 20
        common.append(item)
    common.sort(key=lambda c: (len(c['A']), c['coverage'], len(c['positive_J_clean_path']), -len(c['D']), -len(c['C'])), reverse=True)
    fully_validated = [c for c in common if c['validated_all_20_clean_paths']]
    recommendation = dict(
        status='engineering_evidence_not_research_approval',
        all_20_common_candidate_validated=bool(fully_validated),
        validated_common_candidates=fully_validated,
        highest_observed_support_candidate=common[0] if common else None,
        candidate_evidence=common,
        interpretation='Adaptive early termination leaves candidate coverage unequal. Untested case/candidate pairs have no inferred outcome. B is an evaluated physical failure, never insertion success. C never resolves a path.',
        common_candidate_recommendation=(fully_validated[0] if fully_validated else None),
        recommendation_limit='No common height/descent pair is validated for all 20 unless all_20_common_candidate_validated is true. Per-case selections are engineering validation outcomes, not an oracle-conditioned action policy.',
        old_null_to_valid_A_or_B_cases=[r['case_id'] for r in result_rows if r['old_null_to_valid_A_or_B']],
        old_null_to_normal_A_cases=[r['case_id'] for r in result_rows if r['old_null_to_normal_A']],
        selected_category_counts={cat: sum(r['category'] == cat for r in result_rows) for cat in 'ABCD'},
        viewer_commands={r['case_id']: r['viewer_command'] for r in result_rows},
        score_note='J>0 reports the approved simulation score; neither J nor a warning-free run proves physically calibrated success.',
    )
    write_new(out / targets[0], json_rows)
    with (out / targets[1]).open('x', newline='') as stream:
        writer = csv.DictWriter(stream, fieldnames=result_rows[0].keys()); writer.writeheader(); writer.writerows(result_rows)
    write_new(out / targets[2], recommendation)
    print(json.dumps(dict(status='comparison_reports_written', cases=len(result_rows),
                          category_counts=recommendation['selected_category_counts'],
                          old_null_to_valid_A_or_B=len(recommendation['old_null_to_valid_A_or_B_cases']),
                          old_null_to_normal_A=len(recommendation['old_null_to_normal_A_cases']),
                          all_20_common_candidate_validated=bool(fully_validated))))
    return 0


def mm(value):
    return None if value is None else 1000 * value


def component(value, index):
    return value[index] if value is not None else None


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('directory', nargs='?', type=Path, default=Path(__file__).resolve().parent)
    raise SystemExit(main(parser.parse_args().directory))
