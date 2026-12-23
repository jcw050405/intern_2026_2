"""One authorized seven-case pilot; no retries, no research-source edits."""
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import time

OUT = Path(__file__).resolve().parent
ROOT = OUT.parents[1]
BASE = ROOT / 'validation/failure_evaluation_20261103T201659'
SALT = ROOT / 'data_collection/saltelli_20261103T205659'
CASES = [
    ('P01', 'lift', .010, .4, .1),
    ('P02', 'lift', .200, 1., 1.),
    ('P03', 'lift', .200, .4, 1.),
    ('P04', 'push', .010, 1., .1),
    ('P05', 'push', .200, .4, .1),
    ('P06', 'insertion', .010, .4, 1.),
    ('P07', 'insertion', .200, 1., .1),
]


def digest(p):
    h = hashlib.sha256()
    with p.open('rb') as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b''):
            h.update(chunk)
    return h.hexdigest()


def write_new(p, value):
    with p.open('x') as stream:
        json.dump(value, stream, indent=2, allow_nan=False)


def call(command, log):
    start = time.monotonic()
    with log.open('x') as stream:
        code = subprocess.run(command, cwd=ROOT, stdout=stream,
                              stderr=subprocess.STDOUT,
                              env={**os.environ, 'PYTHONDONTWRITEBYTECODE': '1'}).returncode
    return dict(command=command, returncode=code,
                wall_seconds=time.monotonic() - start, log=str(log))


def main():
    # This wrapper itself is the only file allowed before first launch.
    if set(p.name for p in OUT.iterdir()) != {'run_7cases.py'}:
        raise RuntimeError('Output collision: refuse launch or automatic resume')
    for sid, *_ in CASES:
        if (OUT / sid).exists():
            raise RuntimeError('Case output collision: ' + sid)
    sources = [*sorted((ROOT / 'minimal_scene').glob('*.py')),
               *sorted((ROOT / 'minimal_scene/config').glob('*.json')),
               ROOT / 'robot_models/mujoco_menagerie/agilex_piper/piper.xml']
    protected = [*sources,
                 *sorted(p for p in BASE.rglob('*') if p.is_file()),
                 *sorted(p for p in SALT.rglob('*') if p.is_file()
                         and 'sampler_packages' not in p.relative_to(SALT).parts)]
    before = {str(p.relative_to(ROOT)): digest(p) for p in protected}
    write_new(OUT / 'protected_hashes_before.json', before)
    for folder in ['inputs', 'logs', 'calibrations', 'source_frozen']:
        (OUT / folder).mkdir()
    for p in sources:
        dest = OUT / 'source_frozen' / p.relative_to(ROOT)
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(p, dest)
    manifest = dict(
        scope='Exactly seven Task invocations; calibration uses existing max_trials=3 procedure. No retries.',
        source_hashes={str(p.relative_to(ROOT)): before[str(p.relative_to(ROOT))] for p in sources},
        baseline=str(BASE), python=sys.executable, headless=True,
        cases=[dict(id=sid, task=t, mass_g=m * 1000, mass_kg=m,
                    target_keff_N_mm=k, mu_table=mu) for sid, t, m, k, mu in CASES],
        calibration_protocol='Existing material_calibration.py; up to three internal E-fit trials, not Task reruns',
        simulation_rng='Existing deterministic runner unchanged; no new RNG')
    write_new(OUT / 'manifest.json', manifest)
    calibration_paths = {}
    executions = []
    try:
        # Complete all required calibrations before any Task episode.
        for mass, stiffness in dict.fromkeys((m, k) for _, _, m, k, _ in CASES):
            name = f'm{int(mass * 1000):03d}g_k{stiffness:.1f}'
            dest = OUT / 'calibrations' / name
            cmd = [sys.executable, '-B', str(ROOT / 'minimal_scene/material_calibration.py'),
                   '--object', 'squishy', '--mass-kg', str(mass), '--keff', str(stiffness),
                   '--output', str(dest)]
            print('CALIBRATION_START', name, flush=True)
            result = call(cmd, OUT / 'logs' / (name + '.log'))
            executions.append(result)
            calfile = dest / 'calibration.json'
            cal = json.loads(calfile.read_text()) if calfile.exists() else {}
            print('CALIBRATION_END', name, result['returncode'], cal.get('status'),
                  cal.get('keff_N_mm'), flush=True)
            if result['returncode'] or cal.get('status') != 'virtual_calibrated':
                raise RuntimeError('Calibration prerequisite failed; no retuning/retry: ' + name)
            calibration_paths[mass, stiffness] = calfile
        for sid, task, mass, stiffness, mu in CASES:
            config = json.loads((BASE / task / 'configuration.json').read_text())
            config['properties'] = dict(mass_kg=mass, keff_N_mm=stiffness, mu_table=mu)
            config['calibration'] = str(calibration_paths[mass, stiffness])
            cfg = OUT / 'inputs' / (sid + '.json')
            write_new(cfg, config)
            cmd = [sys.executable, '-B', str(ROOT / 'minimal_scene/research_tasks.py'),
                   '--task', task, '--config', str(cfg), '--output', str(OUT / sid)]
            print('TASK_START', sid, task, mass, stiffness, mu, flush=True)
            result = call(cmd, OUT / 'logs' / (sid + '.log'))
            result.update(id=sid, task=task)
            executions.append(result)
            summaryfile = OUT / sid / 'summary.json'
            summary = json.loads(summaryfile.read_text()) if summaryfile.exists() else {}
            print('TASK_END', sid, result['returncode'], summary.get('status'),
                  summary.get('simulated_seconds'), summary.get('J'), flush=True)
            # Recorded Task failures do not trigger retries or parameter changes.
            # Missing episode output indicates an infrastructure/preparation problem.
            if not summaryfile.exists():
                raise RuntimeError('Missing episode summary; stop without retry: ' + sid)
        return 0
    finally:
        changed = [name for name, value in before.items()
                   if not (ROOT / name).is_file() or digest(ROOT / name) != value]
        write_new(OUT / 'execution.json', executions)
        write_new(OUT / 'preservation.json', dict(
            changed_protected_files=changed, protected_file_count=len(before),
            task_invocations=sum('id' in item for item in executions),
            expected_task_invocations=7, retries=0))
        print('PROTECTED_FILES_CHANGED', changed, flush=True)


if __name__ == '__main__':
    raise SystemExit(main())
