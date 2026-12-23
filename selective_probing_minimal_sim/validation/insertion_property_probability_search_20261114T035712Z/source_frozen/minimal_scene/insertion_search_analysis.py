"""Read-only engineering diagnostics for bounded Insertion searches.

Scores, grasp establishment, and a completed physical carrying path are separate
facts. Contact loss is reported here; this module never controls the simulation.
Only small metric tables and selected trajectory fields are read, never contacts.
"""
import csv
from contextlib import nullcontext
import json
import math
from pathlib import Path

import numpy as np


CARRY_PHASES = {'lift', 'transport', 'tilt', 'align', 'insert', 'tilt_return'}


def _number(value):
    try:
        value = float(value)
        return value if math.isfinite(value) else None
    except (TypeError, ValueError):
        return None


def _read(path, default=None):
    return json.loads(path.read_text()) if path.exists() else default


def _positive(row, key):
    return (_number(row.get(key)) or 0.) > 0.


def _bilateral(row):
    return all(_positive(row, key) for key in (
        'finger7_contacts_current', 'finger8_contacts_current',
        'finger7_normal_N', 'finger8_normal_N'))


def _zyx(matrix):
    """Intrinsic ZYX Euler [yaw, pitch, roll], degrees, with roll=0 at lock."""
    r = np.asarray(matrix, dtype=float)
    pitch = math.asin(float(np.clip(-r[2, 0], -1., 1.)))
    if abs(math.cos(pitch)) > 1e-8:
        yaw, roll = math.atan2(r[1, 0], r[0, 0]), math.atan2(r[2, 1], r[2, 2])
    else:
        yaw, roll = math.atan2(-r[0, 1], r[1, 1]), 0.
    return [math.degrees(a) for a in (yaw, pitch, roll)]


def _gate_cause(episode, events, reason):
    gates = [e.get('gate', {}) for e in events if 'gate' in e]
    for path in sorted(episode.glob('path_*.json')):
        record = _read(path, {})
        if 'gate' in record:
            gates.append(record['gate'])
    nominal = _read(episode / 'geometry_gate.json', {})
    if nominal:
        gates.append(nominal)
    failed = [g for g in gates if g.get('pass') is False]
    # Preserve the actual evidence: distances alone do not prove a collision.
    evidence = failed[-1] if failed else None
    if evidence:
        if (_number(evidence.get('min_robot_table_distance_m')) or 0.) < 0:
            return 'robot_table', evidence
        if evidence.get('first_self_collision'):
            return 'self_collision', evidence
        if evidence.get('first_fixture_collision'):
            collision = evidence['first_fixture_collision']
            tool = str(collision.get('robot_geom', '')).startswith(('link7_', 'link8_'))
            return 'tool_fixture' if tool else 'robot_fixture', evidence
        if evidence.get('robot_table_collision'):
            return 'robot_table', evidence
    text = (reason or '').lower()
    cause = next((label for token, label in (
        ('robot_table', 'robot_table'), ('table', 'table'),
        ('self', 'self_collision'), ('tool_fixture', 'tool_fixture'),
        ('robot_fixture', 'robot_fixture'), ('fixture', 'fixture'),
        ('bilateral', 'bilateral_contact'), ('contact', 'contact'),
        ('ik', 'ik')) if token in text), None)
    return cause, evidence


def analyze_episode(episode_path, row_result=None):
    """Return JSON-serializable evidence without interpreting J=None as zero.

    A: valid evaluation and observed normal grasp/carry/insert path.
    B: valid zero score after established grasp, with physical path failure.
    C: grasp not established at the selected height, even if score is valid.
    D: null evaluation, geometry/IK/numerical/physical stop, or missing evidence.
    `task_success` means a positive valid score, not research validation.
    """
    episode = Path(episode_path)
    summary = _read(episode / 'summary.json', {})
    if row_result:
        summary = {**row_result, **summary}
    action_record = _read(episode / 'action.json', {})
    configuration = _read(episode / 'configuration.json', {})
    action = action_record.get('action', configuration.get('actions', {}).get('insertion', configuration.get('action', action_record)))
    events = [json.loads(line) for line in (episode / 'events.jsonl').read_text().splitlines()
              if line.strip()] if (episode / 'events.jsonl').exists() else []
    with (episode / 'metrics.csv').open(newline='') if (episode / 'metrics.csv').exists() else nullcontext(None) as stream:
        rows = list(csv.DictReader(stream)) if stream is not None else []
    phase_end = summary.get('phase_end', {})
    if not rows:
        rows = list(phase_end.values())
    phases = {r.get('phase') for r in rows} | {e.get('phase') for e in events if e.get('type') == 'phase_enter'}
    settle_rows = [r for r in rows if r.get('phase') == 'grasp_settle']
    settle = phase_end.get('grasp_settle') or (settle_rows[-1] if settle_rows else {})
    real_grasp = _bilateral(settle)
    normal_values = [_number(settle.get(f'finger{i}_normal_N')) for i in (7, 8)]
    carry_rows = [r for r in rows if r.get('phase') in CARRY_PHASES]
    bilateral_rows = [r for r in carry_rows if _bilateral(r)]
    losses = [r for r in carry_rows if not _bilateral(r)] if real_grasp else []
    settle_z = _number(settle.get('center_z_m'))
    heights = [_number(r.get('center_z_m')) for r in bilateral_rows]
    heights = [z for z in heights if z is not None]
    center_lift = max(heights) - settle_z if heights and settle_z is not None else None
    rel0 = [_number(settle.get(f'relative_{axis}_m')) for axis in 'xyz']
    slips = []
    if all(v is not None for v in rel0):
        for row in carry_rows:
            rel = [_number(row.get(f'relative_{axis}_m')) for axis in 'xyz']
            if all(v is not None for v in rel):
                slips.append(float(np.linalg.norm(np.asarray(rel) - rel0)))
    # At least two sampled positive bilateral contacts while the object has
    # actually risen >10 mm. Relative slip remains reported evidence, with no
    # invented material-dependent slip acceptance threshold.
    real_carry = bool(real_grasp and len(bilateral_rows) >= 2 and center_lift is not None and center_lift > .01)
    insert_entered = 'insert' in phases
    transport_entered = 'transport' in phases
    J = _number(summary.get('J', summary.get('J_Insertion')))
    score_valid = bool(summary.get('score_valid') and summary.get('evaluation_complete')
                       and summary.get('numerically_valid') and J is not None)
    normal_path = bool(real_grasp and real_carry and transport_entered and insert_entered and not losses)
    path_resolved = bool(score_valid and normal_path)
    reason = summary.get('recovery_stop_reason') or summary.get('failure_reason') or summary.get('error')
    if not reason and summary.get('status') not in ('completed', None):
        reason = summary.get('engineering_result')
    error_events = [e for e in events if e.get('type') in (
        'physical_stop', 'physical_failure', 'execution_error', 'numerical_invalid')]
    error_phase = error_events[-1].get('phase') if error_events else (summary.get('termination_phase') if reason else None)
    if error_events and not reason:
        reason = error_events[-1].get('reason') or error_events[-1].get('error')
    observed_error_phase = error_phase
    # A gate fails before phase_enter, so its attempted phase can differ from
    # the observed current phase. Both are retained.
    for prefix in ('geometry_blocked_', 'actual_path_geometry_blocked_'):
        if isinstance(reason, str) and reason.startswith(prefix):
            error_phase = reason[len(prefix):]
    blocked = summary.get('status') in {'geometry_blocked', 'execution_error', 'numerical_invalid', 'physical_stop', 'aborted'}
    if blocked or not score_valid:
        category = 'C' if not blocked and settle and not real_grasp else 'D'
    elif not real_grasp:
        category = 'C'
    elif path_resolved:
        category = 'A'
    elif J == 0.:
        category = 'B'
    else:
        category = 'D'
    if reason is None and not path_resolved:
        reason = ('grasp_not_established_at_selected_height' if not real_grasp else
                  'established_grasp_lost_during_carry_or_insert' if losses else
                  'actual_carry_not_demonstrated' if not real_carry else
                  'insert_phase_not_entered' if not insert_entered else 'score_not_valid')
    gate_cause, gate_evidence = _gate_cause(episode, events, reason)
    error_kind = summary.get('error_kind')
    if error_kind is None and category != 'A':
        error_kind = ('geometry' if summary.get('status') == 'geometry_blocked' else
                      'numerical' if summary.get('status') == 'numerical_invalid' else
                      'grasp_not_established' if category == 'C' else
                      'physical_failure' if category == 'B' else 'physical_stop' if blocked else 'incomplete_evidence')
    descent = _read(episode / 'insertion_descent.json', {})
    signed_actual = None
    insert_rows = [r for r in rows if r.get('phase') == 'insert']
    zs = [_number(r.get('wrist_z_m', r.get('actual_wrist_z_m'))) for r in insert_rows]
    zs = [z for z in zs if z is not None]
    previous = next((r for r in reversed(rows[:rows.index(insert_rows[0])])
                     if _number(r.get('wrist_z_m', r.get('actual_wrist_z_m'))) is not None), None) if insert_rows else None
    origin = _number(previous.get('wrist_z_m', previous.get('actual_wrist_z_m'))) if previous else None
    if zs:
        signed_actual = zs[-1] - (origin if origin is not None else zs[0])
    pose = dict(final_matrix=None, final_zyx_deg=None, max_sampled_rotation_deg=None,
                matrix_reference='object_fit_R: rotation from initial reference configuration')
    rotations = [_number(r.get('object_rotation_from_initial_rad')) for r in rows]
    rotations = [v for v in rotations if v is not None]
    if rotations:
        pose['max_sampled_rotation_deg'] = math.degrees(max(rotations))
    trajectory = episode / 'trajectory.npz'
    if trajectory.exists():
        # NPZ is lazy: do not decompress flex vertices, velocities, or contacts.
        with np.load(trajectory, allow_pickle=False) as arrays:
            if 'object_fit_R' in arrays.files:
                matrices = arrays['object_fit_R']
                if len(matrices) and np.isfinite(matrices).all():
                    pose['final_matrix'] = matrices[-1].tolist()
                    pose['final_zyx_deg'] = _zyx(matrices[-1])
                    angles = np.arccos(np.clip((np.trace(matrices, axis1=-2, axis2=-1) - 1.) / 2., -1., 1.))
                    pose['max_sampled_rotation_deg'] = math.degrees(float(angles.max()))
    final = rows[-1] if rows else {}
    return dict(
        schema_version=1, episode_path=str(episode), category=category,
        status=summary.get('status'), J=J, score_valid=score_valid,
        evaluation_complete=summary.get('evaluation_complete'), numerically_valid=summary.get('numerically_valid'),
        null_resolved=score_valid, path_resolved=path_resolved,
        task_success=bool(score_valid and J > 0.), real_grasp=real_grasp, real_carry=real_carry,
        transport_entered=transport_entered, insert_entered=insert_entered,
        inputs=dict(height_ratio=action.get('height_ratio'), grip_force_N=action.get('grip_force_N'),
                    tilt_deg=action.get('tilt_deg'), requested_descent_scale=descent.get('requested_scale')),
        grip=dict(bilateral_at_settle=real_grasp, positive_normals_at_settle=all(v is not None and v > 0 for v in normal_values),
                  force_settled=summary.get('force_settled'), normal_sum_N=sum(normal_values) if all(v is not None for v in normal_values) else None,
                  carry_contact_samples=len(bilateral_rows), carry_samples=len(carry_rows),
                  carry_contact_fraction=len(bilateral_rows) / len(carry_rows) if carry_rows else None,
                  established_then_loss=bool(losses), first_loss_phase=losses[0].get('phase') if losses else None,
                  center_lift_m=center_lift, max_relative_slip_m=max(slips) if slips else None,
                  loss_is_diagnostic_only=True),
        descent=dict(baseline_signed_descent_m=descent.get('baseline_signed_descent_m'),
                     requested_scale=descent.get('requested_scale'), commanded_signed_descent_m=descent.get('commanded_signed_descent_m'),
                     actual_insert_signed_descent_m=signed_actual,
                     origin=descent.get('origin_world_m', descent.get('origin')),
                     target=descent.get('target_world_m', descent.get('target')),
                     unavailable_reason=None if descent else 'insertion descent was not planned or descent log unavailable',
                     actual_reference='last pre-insert metric to last insert metric' if origin is not None else 'first to last insert metric; pre-insert origin unavailable'),
        final_depth=dict(evaluated_m=_number(summary.get('evaluated_depth_m')),
                         left_m=_number(summary.get('evaluated_left_depth_m', final.get('left_depth_m'))),
                         right_m=_number(summary.get('evaluated_right_depth_m', final.get('right_depth_m'))),
                         effective_m=_number(final.get('effective_depth_m'))),
        actual_cal=dict(properties=configuration.get('properties'), calibration_path=configuration.get('calibration'),
                        mass_verification=summary.get('mass_verification'), reporting_only=True),
        pose=pose, error_kind=error_kind, reason=reason, error_phase=error_phase,
        observed_error_phase=observed_error_phase,
        gate_cause=gate_cause, gate_evidence=gate_evidence,
        return_status=summary.get('joint6_return', {}).get('status'),
        replay_possible=bool(trajectory.exists() and (episode / 'scene.xml').exists()),
    )
