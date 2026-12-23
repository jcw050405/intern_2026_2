"""Extract recorded tracking metrics and recompute PiPER geometry without stepping."""
from collections import Counter
import csv
import json
from pathlib import Path

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import mujoco
import numpy as np

RUN = Path(__file__).resolve().parents[1]
ROOT = RUN.parents[1]
COLLECTION = ROOT / 'data_collection/push_saltelli_final_20261206T111110Z'
OLD = COLLECTION / 'episodes/push'
NEW = RUN / 'episodes'
OUT = RUN / 'analysis'
REPS = {'push_0000': 'Low speed', 'push_0533': 'High contact height',
        'push_0951': 'High speed', 'push_0003': 'Historical completion'}


def load_json(path):
    return json.loads(path.read_text())


def obj_name(model, obj_type, index):
    return mujoco.mj_id2name(model, obj_type, index) or f'unnamed geom {index}'


def geom_clearance(model, data, table, pads):
    return min(mujoco.mj_geomDistance(model, data, pad, table, .5, None) for pad in pads)


def table_pairs(model, data, table):
    pairs = []
    for c in data.contact:
        ids = list(map(int, c.geom))
        if min(ids) < 0 or table not in ids or c.dist > 0 or c.exclude:
            continue
        other = ids[1-ids.index(table)]
        body = int(model.geom_bodyid[other])
        name = model.body(body).name
        if name == 'base_link' or name in {f'link{i}' for i in range(1, 9)}:
            pairs.append({'geom_names': [obj_name(model, mujoco.mjtObj.mjOBJ_GEOM, i) for i in ids],
                          'geom_ids': ids, 'position_world_m': c.pos.tolist(), 'distance_m': float(c.dist)})
    return pairs


def orientation_error(target, actual):
    trace = np.einsum('nij,nij->n', target, actual)
    return np.degrees(np.arccos(np.clip((trace-1.)/2., -1., 1.)))


def extract(folder, label, frames_out):
    summary = load_json(folder / 'summary.json')
    config = load_json(folder / 'configuration.json')
    action = config['actions']['push']
    model = mujoco.MjModel.from_xml_path(str(folder / 'scene.xml'))
    actual, command = mujoco.MjData(model), mujoco.MjData(model)
    wrist = model.body('link6').id
    table = model.geom('research_table').id
    pads = [model.geom(f'link{i}_collision_{j}').id for i in (7, 8) for j in (0, 1)]
    with np.load(folder / 'trajectory.npz') as archive:
        trace = {k: archive[k] for k in ('time_s', 'phase', 'wrist_pos', 'wrist_R', 'qpos', 'ctrl', 'actuator_output')}
    with (folder / 'metrics.csv').open(newline='') as f:
        metrics = list(csv.DictReader(f))
    times, phase, qpos = (trace[k] for k in ('time_s', 'phase', 'qpos'))
    assert len(metrics) == len(times)
    assert np.array_equal(times, [float(row['time_state_s']) for row in metrics])
    p_target = np.array([[float(row[f'command_wrist_{axis}_m']) for axis in 'xyz'] for row in metrics])
    events = [json.loads(line) for line in (folder / 'events.jsonl').read_text().splitlines()]
    starts = {}
    for event in events:
        if event['type'] == 'phase_enter':
            starts.setdefault(event['phase'], event['time_s'])
    mujoco.mj_fwdPosition(model, actual)
    normal = actual.geom_xmat[table].reshape(3, 3)[:, 2].copy()
    top = actual.geom_xpos[table, 2] + model.geom_size[table, 2]
    fixed_reference_path = folder / 'push_horizontal_reference.json'
    corrected = fixed_reference_path.is_file()
    R_nominal = np.asarray(load_json(fixed_reference_path if corrected else folder / 'initial_layout.json')['wrist_R_world'])
    q_actual, q_target = qpos[:, :6], trace['ctrl'][:, :6]
    R_actual = trace['wrist_R']
    R_command = np.empty_like(R_actual)
    clearance, command_clearance, pad_bottom, sigma, limit_margin = (np.empty(len(times)) for _ in range(5))
    tcp_actual = np.empty_like(p_target)
    target_fk_pos = np.empty_like(p_target)
    jacp, jacr = (np.zeros((3, model.nv)) for _ in range(2))
    pairs, hit_i = [], None
    for i, state in enumerate(qpos):
        if not np.isfinite(state).all():
            raise ValueError(f'Non-finite archived frame {i} in {folder}')
        actual.qpos[:] = state
        mujoco.mj_fwdPosition(model, actual)
        clearance[i] = geom_clearance(model, actual, table, pads)
        # Z separation of the lowest oriented box support point from the top
        # plane, even while the pad is still behind the bounded table box.
        pad_bottom[i] = min(actual.geom_xpos[g, 2] -
                            np.abs(actual.geom_xmat[g].reshape(3, 3)[2]) @ model.geom_size[g] for g in pads) - top
        tcp_actual[i] = actual.geom_xpos[[pads[0], pads[2]]].mean(axis=0)
        command.qpos[:6] = q_target[i]
        command.qpos[6:8] = [trace['ctrl'][i, 6], -trace['ctrl'][i, 6]]
        mujoco.mj_fwdPosition(model, command)
        R_command[i] = command.xmat[wrist].reshape(3, 3)
        target_fk_pos[i] = command.xpos[wrist]
        command_clearance[i] = geom_clearance(model, command, table, pads)
        mujoco.mj_jacBody(model, command, jacp, jacr, wrist)
        sigma[i] = np.linalg.svd(np.vstack((jacp[:, :6], jacr[:, :6])), compute_uv=False)[-1]
        limits = model.jnt_range[:6]
        limit_margin[i] = np.minimum(q_target[i] - limits[:, 0], limits[:, 1] - q_target[i]).min()
        if hit_i is None and int(metrics[i]['robot_table_contacts_current']):
            pairs = table_pairs(model, actual, table)
            hit_i = i
    if summary.get('failure_reason') == 'robot_environment_contact':
        assert hit_i is not None and pairs
    target_R = R_command.copy()
    contact_phases = np.isin(phase, ['approach', 'push', 'release', 'post_release'])
    target_R[contact_phases] = R_nominal
    pitch = lambda arr: np.degrees(np.arcsin(np.clip(arr[:, :, 2] @ normal, -1, 1)))
    p_actual = trace['wrist_pos']
    err_pos = (p_actual-p_target)*1000.
    angle_err = orientation_error(target_R, R_actual)
    pitch_target, pitch_actual = pitch(target_R), pitch(R_actual)
    push = phase == 'push'
    push_elapsed = times - starts['push'] if 'push' in starts else np.full(len(times), np.nan)
    max_err = lambda values: float(np.max(np.abs(values[push]))) if push.any() else None
    min_push = lambda values: float(values[push].min()) if push.any() else None
    span = lambda values: float(np.ptp(values[push])) if push.any() else None
    hit = None
    if hit_i is not None:
        i = hit_i
        hit = dict(phase=str(phase[i]), time_s=float(times[i]), push_elapsed_s=float(push_elapsed[i]) if np.isfinite(push_elapsed[i]) else None,
                   actual_xyz_m=p_actual[i].tolist(), target_xyz_m=p_target[i].tolist(),
                   actual_R_world=R_actual[i].tolist(), target_R_world=target_R[i].tolist(),
                   actual_pitch_deg=float(pitch_actual[i]), target_pitch_deg=float(pitch_target[i]),
                   actual_joint_rad=q_actual[i].tolist(), target_joint_rad=q_target[i].tolist(),
                   min_pad_table_distance_mm=clearance[i]*1000,
                   lowest_pad_plane_distance_mm=pad_bottom[i]*1000, contact_pairs=pairs)
        logged = [e for e in events if e['type'] == 'robot_table_contact']
        if corrected:
            assert logged and all(e['time_s'] == hit['time_s'] for e in logged)
            assert {tuple(e['geom_ids']) for e in logged} == {tuple(p['geom_ids']) for p in pairs}
    if corrected and push.any():
        assert span(p_target[:, 1]) < 1e-12 and span(p_target[:, 2]) < 1e-12 and max_err(pitch_target) < 1e-9
        end_of_approach = np.flatnonzero(phase == 'approach')[-1]
        expected_x = p_target[end_of_approach, 0] + np.minimum(config['execution']['push_command_distance_m'],
                                                                  action['speed_m_s'] * push_elapsed[push])
        np.testing.assert_allclose(p_target[push, 0], expected_x, atol=1e-10, rtol=0)
        np.testing.assert_allclose(target_fk_pos[push], p_target[push], atol=5e-6, rtol=0)
    diagnostics = load_json(folder / 'push_step_diagnostics.json')
    nominal_pad_cell = load_json(fixed_reference_path)['distal_pad_target_z_m'] if corrected else top+.045*action['height_ratio']
    stats = dict(id=label, episode=str(folder.relative_to(ROOT)), corrected=corrected,
                 speed_m_s=action['speed_m_s'], height_H=action['height_ratio'], offset_W=action['lateral_offset_ratio'],
                 properties=config['properties'], status=summary['status'], phase=summary['termination_phase'],
                 reason=summary.get('failure_reason') or summary.get('error'), J=summary['J'],
                 position_error_mm=1000*summary['position_error_m'] if summary.get('position_error_m') is not None else None,
                 actual_displacement_m=summary.get('actual_displacement_m'), push_seen=bool(push.any()),
                 push_start_s=starts.get('push'), push_end_s=starts.get('release'), initial_table_top_m=float(top),
                 target_pad_center_z_m=nominal_pad_cell,
                 target_z_mm=float(p_target[push, 2][0]*1000) if push.any() else None,
                 target_y_span_mm=span(p_target[:, 1]*1000), target_z_span_mm=span(p_target[:, 2]*1000),
                 target_pitch_deg=float(pitch_target[push][0]) if push.any() else None,
                 push_max_x_error_mm=max_err(err_pos[:, 0]), push_max_z_error_mm=max_err(err_pos[:, 2]),
                 push_worst_signed_z_error_mm=min_push(err_pos[:, 2]),
                 push_max_abs_pitch_deg=max_err(pitch_actual), push_min_pitch_deg=min_push(pitch_actual),
                 push_max_rotation_error_deg=max_err(angle_err),
                 push_max_joint5_error_deg=max_err(np.degrees(q_actual[:, 4]-q_target[:, 4])),
                 push_min_clearance_mm=min_push(clearance*1000), min_clearance_mm=float(clearance.min()*1000),
                 push_min_command_clearance_mm=min_push(command_clearance*1000),
                 push_min_command_jacobian_sigma=min_push(sigma),
                 push_min_joint_limit_margin_rad=min_push(limit_margin),
                 push_final_target_travel_mm=float((p_target[push, 0][-1]-p_target[end_of_approach, 0])*1000) if corrected and push.any() else None,
                 observed_push_duration_s=diagnostics['push_duration_s'],
                 measured_max_wrist_speed_m_s=diagnostics['max_wrist_speed_m_s'],
                 measured_mean_wrist_vx_m_s=diagnostics['mean_wrist_vx_m_s'],
                 hit=hit)
    fields = dict(time_s=times, t_from_push_s=push_elapsed, phase=phase, pitch_target_deg=pitch_target,
                  pitch_actual_deg=pitch_actual, rotation_error_deg=angle_err, clearance_m=clearance,
                  target_clearance_m=command_clearance, lowest_pad_plane_distance_m=pad_bottom,
                  target_jacobian_sigma_min=sigma, target_joint_limit_margin_rad=limit_margin)
    for j, axis in enumerate('xyz'):
        fields.update({f'{axis}_target_m': p_target[:, j], f'{axis}_actual_m': p_actual[:, j],
                       f'{axis}_target_fk_m': target_fk_pos[:, j], f'tcp_{axis}_actual_m': tcp_actual[:, j]})
    for j in range(6):
        fields.update({f'joint{j+1}_target_rad': q_target[:, j], f'joint{j+1}_actual_rad': q_actual[:, j],
                       f'joint{j+1}_actuator_output': trace['actuator_output'][:, j]})
    for j in range(3):
        for k in range(3):
            fields.update({f'R{j}{k}_target': target_R[:, j, k], f'R{j}{k}_actual': R_actual[:, j, k],
                           f'R{j}{k}_target_fk': R_command[:, j, k]})
    if frames_out:
        with (OUT / f'{label}_trace.csv').open('w', newline='') as f:
            writer = csv.writer(f)
            writer.writerow(fields)
            writer.writerows(zip(*fields.values()))
    return stats, fields


def draw_comparisons(reps):
    dimensions = [
        ('01_ee_x', 'Wrist X [mm]', 'x_target_m', 'x_actual_m', 1000.),
        ('02_ee_z', 'Wrist Z [mm]', 'z_target_m', 'z_actual_m', 1000.),
        ('03_pitch', 'Forward-axis elevation [deg]', 'pitch_target_deg', 'pitch_actual_deg', 1.),
        ('04_joint5', 'Joint 5 [deg]', 'joint5_target_rad', 'joint5_actual_rad', 180/np.pi),
        ('05_xz', 'Wrist Z [mm]', 'z_target_m', 'z_actual_m', 1000.),
        ('06_clearance', 'Pad-to-table signed distance [mm]', 'target_clearance_m', 'clearance_m', 1000.),
    ]
    for name, ylabel, target, actual, scale in dimensions:
        fig, axs = plt.subplots(len(reps), 2, figsize=(12, 2.55*len(reps)), squeeze=False, layout='constrained')
        for axes, (sid, (old, new)) in zip(axs, reps.items()):
            for ax, entry in zip(axes, [old, new]):
                if entry is None:
                    ax.axis('off')
                    continue
                stat, data = entry
                t = data['t_from_push_s']
                if stat['push_start_s'] is None:
                    ax.text(.5,.5,'Push not reached',transform=ax.transAxes,ha='center')
                    ax.set_axis_off()
                    continue
                view = (t >= -.22) & np.isfinite(t)
                ax.set_title(f"{REPS[sid]} · {'horizontal' if stat['corrected'] else 'recorded original'} · {sid}")
                ax.set_ylabel(ylabel)
                if name == '05_xz':
                    ax.plot(data['x_target_m'][view]*1000, data[target][view]*scale, '--', label='Target')
                    ax.plot(data['x_actual_m'][view]*1000, data[actual][view]*scale, label='Actual')
                    ax.set_xlabel('Wrist X [mm]')
                else:
                    ax.plot(t[view], data[target][view]*scale, '--', label='Target')
                    ax.plot(t[view], data[actual][view]*scale, label='Actual')
                    ax.set_xlabel('Time from Push start [s]')
                event_positions = [('Push start', stat['push_start_s'], '#444444'),
                                   ('Release start', stat['push_end_s'], '#708229'),
                                   ('Table contact', stat['hit']['time_s'] if stat['hit'] else None, '#b7312b')]
                for event, ts, color in event_positions:
                    if ts is None:
                        continue
                    i = int(np.argmin(abs(data['time_s']-ts)))
                    if name == '05_xz':
                        ax.scatter(data['x_actual_m'][i]*1000, data[actual][i]*scale, color=color, marker='x', label=event)
                    else:
                        ax.axvline(ts-stat['push_start_s'], color=color, alpha=.75, lw=1., label=event)
                if name == '06_clearance':
                    ax.axhline(0, color='#666666', lw=.7)
                ax.grid(alpha=.22)
                ax.legend(fontsize=7, loc='best')
            if new:
                ranges = np.asarray([ax.get_ylim() for ax in axes])
                for ax in axes:
                    ax.set_ylim(ranges[:, 0].min(), ranges[:, 1].max())
        fig.savefig(OUT / f'{name}.png', dpi=160)
        plt.close(fig)


def draw_grid(grid):
    if not grid:
        return
    speeds, heights = [.05, .10, .20], [.65, .75, .85]
    fig, axs = plt.subplots(1, 3, figsize=(12.8, 3.9), layout='constrained')
    metrics = [('J', 'Final valid J', 0, 1, 'viridis'),
               ('min_clearance_mm', 'Minimum pad clearance [mm]', None, None, 'coolwarm'),
               ('push_max_rotation_error_deg', 'Peak Push orientation error [deg]', None, None, 'magma')]
    for ax, (key, title, low, high, scheme) in zip(axs, metrics):
        values = np.full((3, 3), np.nan)
        reasons = {}
        for stat in grid:
            j, i = heights.index(stat['height_H']), speeds.index(stat['speed_m_s'])
            if stat[key] is not None:
                values[j, i] = stat[key]
            reasons[j, i] = {'robot_environment_contact': 'table',
                             "FloatingPointError('Observed tetrahedron inversion')": 'inversion',
                             'release_not_observed': 'release'}.get(stat['reason'], '')
        image = ax.imshow(values, origin='lower', cmap=scheme, vmin=low, vmax=high, aspect='equal')
        for (j, i), reason in reasons.items():
            value = values[j, i]
            decimals = 4 if key == 'min_clearance_mm' and 0 < abs(value) < .01 else 2
            string = f'{value:.{decimals}f}' if np.isfinite(value) else 'N/A'
            ax.text(i, j, string + (f'\n{reason}' if reason else ''), ha='center', va='center',
                    color='white' if np.isfinite(value) and image.norm(value)<.35 and scheme != 'coolwarm' else '#111111',
                    fontsize=9, bbox={'facecolor':'white', 'alpha':.32,'edgecolor':'none','pad':1})
        ax.set(xticks=range(3), xticklabels=[f'{s:.2f}' for s in speeds], yticks=range(3),
               yticklabels=heights, xlabel='Command speed [m/s]', ylabel='Contact height [H]', title=title)
        fig.colorbar(image, ax=ax, shrink=.82)
    fig.savefig(OUT / '07_speed_height_grid.png', dpi=170)
    plt.close(fig)


def main():
    OUT.mkdir(exist_ok=True)
    with (ROOT / 'analysis/final_lift_push_20261206T111110Z/push_score_and_tracking.csv').open(newline='') as f:
        baseline_rows = list(csv.DictReader(f))
    phases = Counter(load_json(OLD / row['sample_id'] / 'summary.json')['termination_phase']
                     for row in baseline_rows if row['failure_reason'] == 'robot_environment_contact')
    reps = {}
    for sid in REPS:
        alt = NEW / f'{sid}_horizontal'
        reps[sid] = (extract(OLD / sid, f'{sid}_original', True),
                     extract(alt, f'{sid}_horizontal', True) if (alt / 'summary.json').is_file() else None)
    grid = [extract(episode, episode.name, False)[0] for episode in sorted(NEW.glob('grid_*'))
            if (episode / 'summary.json').is_file() and (episode / 'push_step_diagnostics.json').is_file()]
    stats = [item[0] for pair in reps.values() for item in pair if item is not None] + grid
    (OUT / 'results.json').write_text(json.dumps({'contact_stop_phase_counts': phases, 'runs': stats}, indent=2, allow_nan=False))
    columns = [k for k in stats[0] if k not in {'hit', 'properties', 'actual_displacement_m'}]
    with (OUT / 'results.csv').open('w', newline='') as f:
        writer = csv.DictWriter(f, fieldnames=columns + ['contact_time_s', 'contact_geoms'], extrasaction='ignore')
        writer.writeheader()
        for stat in stats:
            hit = stat['hit']
            geometries = sorted({ ' vs '.join(pair['geom_names']) for pair in hit['contact_pairs'] }) if hit else []
            writer.writerow(dict(stat, contact_time_s=hit['time_s'] if hit else None, contact_geoms=' | '.join(geometries)))
    draw_comparisons(reps)
    draw_grid(grid)
    for stat in stats:
        print(stat['id'], stat['status'], stat['phase'], stat['J'],
              'target_Z_mm', stat['target_z_mm'], 'max_Z_err_mm', stat['push_max_z_error_mm'],
              'pitch_min_deg', stat['push_min_pitch_deg'], 'min_pad_clearance_mm', stat['min_clearance_mm'])


if __name__ == '__main__':
    main()
