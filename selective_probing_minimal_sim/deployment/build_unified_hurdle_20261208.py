"""Create and verify a new two-Hurdle offline transfer bundle."""
from datetime import UTC, datetime
import json
from pathlib import Path
import subprocess
import tarfile
from tempfile import TemporaryDirectory

import numpy as np

import build_lift_push_hardware_20261208 as previous

prior = previous.prior
PROJECT = previous.PROJECT
DEPLOYMENT = previous.DEPLOYMENT
HANDOFF = previous.HANDOFF
OLD = previous.NAME
NAME = 'lift_push_selector_unified_hurdle_20261208'
PUSH_VERSION = 'push_hurdle_compensation8_20261208'
EXPERIMENT = PROJECT / 'analysis/unified_hurdle_20261208/artifacts'
COLLECTION = PROJECT / 'data_collection/push_saltelli_compensation8_20261208'


def verified_extract(archive, folder, name):
    with tarfile.open(archive, 'r:gz') as stream:
        stream.extractall(folder, filter='data')
    root = folder / name
    subprocess.run(['sha256sum', '--strict', '-c', 'SHA256SUMS'], cwd=root,
                   check=True, stdout=subprocess.DEVNULL)
    return root


def assemble(bundle, old):
    info = prior.read_record(old / 'bundle_info.json')
    if (info['package_version'] != OLD or info['c2'] != {'lift': 'mass_kg', 'push': 'mu_table'}
            or info['models']['lift']['name'] != 'B' or info['models']['push']['name'] != 'M0'
            or info['push_trajectory']['terminal_rise_m'] != .008):
        raise ValueError('Previous bundle is not the sealed 8 mm baseline')
    lift = info['models']['lift']
    for key in ('checkpoint', 'normalization', 'training'):
        prior.copy_checked(old / lift[key], bundle / lift[key])
    for relative in (*prior.FILES, 'c2_selection.json', 'reference_cases.json'):
        prior.copy_checked(old / relative, bundle / relative)

    sources = {
        'checkpoint': EXPERIMENT / 'push_hurdle_final.npz',
        'normalization': previous.PUSH / 'normalization.json',
        'training': EXPERIMENT / 'final_training.json',
    }
    paths = {key: f'models/push/{path.name}' for key, path in sources.items()}
    provenance = {key: prior.source_record(path) for key, path in sources.items()}
    provenance.update(
        derived_training_data=prior.source_record(previous.PUSH / 'push_data.npz'),
        collection_manifest=prior.source_record(COLLECTION / 'collection_manifest.json'),
    )
    fitted = prior.read_record(sources['training'])
    if (fitted['version'] != PUSH_VERSION or fitted['model'] != 'B' or fitted['training_rows'] != 1024
            or fitted['parameters'] != 1538 or fitted['c2_property'] != 'mu_table' or fitted['compensation_m'] != .008
            or any(fitted[f'{name}_sha256'] != provenance[name]['sha256']
                   for name in ('checkpoint', 'normalization', 'derived_training_data', 'collection_manifest'))):
        raise ValueError('Expected final Push Hurdle from the 8 mm collection')
    frozen = prior.FrozenCheckpoint('push', sources['checkpoint'], sources['normalization'])
    if frozen.name != 'B' or list(frozen.architecture) != fitted['architecture']:
        raise ValueError('Expected a Hurdle checkpoint with two branches')
    info['models']['push'] = dict(
        **paths, name=frozen.name, model_version=PUSH_VERSION, checkpoint_sha256=fitted['checkpoint_sha256'],
        architecture=fitted['architecture'], score_version=frozen.normalization['data_score_version'],
        score_normalization=frozen.normalization['formula'], training_rows=1024,
        sha256={paths[k]: prior.copy_checked(source, bundle / paths[k]) for k, source in sources.items()},
        provenance=provenance,
    )
    info.update(
        package_version=NAME, built_at_utc=datetime.now(UTC).isoformat(),
        previous_bundle=OLD, hardware_handoff=HANDOFF.name,
        shared_architecture=dict(name='B', layers=[6, 32, 16, 1], networks=['gate', 'quality'],
                                 hidden='tanh', output='sigmoid', parameters_per_network=769,
                                 parameters_per_task=1538, shared_weights=False,
                                 output_rule='gate * quality'),
        planned_task=dict(name='insertion', state='architecture specified; training and C2 pending'),
    )
    prior.write_json(bundle / 'bundle_info.json', info)
    prior.copy_checked(HANDOFF, bundle / HANDOFF.name)
    readme = (old / 'README.md').read_text(encoding='utf-8')
    start = readme.index('\n## Ubuntu')
    readme = (
        '# Lift·Push 최종 오프라인 행동 선택기\n\n'
        '두 Task는 각각 독립적인 Hurdle B 체크포인트를 사용한다. 공통 구조는 tanh·tanh·sigmoid의 '
        '6→32→16→1 Gate와 Quality 두 개이며, Task별 1,538개 파라미터로 구성된다. '
        '이 패키지는 물성 추정값으로 행동과 시뮬레이션 모델의 예측 기대 J를 계산한다. '
        'Python 표준 라이브러리와 NumPy로 실행된다.\n'
        + readme[start:].replace(OLD, NAME).replace('새 데이터의', '8 mm 고정 보정 데이터의')
        + '\nInsertion의 공통 Hurdle 아키텍처는 확정됐으며, 모델 학습과 C2 선정은 향후 과제다.\n'
    )
    (bundle / 'README.md').write_text(readme, encoding='utf-8')
    return info


def verify_execution(bundle, old, python, environment, info):
    absent = json.loads(subprocess.check_output(
        [python, '-B', '-c',
         'import importlib.util, json; '
         'print(json.dumps({name: importlib.util.find_spec(name) is None '
         'for name in ("mujoco", "rclpy", "rospy", "can")}))'],
        cwd=bundle, env=environment, text=True,
    ))
    result = json.loads(subprocess.check_output(
        [python, '-B', 'verify_bundle.py'], cwd=bundle, env=environment, text=True,
    ))
    if not (all(absent.values()) and result['passed'] and result['valid_selections'] == 6):
        raise ValueError('The isolated offline verification failed')
    earlier = {(case['task'], case['condition']): case
               for case in prior.read_record(old / 'reference_results.json')['cases']}
    baseline = {}
    for case in result['cases']:
        task, condition = case['task'], case['condition']
        expected = info['models'][task]
        earlier_case = earlier[task, condition]
        for key in ('input_estimates', 'property_combinations', 'known_properties', 'settings', 'seed'):
            if case[key] != earlier_case[key]:
                raise ValueError(f'{task} {condition} selector inputs changed: {key}')
        if (case['model_name'] != 'B' or case['c2_property'] != info['c2'][task]
                or any(case[key] != expected[key] for key in ('model_version', 'checkpoint_sha256'))):
            raise ValueError(f'{task} {condition} did not load the final Hurdle model')
        if task == 'lift':
            np.testing.assert_allclose(
                [*case['action_physical'].values(), case['predicted_expected_score']],
                [*earlier_case['action_physical'].values(), earlier_case['predicted_expected_score']],
                rtol=1e-10, atol=1e-10,
            )
            continue
        baseline[condition] = old_m0_selection(old, python, environment, case, earlier_case)
    result.update(package_path='.', absent_modules_in_isolated_venv=absent,
                  lift_outputs_verified_against_previous_bundle=True)
    return result, baseline


def old_m0_selection(old, python, environment, case, earlier_case):
    arguments = [
        python, '-B', 'run_selector.py', '--task', 'push', '--condition', case['condition'],
        '--estimates', json.dumps(case['input_estimates']), '--seed', str(case['seed']), '--json',
    ]
    baseline = json.loads(subprocess.check_output(arguments, cwd=old, env=environment, text=True))
    if (baseline['model_name'] != 'M0' or baseline['checkpoint_sha256'] != earlier_case['checkpoint_sha256']
            or baseline['input_estimates'] != case['input_estimates']):
        raise ValueError('M0 reference checkpoint or physical inputs changed')
    np.testing.assert_allclose(
        [*baseline['action_physical'].values(), baseline['predicted_expected_score']],
        [*earlier_case['action_physical'].values(), earlier_case['predicted_expected_score']],
        rtol=1e-10, atol=1e-10,
    )
    return baseline


def main():
    names = (NAME, NAME + '.tar.gz', NAME + '.tar.gz.sha256')
    baseline_path = EXPERIMENT / 'm0_selector_reference.json'
    for destination in [*(DEPLOYMENT / name for name in names), baseline_path]:
        if destination.exists():
            raise FileExistsError(destination)
    subprocess.run(['sha256sum', '--strict', '-c', OLD + '.tar.gz.sha256'], cwd=DEPLOYMENT, check=True)
    with TemporaryDirectory(prefix=f'.{NAME}_', dir=DEPLOYMENT) as directory:
        temp = Path(directory)
        old = verified_extract(DEPLOYMENT / (OLD + '.tar.gz'), temp / 'prior', OLD)
        bundle, archive, checksum = (temp / name for name in names)
        info = assemble(bundle, old)
        previous.write_manifest(bundle)
        trial = temp / 'trial.tar.gz'
        with tarfile.open(trial, 'x:gz') as stream:
            stream.add(bundle, arcname=NAME)
        extracted = verified_extract(trial, temp / 'trial', NAME)
        python, environment = previous.create_offline_environment(temp / 'venv')
        results, baseline = verify_execution(extracted, old, python, environment, info)
        prior.write_json(bundle / 'reference_results.json', results)
        previous.write_manifest(bundle)
        with tarfile.open(archive, 'x:gz') as stream:
            stream.add(bundle, arcname=NAME)
        verified_extract(archive, temp / 'final', NAME)
        checksum.write_text(f'{prior.base.sha256(archive)}  {archive.name}\n', encoding='utf-8')
        prior.write_json(baseline_path, dict(environment={
            'python': results['python'], 'numpy': results['numpy'], 'platform': results['platform'],
            'blas_threads': 1, 'runs_per_condition': 1,
        }, cases=baseline))
        for name in names:
            (temp / name).rename(DEPLOYMENT / name)
    for case in results['cases']:
        print(case['task'], case['condition'], case['input_estimates'], case['action_physical'],
              f"J_hat={case['predicted_expected_score']:.6f}  time={case['selector_elapsed_s']*1000:.1f} ms",
              case['model_version'], flush=True)
    for path in (DEPLOYMENT / names[1], DEPLOYMENT / names[2], HANDOFF):
        print(path)


if __name__ == '__main__':
    main()
