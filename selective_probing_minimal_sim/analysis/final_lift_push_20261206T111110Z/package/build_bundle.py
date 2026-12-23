"""Freeze and verify the transfer bundle once the new Push fit is ready."""
import argparse
from dataclasses import asdict
from datetime import UTC, datetime
import json
import os
from pathlib import Path
import platform
import shlex
import shutil
import subprocess
import sys
import tarfile
from tempfile import TemporaryDirectory

import numpy as np

from selector_api import (
    CONDITIONS, CORE_HASHES, DEFAULT_SEED, SETTINGS, TASKS, FrozenCheckpoint, base, read_record,
)

STAGING = Path(__file__).resolve().parent
PROJECT = STAGING.parents[2]
BUNDLE = 'lift_push_selector_final_20261206T111110Z'
DEPLOYMENT = PROJECT/'deployment'
LIFT = PROJECT/'validation/lift_hurdle_push_20261206T081004Z/lift'
LIFT_C2_SOURCE = PROJECT/'analysis/new_mlp_selection_20261124T111340Z/c2_selection.json'
FILES = (
    'selector_api.py', 'run_selector.py', 'verify_bundle.py', 'requirements.txt',
    '_lift_push_core/__init__.py', *CORE_HASHES,
)
MIDPOINT = {'mass_kg': .105, 'keff_N_mm': .65, 'mu_table': .55}


def write_json(path, value):
    with path.open('x', encoding='utf-8') as stream:
        json.dump(value, stream, ensure_ascii=False, indent=2, allow_nan=False)
        stream.write('\n')


def source_record(path):
    path = path.resolve()
    return dict(path=str(path.relative_to(PROJECT) if path.is_relative_to(PROJECT) else path),
                sha256=base.sha256(path), bytes=path.stat().st_size)


def copy_checked(source, target):
    target.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(source, target)
    digest = base.sha256(source)
    if base.sha256(target) != digest:
        raise ValueError(f'Copied file differs from {source}')
    return digest


def load_c2(path):
    upstream = read_record(path)
    records = {'push': upstream.get('push', upstream)}
    lift_source = path if 'lift' in upstream else LIFT_C2_SOURCE
    records['lift'] = read_record(lift_source)['lift']
    if (any(not isinstance(record, dict) for record in records.values())
            or records['lift'].get('selected_C2_property') != 'mass_kg'
            or records['push'].get('selected_C2_property') not in MIDPOINT):
        raise ValueError('Expected confirmed Lift mass and the new Push ST property')
    provenance = {'lift': source_record(lift_source), 'push': source_record(path)}
    return records, provenance


def copy_model(bundle, task, checkpoint, normalization, training, c2):
    frozen = FrozenCheckpoint(task, checkpoint, normalization)
    fitted = read_record(training)
    digest = base.sha256(checkpoint)
    if fitted.get('sha256') != digest:
        raise ValueError(f'{task} final checkpoint SHA-256 disagrees with training metadata')
    if list(frozen.architecture) != fitted.get('architecture'):
        raise ValueError(f'{task} checkpoint architecture disagrees with training metadata')
    if task == 'lift':
        if frozen.name != 'B' or fitted['training_metrics']['n'] != 1024:
            raise ValueError('Expected the full-data final Lift Hurdle refit')
        version = 'lift_hurdle_final_20261206T081004Z'
    else:
        version = fitted.get('version')
        if (version != 'push_final_20261206T111110Z' or fitted.get('model') != frozen.name
                or fitted.get('training_rows') != 1024 or fitted.get('c2') != c2
                or not fitted.get('source_sha256')):
            raise ValueError('Expected the final Push refit on all 1024 new rows with the new C2 property')

    files = {'checkpoint': checkpoint, 'normalization': normalization, 'training': training}
    paths = dict(checkpoint=f'models/{task}/{checkpoint.name}', normalization=f'models/{task}/normalization.json',
                 training=f'models/{task}/final_training.json')
    hashes = {paths[key]: copy_checked(source, bundle/paths[key]) for key, source in files.items()}
    if hashes[paths['checkpoint']] != digest:
        raise ValueError(f'{task} checkpoint changed while packaging')
    return dict(
        **paths, name=frozen.name, model_version=version, checkpoint_sha256=digest,
        architecture=list(frozen.architecture), score_version=frozen.normalization.get('data_score_version'),
        score_normalization=frozen.normalization['formula'], training_rows=1024,
        sha256=hashes, provenance={key: source_record(source) for key, source in files.items()},
    )


def write_readme(bundle, c2, push_family, cases):
    commands = []
    for case in cases:
        inputs = json.dumps(case['input_estimates'], separators=(',', ':'))
        commands.append(shlex.join([
            'python3', '-B', 'run_selector.py', '--task', case['task'], '--condition', case['condition'],
            '--estimates', inputs, '--seed', str(DEFAULT_SEED),
        ]))
    replacements = {
        '@BUNDLE@': BUNDLE, '@PUSH_MODEL@': push_family, '@PUSH_C2@': c2,
        '@PUSH_C2_VALUE@': str(MIDPOINT[c2]), '@PYTHON@': platform.python_version(),
        '@NUMPY@': np.__version__, '@COMMANDS@': '\n'.join(commands),
    }
    readme = (STAGING/'README.template.md').read_text(encoding='utf-8')
    for key, value in replacements.items():
        readme = readme.replace(key, value)
    (bundle/'README.md').write_text(readme, encoding='utf-8')


def assemble(bundle, args):
    for relative in FILES:
        digest = copy_checked(STAGING/relative, bundle/relative)
        if relative in CORE_HASHES and digest != CORE_HASHES[relative]:
            raise ValueError(f'Reused numerical source SHA-256 mismatch for {relative}')
    records, c2_provenance = load_c2(args.push_c2)
    c2s = {task: records[task]['selected_C2_property'] for task in TASKS}
    models = {
        'lift': copy_model(bundle, 'lift', LIFT/'lift_hurdle_final.npz', LIFT/'normalization.json',
                           LIFT/'final_training.json', c2s['lift']),
        'push': copy_model(bundle, 'push', args.push_checkpoint, args.push_normalization, args.push_training, c2s['push']),
    }
    write_json(bundle/'c2_selection.json', records)
    cases = [
        dict(task=task, condition=condition,
             input_estimates=({'C0': {}, 'C1': MIDPOINT, 'C2': {c2s[task]: MIDPOINT[c2s[task]]}}[condition]))
        for task in TASKS for condition in CONDITIONS
    ]
    write_json(bundle/'reference_cases.json', cases)
    write_json(bundle/'bundle_info.json', dict(
        package_version=BUNDLE, built_at_utc=datetime.now(UTC).isoformat(), models=models,
        c2=c2s, c2_provenance=c2_provenance, core_sha256=CORE_HASHES,
        c2_selection_sha256=base.sha256(bundle/'c2_selection.json'),
        builder_environment=dict(python=platform.python_version(), numpy=np.__version__),
        requirements=dict(python='>=3.12', numpy=(bundle/'requirements.txt').read_text(encoding='utf-8').strip()),
        optimizer=dict(**asdict(SETTINGS), seed=DEFAULT_SEED, property_grid_points=10,
                       endpoints_included=True, weighting='equal', combinations=dict(C0=1000,C1=1,C2=100)),
    ))
    write_readme(bundle, c2s['push'], models['push']['name'], cases)
    files = sorted(path for path in bundle.rglob('*') if path.is_file())
    (bundle/'SHA256SUMS').write_text(
        ''.join(f'{base.sha256(path)}  {path.relative_to(bundle)}\n' for path in files),
        encoding='utf-8',
    )


def verify_relocated(archive):
    with TemporaryDirectory(prefix='lift_push_selector_extract_') as temp:
        with tarfile.open(archive, 'r:gz') as stream:
            stream.extractall(temp, filter='data')
        relocated = Path(temp)/BUNDLE
        environment = {key: value for key, value in os.environ.items() if not key.startswith('PYTHON')}
        environment.update(PYTHONNOUSERSITE='1', OPENBLAS_NUM_THREADS='1', OMP_NUM_THREADS='1')
        result = subprocess.run([sys.executable, '-B', 'verify_bundle.py'], cwd=relocated, env=environment,
                                capture_output=True, text=True)
        if result.returncode:
            raise RuntimeError(f'Relocated CLI verification failed with exit {result.returncode}\n{result.stderr}')
        verification = json.loads(result.stdout)
        if not verification['passed'] or verification['valid_selections'] != 6:
            raise ValueError('Expected one successful action selection per task and condition')
        return verification | {'archive': archive.name, 'archive_sha256': base.sha256(archive)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--push-checkpoint', required=True, type=Path)
    parser.add_argument('--push-normalization', required=True, type=Path)
    parser.add_argument('--push-training', required=True, type=Path)
    parser.add_argument('--push-c2', required=True, type=Path)
    args = parser.parse_args()
    names = (BUNDLE, BUNDLE+'.tar.gz', BUNDLE+'.tar.gz.sha256', BUNDLE+'.relocation_verification.json')
    for name in names:
        if (DEPLOYMENT/name).exists():
            raise FileExistsError(DEPLOYMENT/name)
    with TemporaryDirectory(prefix=f'.{BUNDLE}_', dir=DEPLOYMENT) as temp:
        temp = Path(temp)
        bundle, archive, checksum, verification = [temp/name for name in names]
        bundle.mkdir()
        assemble(bundle, args)
        with tarfile.open(archive, 'x:gz') as stream:
            stream.add(bundle, arcname=BUNDLE)
        checksum.write_text(f'{base.sha256(archive)}  {archive.name}\n', encoding='utf-8')
        record = verify_relocated(archive)
        write_json(verification, record)
        for name in names:
            (temp/name).rename(DEPLOYMENT/name)
    print(json.dumps(dict(bundle=str(DEPLOYMENT/names[0]), archive=str(DEPLOYMENT/names[1]),
                          checksum=str(DEPLOYMENT/names[2]), verification=str(DEPLOYMENT/names[3]),
                          archive_sha256=record['archive_sha256'], valid_selections=record['valid_selections']),
                     indent=2))


if __name__ == '__main__':
    main()
