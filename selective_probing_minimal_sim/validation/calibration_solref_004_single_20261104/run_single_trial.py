"""Exactly one existing compression_trial call; observational tracing only."""
import csv
import difflib
import hashlib
import json
from pathlib import Path
import sys
import time
import traceback

import numpy as np

OUT = Path(__file__).resolve().parent
ROOT = OUT.parents[1]
SOURCE = ROOT / 'minimal_scene/material_calibration.py'
BASE = ROOT / 'validation/extreme_pilot_7cases_20261104/calibrations/m010g_k0.4'
sys.path.insert(0, str(ROOT / 'minimal_scene'))
import material_calibration as calibration


def write_new(path, value):
    with path.open('x') as stream:
        json.dump(value, stream, indent=2, allow_nan=False)


def main():
    if (OUT / 'trial_00').exists() or (OUT / 'result.json').exists():
        raise RuntimeError('Output collision; no retry or overwrite')
    before = (OUT / 'source_before/material_calibration.py').read_text()
    after = SOURCE.read_text()
    expected = before.replace("priority='1',solref='.02 1'", "priority='1',solref='.004 1'")
    if after != expected or before == after:
        raise RuntimeError('Source differs beyond the authorized plate solref change')
    (OUT / 'source_after').mkdir()
    (OUT / 'source_after/material_calibration.py').write_text(after)
    with (OUT / 'changes.patch').open('x') as stream:
        stream.writelines(difflib.unified_diff(before.splitlines(True), after.splitlines(True),
                                             fromfile='before/material_calibration.py',
                                             tofile='after/material_calibration.py'))
    failure = json.loads((BASE / 'trial_00/failure.json').read_text())
    profile = failure['profile']
    young = failure['young_pa']
    source_digest = hashlib.sha256(SOURCE.read_bytes()).hexdigest()
    write_new(OUT / 'manifest.json', dict(
        baseline=str(BASE), mass_kg=profile['mass_kg'], target_keff_N_mm=.4,
        initial_young_pa=young, plate_solref=[.004, 1.],
        timestep_s=.0005, gap_speed_m_s=.002, task_runs=0,
        compression_trial_calls=1, automatic_E_updates=0,
        source_sha256=source_digest,
        diagnostics='sys.settrace reads existing post-position scratch at each original persist line; no live-state writes',
        baseline_pose_metrics='Unavailable in original trial; new metrics cannot be compared retrospectively'))
    rows = []
    arrays = []
    contact_stream = (OUT / 'diagnostic_contacts.jsonl').open('x')
    row_stream = (OUT / 'diagnostic_rows.jsonl').open('x')
    # Observe the unchanged existing row-persistence point; do not call physics here.
    lines = after.splitlines()
    persist_line = next(i + 1 for i, line in enumerate(lines) if line.strip() == 'persist(rows[-1])')

    def observe(frame, event, arg):
        if event != 'line' or frame.f_lineno != persist_line:
            return observe
        loc = frame.f_locals
        m, d, scratch = loc['m'], loc['d'], loc['s']
        vertices, reference, band = loc['vertices'], loc['reference'], loc['band']
        mass = m.body_mass[m.flex_vertbodyid]
        center = np.average(vertices, axis=0, weights=mass)
        ref_center = np.average(reference, axis=0, weights=mass)
        a = reference - reference.mean(axis=0)
        b = vertices - vertices.mean(axis=0)
        u, _, vt = np.linalg.svd(a.T @ b)
        sign = np.eye(3)
        sign[2, 2] = np.linalg.det(vt.T @ u.T)
        rotation = vt.T @ sign @ u.T
        angle = float(np.arccos(np.clip((np.trace(rotation) - 1) / 2, -1, 1)))
        residual = float(np.sqrt(np.mean(np.sum((a @ rotation.T - b) ** 2, axis=1))))
        pads = loc['padids']
        positions = scratch.geom_xpos[pads].copy()
        footprint_counts = []
        footprint_totals = []
        for j, gid in enumerate(pads):
            face = band & np.isclose(reference[:, 1], reference[:, 1].min() if j == 0 else reference[:, 1].max())
            local = (vertices[face] - scratch.geom_xpos[gid]) @ scratch.geom_xmat[gid].reshape(3, 3)
            inside = (np.abs(local[:, 0]) + m.flex_radius[0] <= m.geom_size[gid, 0]) & (np.abs(local[:, 2]) + m.flex_radius[0] <= m.geom_size[gid, 2])
            footprint_counts.append(int(inside.sum()))
            footprint_totals.append(int(face.sum()))
        contacts = []
        for c in d.contact:
            contacts.append(dict(geom_ids=c.geom.tolist(), flex_ids=c.flex.tolist(),
                                 position_world_m=c.pos.tolist(), dist_m=float(c.dist),
                                 solref=c.solref.tolist(), solimp=c.solimp.tolist(),
                                 friction=c.friction.tolist(), exclude=int(c.exclude)))
        row = dict(time_state_s=float(d.time), time_force_s=float(d.time - m.opt.timestep),
                   actual_pad_positions_m=positions.tolist(),
                   actual_inner_gap_m=float(positions[1, 1] - positions[0, 1] - sum(m.geom_size[gid, 1] for gid in pads)),
                   object_center_m=center.tolist(), center_displacement_m=(center - ref_center).tolist(),
                   rigid_fit_rotation=rotation.tolist(), rigid_fit_angle_deg=float(np.degrees(angle)),
                   rigid_fit_residual_m=residual,
                   initial_face_vertices_inside_pad_projection=footprint_counts,
                   initial_face_vertices_total=footprint_totals,
                   warning_counters=d.warning.number.tolist(), qpos_finite=bool(np.isfinite(d.qpos).all()),
                   qvel_finite=bool(np.isfinite(d.qvel).all()),
                   footprint_definition='Initial band y-face material vertices; x/z pad footprint including flex radius; not proof of continuous contact')
        rows.append(row)
        arrays.append(dict(time_s=float(d.time), vertices=vertices.copy(), qpos=d.qpos.copy(),
                           qvel=d.qvel.copy(), pad_pos=positions, center=center, object_fit_R=rotation))
        row_stream.write(json.dumps(row, allow_nan=False) + '\n')
        contact_stream.write(json.dumps(dict(time_force_s=float(d.time - m.opt.timestep), contacts=contacts), allow_nan=False) + '\n')
        return observe

    def trace(frame, event, arg):
        if frame.f_code.co_filename == str(SOURCE) and frame.f_code.co_name == '_compression_trial':
            return observe
        return None

    result = dict(status='started', compression_trial_calls=1, automatic_E_updates=0)
    start = time.monotonic()
    try:
        sys.settrace(trace)
        fit = calibration.compression_trial(profile, young, OUT / 'trial_00')
        result.update(status='single_trial_fit_available', fit=fit)
    except Exception as exc:
        result.update(status='numerical_invalid' if isinstance(exc, FloatingPointError) else 'trial_failed',
                      error=repr(exc), traceback=traceback.format_exc())
    finally:
        sys.settrace(None)
        row_stream.close()
        contact_stream.close()
        result.update(wall_seconds=time.monotonic() - start, diagnostic_frames=len(rows))
        if arrays:
            np.savez_compressed(OUT / 'diagnostic_trajectory.npz',
                                **{key: np.stack([r[key] for r in arrays]) for key in arrays[0]})
        hashes = json.loads((OUT / 'protected_hashes_before.json').read_text())
        changed = [p for p, h in hashes.items() if hashlib.sha256((ROOT / p).read_bytes()).hexdigest() != h]
        result['changed_protected_files'] = changed
        result['only_authorized_source_changed'] = changed == ['minimal_scene/material_calibration.py']
        result['source_sha256_after_run'] = hashlib.sha256(SOURCE.read_bytes()).hexdigest()
        write_new(OUT / 'result.json', result)
        print(json.dumps(result, indent=2), flush=True)
    return int(result['status'] != 'single_trial_fit_available')


if __name__ == '__main__':
    raise SystemExit(main())
