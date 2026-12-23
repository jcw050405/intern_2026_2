"""Verify payload hashes and run one offline CLI selection per example."""
import argparse
import json
import os
from pathlib import Path
import platform
import subprocess
import sys
from tempfile import TemporaryDirectory

from selector_api import ActionSelector, CONDITIONS, DEFAULT_SEED, ROOT, TASKS, base, read_record

import numpy as np


def require(condition, failure):
    if not condition:
        raise ValueError(failure)


def verify_hashes():
    files = {}
    for line in (ROOT/'SHA256SUMS').read_text(encoding='utf-8').splitlines():
        digest, relative = line.split('  ', 1)
        path = (ROOT/relative).resolve()
        require(path.is_relative_to(ROOT) and relative not in files, f'Unexpected checksum path {relative}')
        require(base.sha256(path) == digest, f'SHA-256 mismatch for {relative}')
        files[relative] = digest
    require(bool(files), 'No files listed in SHA256SUMS')
    return files


def verify_input_errors(selector):
    chosen = selector.c2_property
    low = dict(zip(base.PROPERTIES, selector.frozen.bounds[:3, 0]))
    high = dict(zip(base.PROPERTIES, selector.frozen.bounds[:3, 1]))
    invalid = [
        ('C0', low), ('C1', {}), ('C1', low | {'oracle': 1}),
        ('C2', low), ('C2', {}), ('C2', {chosen: low[chosen]-.001}),
        ('C2', {chosen: high[chosen]+.001}), ('C2', {chosen: True}),
        ('C2', {chosen: float('nan')}), ('C2', {chosen: str(low[chosen])}),
    ]
    for condition, estimates in invalid:
        try:
            selector.objective(condition, estimates)
        except ValueError:
            continue
        raise ValueError(f'Estimator input validation accepted {condition} {estimates}')


def verify_case(case, out, selector):
    condition = case['condition']
    estimates = case['input_estimates']
    frozen = selector.frozen
    objective, grid = selector.objective(condition, estimates)
    expected_rows = {'C0': 1000, 'C1': 1, 'C2': 100}[condition]
    require(out['task'] == case['task'] and out['condition'] == condition, 'CLI task or condition mismatch')
    require(out['input_estimates'] == estimates and out['known_properties'] == list(estimates), 'Measured input mismatch')
    require(len(grid) == out['property_combinations'] == expected_rows, 'Property grid count mismatch')
    for index, name in enumerate(base.PROPERTIES):
        expected = [estimates[name]] if name in estimates else np.linspace(*frozen.bounds[index], 10)
        np.testing.assert_array_equal(np.unique(grid[:, index]), expected)
    require(out['seed'] == DEFAULT_SEED and out['c2_property'] == selector.c2_property, 'Seed or C2 property mismatch')
    require(out['model_name'] == frozen.name, 'Model family mismatch')
    require(np.isfinite(out['selector_elapsed_s']) and out['selector_elapsed_s'] >= 0, 'Invalid optimizer time')
    require(0 <= out['selected_start'] < 8 and 0 <= out['selected_step'] <= 50, 'Invalid visited point')
    actions = np.array([out['action_normalized'][name] for name in frozen.columns[3:]])
    physical = np.array([out['action_physical'][name] for name in frozen.columns[3:]])
    require(np.all((actions >= 0) & (actions <= 1)), 'Normalized action out of bounds')
    require(np.all((physical >= frozen.bounds[3:, 0]) & (physical <= frozen.bounds[3:, 1])), 'Physical action out of bounds')
    np.testing.assert_array_equal(frozen.denormalize_actions(actions[None, :])[0], physical)
    all_inputs = np.column_stack((objective.properties, np.broadcast_to(actions, (len(grid), 3))))
    if frozen.name == 'B':
        g = frozen.networks['gate'].predict(all_inputs)
        q = frozen.networks['quality'].predict(all_inputs)
        score = (g*q).mean()
        np.testing.assert_allclose([g.mean(),q.mean()], [out['expected_gate'],out['expected_positive_quality']],
                                   rtol=1e-10, atol=1e-10)
    else:
        score = frozen.networks['score'].predict(all_inputs).mean()
    np.testing.assert_allclose(score, out['predicted_expected_score'], rtol=1e-10, atol=1e-10)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--checksums-only', action='store_true', help='verify files without running action selection')
    arg = parser.parse_args()
    before = verify_hashes()
    if arg.checksums_only:
        print(json.dumps(dict(passed=True, sha256_files_verified=len(before)), indent=2))
        return

    bundle = read_record(ROOT/'bundle_info.json')
    examples = json.loads((ROOT/'reference_cases.json').read_text(encoding='utf-8'))
    expected_cases = [(task, condition) for task in TASKS for condition in CONDITIONS]
    require([(case['task'], case['condition']) for case in examples] == expected_cases, 'Expected six distinct smoke cases')
    selectors = {task: ActionSelector(task) for task in TASKS}
    for selector in selectors.values():
        require(selector.frozen.checkpoint.is_relative_to(ROOT), 'Checkpoint outside extracted package')
        for network in selector.frozen.networks.values():
            require(all(not p.flags.writeable for p in network.parameters()), 'Mutable checkpoint parameters')
        bounds = selector.frozen.bounds
        np.testing.assert_array_equal(selector.frozen.normalize(bounds.T), [[0.]*6, [1.]*6])
        verify_input_errors(selector)

    cases = []
    environment = {key: value for key, value in os.environ.items() if not key.startswith('PYTHON')}
    environment.update(PYTHONNOUSERSITE='1', OPENBLAS_NUM_THREADS='1', OMP_NUM_THREADS='1')
    with TemporaryDirectory(prefix='lift_push_cli_results_') as output:
        for case in examples:
            task, condition = case['task'], case['condition']
            result_path = Path(output)/f'{task}_{condition}.json'
            estimates = json.dumps(case['input_estimates'], separators=(',', ':'))
            args = [
                sys.executable, '-B', str(ROOT/'run_selector.py'), '--task', task,
                '--condition', condition, '--estimates', estimates, '--seed', str(DEFAULT_SEED),
                '--json-output', str(result_path),
            ]
            proc = subprocess.run(args, cwd=ROOT, env=environment, capture_output=True, text=True)
            require(proc.returncode == 0, f'{task} {condition} CLI exited {proc.returncode}: {proc.stderr}')
            out = read_record(result_path)
            verify_case(case, out, selectors[task])
            require(all(name in proc.stdout for name in (*out['action_physical'], 'Predicted expected J', 'Selector time')),
                    f'Missing fields in {task} {condition} human-readable output')
            cases.append(out | {'human_output': proc.stdout.rstrip()})

    require(before == verify_hashes(), 'Package payload changed during verification')
    require(not set(sys.modules).intersection({'mujoco', 'rclpy', 'can', 'torch'}), 'Unexpected imported dependency')
    verification = dict(
        passed=True, package_version=bundle['package_version'], package_path=str(ROOT),
        sha256_files_verified=len(before), python=platform.python_version(), numpy=np.__version__,
        platform=platform.platform(), cases=cases, valid_selections=len(cases),
        normalization_roundtrip=True, information_barriers=True, predictions_verified=True,
        simulation_runs=0, robot_commands=0,
    )
    print(json.dumps(verification, ensure_ascii=False, indent=2, allow_nan=False))


if __name__ == '__main__':
    main()
