"""Read sealed Push pilot states and measure wrist velocity using position FK + J(q)qdot."""
import csv
import json
from pathlib import Path

import mujoco
import numpy as np

ROOT = Path(__file__).resolve().parent


def read_pilot(speed):
    path = ROOT / f'push_{speed}m_s'
    summary = json.loads((path / 'summary.json').read_text())
    events = [json.loads(line) for line in (path / 'events.jsonl').read_text().splitlines()]
    entered = {e['phase']:e['time_s'] for e in reversed(events) if e['type']=='phase_enter'}
    start, end = entered['push'], entered['release']
    model = mujoco.MjModel.from_xml_path(str(path / 'scene.xml'))
    data = mujoco.MjData(model)
    wrist = model.body('link6').id
    table = model.geom('research_table').id
    jac = np.empty((3, model.nv))
    samples = []
    with np.load(path / 'trajectory.npz', allow_pickle=False) as states:
        times = states['time_s']
        qpos, qvel = states['qpos'], states['qvel']
        selected = np.flatnonzero((times >= start - 1e-10) & (times <= end + .025))
        for i in selected:
            data.qpos[:] = qpos[i]
            mujoco.mj_kinematics(model, data)
            mujoco.mj_comPos(model, data)
            mujoco.mj_jacBody(model, data, jac, None, wrist)
            velocity = jac @ qvel[i]
            samples.append(dict(time_s=float(times[i]), after_push_start_s=float(times[i]-start),
                inside_command_window=bool(start < times[i] <= end+1e-10),
                wrist_x_m=float(data.xpos[wrist, 0]), vx_m_s=float(velocity[0]),
                speed_m_s=float(np.linalg.norm(velocity)),
                max_abs_joint_rad_s=float(np.max(np.abs(qvel[i, :6])))))
    push = [row for row in samples if row['inside_command_window']]
    with (path / 'metrics.csv').open() as stream:
        metrics = list(csv.DictReader(stream))
    with (ROOT / f'push_{speed}m_s_wrist_samples.csv').open('x') as stream:
        csv_rows = csv.DictWriter(stream, fieldnames=list(samples[0]))
        csv_rows.writeheader()
        csv_rows.writerows(samples)
    return dict(requested_m_s=speed, J=summary['J'], status=summary['status'],
                score_valid=summary['score_valid'], error_mm=summary['position_error_m']*1000,
                actual_displacement_mm=[x*1000 for x in summary['actual_displacement_m']],
                fallen=summary['fallen'], release_s=summary['release_s'],
                recontacts=summary['pre_evaluation_recontacts'],
                post_release_s=summary['post_release_s'], push_samples=len(push),
                sampled_peak_vx_m_s=max(row['vx_m_s'] for row in push),
                sampled_peak_wrist_speed_m_s=max(row['speed_m_s'] for row in push),
                sampled_peak_wrist_speed_through_25ms_after_push_m_s=max(row['speed_m_s'] for row in samples),
                sampled_peak_abs_joint_rad_s=max(row['max_abs_joint_rad_s'] for row in push),
                step_s=model.opt.timestep, push_phase_s=end-start,
                peak_applied_penetration_mm=summary['max_applied_penetration_m']*1000,
                min_sampled_volume_ratio=summary['min_observed_volume_ratio'],
                sampled_lowest_collision_envelope_mm=min(float(x['collision_bottom_m']) for x in metrics)*1000,
                sampled_max_vertices_outside_table=max(int(x['outside_table_vertices']) for x in metrics),
                sampled_max_inverted_tetrahedra=max(int(x['inverted_tetrahedra']) for x in metrics),
                warning_counters=summary['warning_counters'],
                table_half_sizes_m=model.geom_size[table].tolist(),
                joint_ranges_rad=model.jnt_range[:6].tolist(),
                actuator_force_ranges=model.actuator_forcerange.tolist())


if __name__ == '__main__':
    results = [read_pilot(speed) for speed in (3, 5, 7)]
    with (ROOT / 'pilot_metrics.json').open('x') as stream:
        json.dump(results, stream, indent=2)
