"""Package the frozen Lift B and Push 8 mm M0 selectors for offline use."""
from dataclasses import asdict
from datetime import UTC, datetime
import json
import os
from pathlib import Path
import platform
import shutil
import subprocess
import sys
import tarfile
from tempfile import TemporaryDirectory
from venv import EnvBuilder

import numpy as np

PROJECT = Path(__file__).resolve().parents[1]
DEPLOYMENT = PROJECT / 'deployment'
NAME = 'lift_push_selector_hardware_20261208'
PREVIOUS = PROJECT / 'analysis/final_lift_push_20261206T111110Z'
PUSH = PROJECT / 'analysis/push_compensation8_20261208/artifacts'
HANDOFF = PROJECT / 'docs/LIFT_PUSH_HARDWARE_IMPLEMENTATION_HANDOFF_20261208.md'
PUSH_REPORT = PUSH / 'PUSH_COMPENSATION8_REPORT.md'
PUSH_VERSION = 'push_compensation8_20261208'
C2_PROPERTIES = {'lift': 'mass_kg', 'push': 'mu_table'}
PUSH_TRAJECTORY = {
    'reference_frame': 'simulation world',
    'controlled_reference': 'link6 origin and fixed horizontal orientation',
    'forward_travel_m': 0.070,
    'terminal_rise_m': 0.008,
    'rule': 's=min(v_cmd*t, 0.070); delta_z=0.008*s/0.070',
    'timing': 't starts when Push begins after first robot-object contact; hold the last commanded Z on retreat',
}
sys.path.insert(0, str(PREVIOUS / 'package'))
import build_bundle as prior


def copy_push_model(bundle):
    files = {
        'checkpoint': PUSH / 'push_final.npz',
        'normalization': PUSH / 'normalization.json',
        'training': PUSH / 'final_training.json',
    }
    dataset = PUSH / 'push_data.npz'
    fitted = prior.read_record(files['training'])
    model = prior.FrozenCheckpoint('push', files['checkpoint'], files['normalization'])
    digest = prior.base.sha256(files['checkpoint'])
    expected = {
        'version': PUSH_VERSION, 'model': 'M0', 'training_rows': 1024,
        'compensation_m': PUSH_TRAJECTORY['terminal_rise_m'], 'c2_property': C2_PROPERTIES['push'],
        'architecture': list(model.architecture), 'checkpoint_sha256': digest,
        'derived_training_data_sha256': prior.base.sha256(dataset),
    }
    if model.name != 'M0' or any(fitted.get(key) != value for key, value in expected.items()):
        raise ValueError('Push model or provenance disagrees with the full 8 mm experiment')
    paths = {key: f'models/push/{source.name}' for key, source in files.items()}
    hashes = {paths[key]: prior.copy_checked(source, bundle / paths[key]) for key, source in files.items()}
    if hashes[paths['checkpoint']] != digest:
        raise ValueError('Push checkpoint changed during packaging')
    return dict(
        **paths, name=model.name, model_version=PUSH_VERSION, checkpoint_sha256=digest,
        architecture=list(model.architecture), score_version=model.normalization['data_score_version'],
        score_normalization=model.normalization['formula'], training_rows=1024,
        sha256=hashes, provenance={key: prior.source_record(source)
                                   for key, source in (files | {'derived_training_data': dataset}).items()},
    )


def assemble(bundle):
    for relative in prior.FILES:
        digest = prior.copy_checked(prior.STAGING / relative, bundle / relative)
        if relative in prior.CORE_HASHES and digest != prior.CORE_HASHES[relative]:
            raise ValueError(f'Unexpected source checksum for {relative}')
    sources = {
        'lift': PREVIOUS / 'analysis/sobol_summary.json',
        'push': PUSH / 'sobol_summary.json',
    }
    sobol = {'lift': prior.read_record(sources['lift'])['lift'], 'push': prior.read_record(sources['push'])}
    if any(record['selected_C2_property'] != C2_PROPERTIES[task]
           or record['score_counts']['rows'] != 1024 for task, record in sobol.items()):
        raise ValueError('Unexpected final Sobol data or C2 property')
    prior.write_json(bundle / 'c2_selection.json', sobol)
    models = {
        'lift': prior.copy_model(bundle, 'lift', prior.LIFT / 'lift_hurdle_final.npz',
                                 prior.LIFT / 'normalization.json', prior.LIFT / 'final_training.json',
                                 C2_PROPERTIES['lift']),
        'push': copy_push_model(bundle),
    }
    cases = []
    for task in prior.TASKS:
        chosen = C2_PROPERTIES[task]
        estimates = {'C0': {}, 'C1': prior.MIDPOINT, 'C2': {chosen: prior.MIDPOINT[chosen]}}
        cases.extend(dict(task=task, condition=condition, input_estimates=estimates[condition])
                     for condition in prior.CONDITIONS)
    prior.write_json(bundle / 'reference_cases.json', cases)
    prior.write_json(bundle / 'bundle_info.json', dict(
        package_version=NAME, built_at_utc=datetime.now(UTC).isoformat(), models=models,
        c2=C2_PROPERTIES, c2_provenance={task: prior.source_record(path) for task, path in sources.items()},
        c2_selection_sha256=prior.base.sha256(bundle / 'c2_selection.json'), core_sha256=prior.CORE_HASHES,
        push_trajectory=PUSH_TRAJECTORY, hardware_handoff=HANDOFF.name,
        push_results_report=prior.source_record(PUSH_REPORT),
        builder_environment=dict(python=platform.python_version(), numpy=np.__version__),
        requirements=dict(python='>=3.12', numpy=(bundle / 'requirements.txt').read_text().strip()),
        optimizer=dict(**asdict(prior.SETTINGS), seed=prior.DEFAULT_SEED, property_grid_points=10,
                       endpoints_included=True, weighting='equal', combinations=dict(C0=1000, C1=1, C2=100)),
    ))
    prior.copy_checked(HANDOFF, bundle / HANDOFF.name)
    prior.BUNDLE = NAME
    prior.write_readme(bundle, C2_PROPERTIES['push'], models['push']['name'], cases)
    readme = bundle / 'README.md'
    updated = readme.read_text(encoding='utf-8').replace('새 Push Saltelli 수집', '8 mm 보정 Push Saltelli 1,024행')
    updated += (
        '\n## 고정 Push 보정과 인계 자료\n\n'
        'Push의 8 mm는 최종 전진 70 mm에 대응하는 위치 명령의 고정 상승량이다. '
        '최초 접촉 뒤 Push에서 진행량에 비례해 적용하며, 마지막 명령 높이에서 후퇴한다. '
        '선택기가 반환하는 세 행동에는 포함되지 않는다. 시뮬레이션의 구체적인 실행 정의, '
        f'점수식, Sobol 구간 및 실물 좌표계 확인 항목은 [{HANDOFF.name}]({HANDOFF.name})에 있다.\n\n'
        '패키지 실측 CLI 출력 여섯 건과 검증에 사용한 환경은 `reference_results.json`에 기록했다.\n'
    )
    readme.write_text(updated, encoding='utf-8')
    return models


def write_manifest(bundle):
    files = sorted(path for path in bundle.rglob('*') if path.is_file() and path.name != 'SHA256SUMS')
    (bundle / 'SHA256SUMS').write_text(
        ''.join(f'{prior.base.sha256(path)}  {path.relative_to(bundle)}\n' for path in files),
        encoding='utf-8',
    )


def make_archive(bundle, archive):
    with tarfile.open(archive, 'x:gz') as stream:
        stream.add(bundle, arcname=NAME)


def create_offline_environment(target):
    EnvBuilder(with_pip=False).create(target)
    python = target / 'bin/python'
    environment = {key: value for key, value in os.environ.items()
                   if not key.startswith(('PYTHON', 'ROS_', 'AMENT_', 'COLCON_')) and key != 'VIRTUAL_ENV'}
    environment.update(PYTHONNOUSERSITE='1', OPENBLAS_NUM_THREADS='1', OMP_NUM_THREADS='1')
    site = Path(subprocess.check_output(
        [python, '-B', '-c', 'import sysconfig; print(sysconfig.get_path("purelib"))'],
        env=environment, text=True,
    ).strip())
    source = Path(np.__file__).resolve().parents[1]
    for name in ('numpy', 'numpy.libs', f'numpy-{np.__version__}.dist-info'):
        shutil.copytree(source / name, site / name, ignore=shutil.ignore_patterns('__pycache__'))
    return python, environment


def verify(archive, target, models):
    python, environment = create_offline_environment(target / 'python')
    with tarfile.open(archive, 'r:gz') as stream:
        stream.extractall(target, filter='data')
    relocated = target / NAME
    absent = json.loads(subprocess.check_output(
        [python, '-B', '-c',
         'import importlib.util, json, numpy; '
         'print(json.dumps({name: importlib.util.find_spec(name) is None '
         'for name in ("mujoco", "rclpy", "rospy", "can")}))'],
        cwd=relocated, env=environment, text=True,
    ))
    if not all(absent.values()):
        raise ValueError(f'Non-NumPy dependency found in clean environment: {absent}')
    proc = subprocess.run([python, '-B', 'verify_bundle.py'], cwd=relocated, env=environment,
                          text=True, capture_output=True)
    if proc.returncode:
        raise RuntimeError(proc.stderr)
    result = json.loads(proc.stdout)
    if not result['passed'] or result['valid_selections'] != 6:
        raise ValueError('Expected six verified task/condition selections')
    previous_push = prior.read_record(PUSH / 'selection_c012.json')
    for case in result['cases']:
        task, condition = case['task'], case['condition']
        model = models[task]
        if any(case[key] != model[key] for key in ('model_version', 'checkpoint_sha256')):
            raise ValueError(f'{task} {condition} used a different final model')
        if condition == 'C2' and case['known_properties'] != [C2_PROPERTIES[task]]:
            raise ValueError(f'{task} C2 used a different measured property')
        if task == 'push':
            previous = previous_push[condition]
            if (case['checkpoint_sha256'] != previous['checkpoint_sha256']
                    or case['input_estimates'] != previous['input_estimates']):
                raise ValueError(f'Push {condition} differs from the frozen reference inputs or model')
            np.testing.assert_allclose(
                [*case['action_physical'].values(), case['predicted_expected_score']],
                [*previous['action_physical'].values(), previous['predicted_expected_score']],
                atol=1e-10, rtol=1e-10,
            )
    result.update(package_path='.', absent_modules_in_isolated_venv=absent, push_reference_verified=True)
    return result


def main():
    names = (NAME, NAME + '.tar.gz', NAME + '.tar.gz.sha256')
    for name in names:
        if (DEPLOYMENT / name).exists():
            raise FileExistsError(DEPLOYMENT / name)
    with TemporaryDirectory(prefix=f'.{NAME}_', dir=DEPLOYMENT) as scratch:
        directory = Path(scratch)
        bundle, archive, checksum = (directory / name for name in names)
        bundle.mkdir()
        models = assemble(bundle)
        write_manifest(bundle)
        trial = directory / 'unverified.tar.gz'
        make_archive(bundle, trial)
        verification = verify(trial, directory / 'relocated', models)
        prior.write_json(bundle / 'reference_results.json', verification)
        write_manifest(bundle)
        make_archive(bundle, archive)
        with tarfile.open(archive, 'r:gz') as stream:
            stream.extractall(directory / 'final', filter='data')
        extracted = directory / 'final' / NAME
        subprocess.run(['sha256sum', '--strict', '-c', 'SHA256SUMS'], cwd=extracted,
                       check=True, stdout=subprocess.DEVNULL)
        checksum.write_text(f'{prior.base.sha256(archive)}  {archive.name}\n', encoding='utf-8')
        for name in names:
            source = directory / name
            destination = DEPLOYMENT / name
            if destination.exists():
                raise FileExistsError(destination)
            source.rename(destination)
    for case in verification['cases']:
        print(case['task'], case['condition'], case['known_properties'], case['action_physical'],
              f"expected J={case['predicted_expected_score']:.6f}")
    for path in (DEPLOYMENT / names[1], DEPLOYMENT / names[2], HANDOFF, PUSH_REPORT):
        print(path)


if __name__ == '__main__':
    main()
