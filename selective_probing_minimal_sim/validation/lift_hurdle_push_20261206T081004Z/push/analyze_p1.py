"""Verify P1 archives and plot measurements without advancing simulation."""
import csv
import gzip
import json
from pathlib import Path
import sys
import xml.etree.ElementTree as ET

import mujoco
import numpy as np

from run_p1 import CASE_NAMES, HERE, PRIOR, PROJECT, SPEEDS, no_speed, read, sha
from push_step_telemetry import HEADER, JOINTS

sys.path.insert(0, str(PROJECT / 'minimal_scene'))
from replay_score_overlay import overlay
from replay_p1 import register_score_provider

sys.path.append(str(PROJECT / 'analysis/task_score_visualization_20261121T061936Z/plot_packages'))
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

PLOT = HERE / 'figures'
DT = .0005
COLORS = {'blue': '#1b5d93', 'gold': '#d16b31', 'teal': '#16826e', 'purple': '#815397'}
METADATA = {
    'EE_reference': 'world Cartesian position of the link6 body-frame origin, identical for target and actual',
    'link6_velocity': 'mj_jacBody at post-step qpos times post-step qvel in world frame',
    'pad_mid_reference': 'midpoint of collision geometry centers link7_collision_0 and link8_collision_0; actual only',
    'pad_mid_velocity': 'mean of world geom Jacobian velocity at each measured distal pad center',
    'object_center': 'mass-weighted flex vertex position and world velocity, using three slide DOFs per vertex',
    'joint_actuator_torque': 'MuJoCo qfrc_actuator on arm hinge DOFs, N·m. Applied at t−dt and sampled immediately after mj_step at t',
    'control': 'MuJoCo ctrl references, rad for six arm hinges and m for gripper. command_speed_m_s is the case setting. '
               'push_command_active marks the phase where that setting is used',
    'stop': 'terminal status and reason on last integrated row. Native events and summary record stop type and phase',
    'velocity_summary_window': 'full 0.5 ms samples assigned to forward push command phase, including final integration step',
    'release_summary_window': 'samples assigned to release or post_release; separately report first 25 ms after the push command ends',
    'baseline': 'mass-weighted object center after 0.5 s common settle, used by the unchanged score',
}


def write_json(path, payload):
    path.write_text(json.dumps(payload, indent=2, allow_nan=False) + '\n')


def canonical_scene(episode):
    compiler_root = ET.parse(episode / 'scene.xml').getroot()
    compiler = compiler_root.find('compiler')
    assets = Path(compiler.attrib.pop('meshdir'))
    static_assets = {p.get('file'): sha(assets / p.get('file'))
                     for p in compiler_root.findall('asset/mesh')}
    return ET.tostring(compiler_root), static_assets


def check_initial(episode, references):
    variables = ('integration', 'qpos', 'qvel', 'ctrl', 'time')
    normalized_scene, assets = canonical_scene(episode)
    with np.load(episode / 'initial_state.npz', allow_pickle=False) as initial:
        for path in references:
            reference_scene, reference_assets = canonical_scene(path)
            assert normalized_scene == reference_scene and assets == reference_assets, path
            for filename in ('scene_config.json', 'initial_layout.json', 'calibration.json'):
                assert read(episode / filename) == read(path / filename), (path, filename)
            with np.load(path / 'initial_state.npz', allow_pickle=False) as reference:
                for field in variables:
                    np.testing.assert_array_equal(initial[field], reference[field],
                                                  err_msg=f'{path.name} {field}')


def restore_archive(episode):
    model = mujoco.MjModel.from_xml_path(str(episode / 'scene.xml'))
    data = mujoco.MjData(model)
    table = model.geom('research_table').id
    np.testing.assert_equal(model.opt.timestep, DT)
    maximum_error = 0.
    with np.load(episode / 'trajectory.npz', allow_pickle=False) as archive:
        time = archive['time_s']
        qpos, qvel, ctrl, vertices = (archive[key] for key in ('qpos', 'qvel', 'ctrl', 'vertices'))
        assert np.all(np.diff(time) >= 0) and len(time) > 0
        for i in range(len(time)):
            data.time = float(time[i])
            data.qpos[:] = qpos[i]
            data.qvel[:] = qvel[i]
            data.ctrl[:] = ctrl[i]
            mujoco.mj_kinematics(model, data)
            mujoco.mj_comPos(model, data)
            mujoco.mj_flex(model, data)
            maximum_error = max(maximum_error, float(np.max(np.abs(data.flexvert_xpos - vertices[i]))))
        frame_count = len(time)
        table_top = float(data.geom_xpos[table, 2] + model.geom_size[table, 2])
    assert maximum_error <= 1e-12
    return model.nflexvert, table_top, frame_count, maximum_error, time


def read_steps(path, speed, summary):
    numeric = [key for key in HEADER if key not in ('phase', 'stop_status', 'stop_reason',
                                                    'push_command_active', 'state_finite')]
    phase, all_numbers, terminal_rows = [], [], []
    with gzip.open(path, 'rt', newline='') as stream:
        reader = csv.DictReader(stream)
        assert tuple(reader.fieldnames) == HEADER
        for row in reader:
            assert row['push_command_active'] == str(row['phase'] == 'push')
            assert float(row['command_speed_m_s']) == speed
            phase.append(row['phase'])
            all_numbers.append([float(row[key]) if row[key] else np.nan for key in numeric])
            if row['stop_status']:
                terminal_rows.append((int(row['step']), row['stop_status'], row['stop_reason']))
    assert len(phase) == summary['steps']
    assert len(terminal_rows) == 1 and terminal_rows[0][:2] == (summary['steps'], summary['status'])
    data = dict(zip(numeric, np.asarray(all_numbers, dtype=float).T))
    np.testing.assert_array_equal(data['step'], np.arange(1, len(phase)+1))
    np.testing.assert_allclose(np.diff(data['time_s']), DT, atol=1e-11, rtol=0.)
    np.testing.assert_allclose(data['time_s'] - data['applied_effort_time_s'], DT, atol=1e-12, rtol=0.)
    if summary['numerically_valid']:
        assert all(np.all(np.isfinite(series)) for series in data.values())
    return data, np.asarray(phase), terminal_rows[0][2]


def first_event(events, event, phase=None):
    return next((record['time_s'] for record in events
                 if record['type'] == event and (phase is None or record['phase'] == phase)), None)


def scalar(values, function):
    finite = np.asarray(values)[np.isfinite(values)]
    return float(function(finite)) if len(finite) else None


def xyz(data, name, suffix, index):
    return [float(data[f'{name}{axis}{suffix}'][index]) for axis in 'xyz']


def details(speed, episode, preflight, archive_times):
    summary = read(episode / 'summary.json')
    provenance = read(episode / 'provenance.json')
    receipt = read(HERE / f'{episode.name}.attempt.json')
    outcome = read(HERE / f'{episode.name}.outcome.json')
    events = [json.loads(line) for line in (episode / 'events.jsonl').read_text().splitlines()]
    steps_file = HERE / f'{episode.name}_steps.csv.gz'
    data, phase, stop_reason = read_steps(steps_file, speed, summary)
    assert outcome['steps'] == summary['steps'] and outcome['status'] == summary['status']
    assert provenance['sources']['research_spec.py'] == preflight['base']['score_provider_sha256']
    assert provenance['sources']['research_tasks.py'] == preflight['base']['prepared_runner_sha256']
    assert no_speed(read(episode / 'configuration.json')) == no_speed(read(Path(receipt['original_config'])))
    assert sha(Path(provenance['configuration_source'])) == provenance['configuration_sha256']
    assert provenance['calibration_sha256'] == receipt['calibration_sha256']
    assert read(episode / 'action.json')['action']['speed_m_s'] == speed
    center = lambda row: [row[f'center_{axis}_m'] for axis in 'xyz']
    t = data['time_s']
    push = phase == 'push'
    release = np.isin(phase, ('release', 'post_release'))
    command_begin = first_event(events, 'phase_enter', 'push')
    last_push = np.flatnonzero(push)[-1] if np.any(push) else None
    command_end = float(t[last_push]) if last_push is not None else None
    plus25 = (t > command_end) & (t <= command_end+.025+1e-10) if command_end is not None else push
    # Apply the archive's frame times to the dense samples for direct comparison with the old sparse pilot.
    archive_step_index = np.clip(np.rint(archive_times / DT).astype(int)-1, 0, len(t)-1)
    use_same_sparse = np.zeros(len(t), dtype=bool)
    use_same_sparse[archive_step_index] = True
    error = summary.get('position_error_m')
    fallen = summary.get('fallen')
    multiplier = int(not fallen) if fallen is not None else None
    error_mm = error * 1000. if error is not None else None
    q_pos = (1.+np.exp(-2.5))/(1.+np.exp(min(700., (error_mm-5.)/2.))) if error_mm is not None else None
    product = multiplier*q_pos if multiplier is not None and q_pos is not None else None
    if summary['J'] is not None:
        np.testing.assert_allclose(summary['J'], product, rtol=1e-12, atol=1e-13)
    baseline = np.array(center(summary['phase_end']['settle'])) if 'settle' in summary['phase_end'] else None
    final_object = xyz(data, 'object_center_', '_m', -1)
    if summary['J'] is not None:
        np.testing.assert_allclose(np.asarray(final_object)-baseline, summary['actual_displacement_m'],
                                   rtol=0., atol=1e-13)
    command_displacement = None
    if last_push is not None:
        command_displacement = (1000.*(np.asarray(xyz(data, 'object_center_', '_m', last_push)) -
                                       data_point_at_time(data, command_begin))).tolist()
    push_recontacts = sum(e['type'] == 'recontact_during_push' for e in events)
    release_recontacts = sum(e['type'] == 'recontact_before_evaluation' for e in events)
    if 'pre_evaluation_recontacts' in summary:
        assert push_recontacts+release_recontacts == summary['pre_evaluation_recontacts']
    kept_finite = scalar(data['link6_speed_m_s'][push], np.max)
    result = dict(
        case=episode.name, command_speed_m_s=speed,
        actual_max_speed_m_s=kept_finite,
        push_direction_mean_speed_m_s=scalar(data['link6_vx_m_s'][push], np.mean),
        final_target_position_error_mm=error_mm, Q_pos=q_pos, final_J=summary['J'],
        episode_status=summary['status'],
        score_valid=summary['score_valid'], numerically_valid=summary['numerically_valid'],
        evaluation_complete=summary['evaluation_complete'], termination_phase=summary['termination_phase'],
        physical_stop_reason=summary.get('failure_reason'), exception=summary.get('error'), step_stop_reason=stop_reason,
        control_steps=summary['steps'], push_steps=int(np.count_nonzero(push)),
        nominal_push_steps=next(case['nominal_steps'] for case in preflight['cases'] if case['speed_m_s'] == speed),
        first_contact_s=first_event(events, 'first_contact'),
        push_command_start_s=command_begin, push_command_end_s=command_end,
        push_duration_s=int(np.count_nonzero(push))*DT, release_start_s=first_event(events, 'phase_enter', 'release'),
        final_release_s=summary.get('release_s'), evaluated_no_contact_s=summary.get('post_release_s'),
        push_direction_max_speed_m_s=scalar(data['link6_vx_m_s'][push], np.max),
        actual_mean_speed_norm_m_s=scalar(data['link6_speed_m_s'][push], np.mean),
        push_speed_peak_over_command=kept_finite/speed if kept_finite is not None else None,
        pad_mid_actual_max_speed_m_s=scalar(data['pad_mid_speed_m_s'][push], np.max),
        pad_mid_push_direction_mean_speed_m_s=scalar(data['pad_mid_vx_m_s'][push], np.mean),
        object_push_direction_mean_speed_m_s=scalar(data['object_vx_m_s'][push], np.mean),
        object_push_max_speed_m_s=scalar(data['object_speed_m_s'][push], np.max),
        release_actual_max_speed_m_s=scalar(data['link6_speed_m_s'][release], np.max),
        push_or_25ms_after_actual_max_speed_m_s=scalar(data['link6_speed_m_s'][push | plus25], np.max),
        archived_push_max_speed_m_s=scalar(data['link6_speed_m_s'][push & use_same_sparse], np.max),
        archived_push_or_25ms_after_max_speed_m_s=scalar(
            data['link6_speed_m_s'][(push | plus25) & use_same_sparse], np.max),
        push_max_tracking_error_mm=scalar(data['tracking_error_m'][push]*1000., np.max),
        push_end_tracking_error_mm=float(data['tracking_error_m'][last_push])*1000.
        if last_push is not None and np.isfinite(data['tracking_error_m'][last_push]) else None,
        push_recontacts=push_recontacts, release_recontacts=release_recontacts,
        pre_evaluation_recontacts=summary.get('pre_evaluation_recontacts'),
        fall_flag=fallen, fall_multiplier=multiplier, stored_raw_score=summary['raw_score'],
        score_recomputed=product,
        push_phase_object_displacement_mm=command_displacement,
        evaluated_object_displacement_mm=(1000.*np.asarray(summary['actual_displacement_m'])).tolist()
        if summary.get('actual_displacement_m') is not None else None,
        object_displacement_during_post_release_mm=(1000.*np.asarray(summary['post_release_displacement_m'])).tolist()
        if summary.get('post_release_displacement_m') is not None else None,
        terminal_displacement_from_settled_mm=(1000.*(np.asarray(final_object)-baseline)).tolist()
        if baseline is not None and np.isfinite(final_object).all() else None,
        max_applied_penetration_mm=summary['max_applied_penetration_m']*1000.,
        minimum_observed_flex_volume_ratio=summary['min_observed_volume_ratio'],
        warning_counters=summary['warning_counters'], summary_sha256=sha(episode / 'summary.json'),
        step_telemetry_sha256=sha(steps_file), step_telemetry=steps_file.name,
        peak_arm_actuator_torque_push_Nm={joint: scalar(np.abs(data[f'{joint}_actuator_torque_Nm'][push]), np.max)
                                         for joint in JOINTS},
        peak_arm_actuator_torque_release_Nm={joint: scalar(np.abs(data[f'{joint}_actuator_torque_Nm'][release]), np.max)
                                            for joint in JOINTS},
    )
    write_json(episode / 'telemetry_provenance.json',
               dict(attempt=f'../{episode.name}.attempt.json', step_telemetry=f'../{steps_file.name}',
                    step_telemetry_sha256=result['step_telemetry_sha256'], format=METADATA,
                    control_policy_sha256=receipt['active_action_validator_sha256'],
                    action_domain_sha256=receipt['active_domain_sha256']))
    return result, data


def data_point_at_time(data, time):
    return np.array(xyz(data, 'object_center_', '_m',
                        np.argmin(np.abs(data['time_s']-time))))


def save(fig, name):
    fig.savefig(PLOT / name, dpi=165, bbox_inches='tight', facecolor='white')
    plt.close(fig)


def plotting(results, series):
    PLOT.mkdir(exist_ok=True)
    plt.rcParams.update({'axes.spines.top': False, 'axes.spines.right': False,
                         'axes.grid': True, 'axes.axisbelow': True, 'grid.alpha': .28,
                         'font.size': 10.5, 'axes.titlesize': 11.5, 'figure.titlesize': 16})
    x = np.asarray([result['command_speed_m_s'] for result in results])
    labels = [f'{speed:.2f}' for speed in x]
    fig, ax = plt.subplots(figsize=(8.5, 5.2), layout='constrained')
    ax.plot(x, x, linestyle='--', color='0.48', linewidth=1.1, label='1:1 command reference')
    ax.plot(x, [r['actual_max_speed_m_s'] for r in results], 'o-', color=COLORS['blue'],
            label='Link6 peak speed magnitude')
    ax.plot(x, [r['push_direction_mean_speed_m_s'] for r in results], 's-', color=COLORS['gold'],
            label='Link6 mean +X velocity')
    ax.set(xscale='log', xlabel='Push command speed (m/s)', ylabel='Actual EE speed (m/s)',
           title='Command speed versus measured EE speed during forward Push')
    ax.set_xticks(x, labels)
    ax.legend(frameon=False)
    save(fig, '01_command_vs_actual_ee_speed.png')

    fig, axes = plt.subplots(2, 3, figsize=(12.5, 6.3), layout='constrained')
    for result, data, ax in zip(results, series, axes.flat):
        t0, end = result['push_command_start_s'], result['push_command_end_s']
        if end is None:
            ax.text(.5, .5, 'Push did not start', transform=ax.transAxes, ha='center')
            continue
        t = data['time_s'] - t0
        right = min(t[-1], end-t0+.12)
        select = (t >= -.025) & (t <= right+1e-10)
        ax.axvspan(0., end-t0, color=COLORS['blue'], alpha=.085, label='Forward command window')
        ax.plot(t[select], data['link6_speed_m_s'][select], color=COLORS['blue'], label='Speed magnitude')
        ax.plot(t[select], data['link6_vx_m_s'][select], color=COLORS['gold'], label='Signed +X velocity')
        ax.axvline(end-t0, color='0.45', linestyle=':', linewidth=1.)
        ax.set(xlim=(-.025, right), title=f"{result['command_speed_m_s']:.2f} m/s command")
    fig.supxlabel('Time relative to forward Push onset (s)')
    fig.supylabel('Link6 EE speed (m/s)')
    fig.suptitle('Measured EE speed before, during, and immediately after Push')
    axes.flat[0].legend(frameon=False, fontsize=8, loc='upper right')
    save(fig, '02_ee_speed_time_by_command.png')

    fig, axes = plt.subplots(6, 3, figsize=(12.2, 14.), layout='constrained')
    for result, data, row in zip(results, series, axes):
        t0, end = result['push_command_start_s'], result['push_command_end_s']
        if end is None:
            for ax in row:
                ax.text(.5, .5, 'Push did not start', transform=ax.transAxes, ha='center')
            continue
        t = data['time_s']-t0
        right = min(t[-1], end-t0+.12)
        select = (t >= -.025) & (t <= right+1e-10)
        i0 = np.argmin(np.abs(t))
        for axis, ax in zip('xyz', row):
            target = data[f'target_link6_{axis}_m']
            actual = data[f'link6_{axis}_m']
            origin = actual[i0]
            ax.axvspan(0., end-t0, color=COLORS['blue'], alpha=.085)
            ax.plot(t[select], 1000.*(target[select]-origin), color=COLORS['gold'], linestyle='--',
                    label='Controller target')
            ax.plot(t[select], 1000.*(actual[select]-origin), color=COLORS['blue'], label='Measured')
            ax.axvline(end-t0, color='0.45', linestyle=':', linewidth=1.)
            ax.set_xlim(-.025, right)
            ax.ticklabel_format(axis='y', style='plain', useOffset=False)
            if axis == 'x':
                ax.set_ylabel(f"{result['command_speed_m_s']:.2f} m/s")
    for axis, ax in zip('XYZ', axes[0]):
        ax.set_title(f'World {axis} (mm)')
    axes[0, 0].legend(frameon=False, fontsize=8, loc='upper left')
    fig.suptitle('Controller target and measured link6 position')
    fig.supxlabel('Time relative to forward Push onset (s); position relative to link6 at onset')
    save(fig, '03_target_vs_actual_ee_position.png')

    for key, label, title, name in (
        ('final_J', 'Final J', 'Final Push score by command speed', '04_command_vs_final_J.png'),
        ('final_target_position_error_mm', 'Final XY target position error (mm)',
         'Final object target error by command speed', '05_command_vs_final_target_error.png'),
    ):
        fig, ax = plt.subplots(figsize=(8.5, 5.1), layout='constrained')
        values = [r[key] for r in results]
        ax.plot(x, [np.nan if v is None else v for v in values], 'o-', color=COLORS['blue'])
        for speed, value in zip(x, values):
            if value is None:
                ax.annotate('N/A', (speed, .04), xycoords=('data', 'axes fraction'),
                            xytext=(0, 5), textcoords='offset points', ha='center', color=COLORS['gold'])
            else:
                ax.annotate(f'{value:.3f}', (speed, value), xytext=(0, 9), textcoords='offset points',
                            ha='center', color=COLORS['blue'])
        ax.set(xscale='log', xlabel='Push command speed (m/s)', ylabel=label, title=title)
        if key == 'final_J':
            ax.set_ylim(-.04, 1.05)
        else:
            ax.margins(y=.22)
        ax.set_xticks(x, labels)
        save(fig, name)


def main():
    prior = [PRIOR / f'push_{speed}m_s' for speed in (3, 5, 7)]
    preflight = read(HERE / 'preflight.json')
    replays, results, series = [], [], []
    first = HERE / CASE_NAMES[SPEEDS[0]]
    for speed in SPEEDS:
        episode = HERE / CASE_NAMES[speed]
        check_initial(episode, [first, *prior])
        count, table, frames, reconstruction, times = restore_archive(episode)
        result, data = details(speed, episode, preflight, times)
        register_score_provider(episode)
        score_overlay = overlay(episode, read(episode / 'summary.json'), count, table)
        assert score_overlay is not None and '70 / ' in score_overlay[1]
        if result['final_J'] is not None:
            assert score_overlay[1].splitlines()[-1] == f"{result['final_J']:.11g}"
        replays.append(dict(episode=str(episode), frames=frames, max_flex_coordinate_error_m=reconstruction,
                            existing_viewer_labels=score_overlay[0], existing_viewer_values=score_overlay[1]))
        results.append(result)
        series.append(data)
    plotting(results, series)
    with (HERE / 'p1_results.csv').open('w', newline='') as stream:
        writer = csv.DictWriter(stream, list(results[0]))
        writer.writeheader()
        for result in results:
            writer.writerow({k: json.dumps(v) if isinstance(v, (dict, list)) else v
                             for k, v in result.items()})
    old_metrics = read(PRIOR / 'pilot_metrics.json')
    write_json(HERE / 'p1_results.json',
               dict(protocol=METADATA, runs=results, past_sparse_velocity_measurements=old_metrics))
    write_json(HERE / 'verification.json',
               dict(attempt_count=len(list(HERE.glob('*.attempt.json'))), expected_speed_count=len(SPEEDS),
                    normalized_initial_scene_and_referenced_mesh_bytes='identical across P1 and prior 3/5/7',
                    initial_layout_scene_config_calibration='identical across P1 and prior 3/5/7',
                    initial_state_integration_qpos_qvel_ctrl_time='exactly identical across P1 and prior 3/5/7',
                    new_physics_steps_in_analysis=0, native_replays=replays, figure_count=5))
    print(json.dumps([{k: r[k] for k in list(r)[:8]} for r in results], indent=2))


if __name__ == '__main__':
    main()
