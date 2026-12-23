"""Preflight and run authorized Push pilot conditions once."""
import argparse
import ast
import csv
import gzip
import hashlib
import io
import json
from pathlib import Path
import sys
import traceback

import mujoco
import numpy as np

from push_step_telemetry import HEADER, PushStepTelemetry

HERE = Path(__file__).resolve().parent
PROJECT = HERE.parents[2]
PRIOR = PROJECT / 'analysis/desktop_redesign_20261206T043651Z'
PREPARED = PROJECT / 'analysis/desktop_revision_20261206/push_source/minimal_scene'
SOURCE = HERE / 'source/minimal_scene'
BASELINE_ROOT = PROJECT / 'analysis/lift_push_final_20261122T112342Z/push_main'
sys.path.insert(0, str(SOURCE))
import push_action_spec
import research_spec
from research_tasks import run

SPEEDS = (.05, .10, .20, .50, 1., 2.)
CASE_NAMES = dict(zip(SPEEDS, ('push_0p05', 'push_0p10', 'push_0p20', 'push_0p50',
                               'push_1p00', 'push_2p00')))
ALLOWLISTED_SPEC = '24ea5974237402a2e25d2cae354b5e6a46a4100c00fb602458ea04d4fe2ad2fb'

# Run the prepared task controller unchanged. Its approved score provider is
# the exact prior module, and its Push action policy is the prepared module.
research_spec.ACTION_BOUNDS['push'] = push_action_spec.ACTION_BOUNDS['push']
research_spec.validate_action = push_action_spec.validate_action


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def read(path):
    return json.loads(path.read_text())


def write_new(path, payload):
    with path.open('x') as stream:
        json.dump(payload, stream, indent=2, allow_nan=False)
        stream.write('\n')


def no_speed(config):
    config = json.loads(json.dumps(config))
    del config['actions']['push']['speed_m_s']
    return config


def provenance():
    row = read(BASELINE_ROOT / 'rows/push_0480.json')
    original_config = Path(row['result']['config_path'])
    calibration = Path(row['result']['calibration_path'])
    return dict(
        source_sample=row['sample']['sample_id'], seed=row['sample']['seed'],
        seed_role='prior design row provenance, no random draw in this runner',
        original_config=str(original_config), original_config_sha256=sha(original_config),
        calibration=str(calibration), calibration_sha256=sha(calibration),
        prepared_runner=str(SOURCE / 'research_tasks.py'),
        prepared_runner_sha256=sha(SOURCE / 'research_tasks.py'),
        score_provider=str(SOURCE / 'research_spec.py'),
        score_provider_sha256=sha(SOURCE / 'research_spec.py'),
        active_action_validator=str(SOURCE / 'push_action_spec.py'),
        active_action_validator_sha256=sha(SOURCE / 'push_action_spec.py'),
        active_domain=str(SOURCE / 'config/push_action_domain.json'),
        active_domain_sha256=sha(SOURCE / 'config/push_action_domain.json'),
        harness_sha256=sha(Path(__file__)),
        telemetry_sha256=sha(HERE / 'push_step_telemetry.py'),
    )


def candidate(base, speed):
    config = read(Path(base['original_config']))
    config['actions']['push']['speed_m_s'] = speed
    push_action_spec.validate_action('push', config['actions']['push'])
    research_spec.validate_insertion_path_search('push', config['actions']['push'])
    return config


def preflight(base):
    config = read(Path(base['original_config']))
    calibration = read(Path(base['calibration']))
    assert base['source_sample'] == 'push_0480'
    assert base['score_provider_sha256'] == ALLOWLISTED_SPEC
    assert sha(PREPARED / 'research_tasks.py') == base['prepared_runner_sha256']
    assert sha(PREPARED / 'research_spec.py') == base['active_action_validator_sha256']
    assert sha(PREPARED / 'config/push_action_domain.json') == base['active_domain_sha256']

    def functions(path):
        return {node.name: ast.dump(node) for node in ast.parse(path.read_text()).body
                if isinstance(node, (ast.FunctionDef, ast.ClassDef))}

    old = functions(Path(base['score_provider']))
    prepared = functions(Path(base['active_action_validator']))
    differences = [name for name in old.keys() | prepared.keys()
                   if old.get(name) != prepared.get(name)]
    assert differences == ['validate_action']

    for speed in (3, 5, 7):
        receipt = read(PRIOR / f'push_{speed}m_s.attempt.json')
        assert receipt['baseline_config_sha256'] == base['original_config_sha256']
        assert receipt['calibration_sha256'] == base['calibration_sha256']
        assert receipt['seed'] == base['seed']
        assert no_speed(read(PRIOR / f'push_{speed}m_s.config.json')) == no_speed(config)
        assert read(PRIOR / f'push_{speed}m_s/calibration.json') == calibration

    dry_path = PRIOR / 'push_3m_s'
    model = mujoco.MjModel.from_xml_path(str(dry_path / 'scene.xml'))
    data = mujoco.MjData(model)
    with np.load(dry_path / 'initial_state.npz', allow_pickle=False) as initial:
        data.qpos[:] = initial['qpos']
        data.qvel[:] = initial['qvel']
        data.ctrl[:] = initial['ctrl']
    mujoco.mj_kinematics(model, data)
    target = data.body('link6').xpos.copy()
    original = tuple(getattr(data, name).copy() for name in ('qpos', 'qvel', 'ctrl', 'qfrc_actuator'))
    stream = io.StringIO()
    observer = PushStepTelemetry(stream, .05)
    observer(model, data, 0, 'settle', target)
    # Nonfinite logging uses only test data, with zero integration calls.
    data.qvel[0] = np.nan
    observer(model, data, 1, 'push', target)
    observer.finish({'status': 'dry_check', 'engineering_result': 'test'})
    data.qvel[:] = original[1]
    assert all(np.array_equal(getattr(data, name), values) for name, values in
               zip(('qpos', 'qvel', 'ctrl', 'qfrc_actuator'), original))
    rows = list(csv.DictReader(io.StringIO(stream.getvalue())))
    assert tuple(rows[0]) == HEADER and tuple(rows[1]) == HEADER
    assert float(rows[0]['tracking_error_m']) == float(rows[0]['link6_speed_m_s']) == 0.
    assert rows[1]['link6_speed_m_s'] == '' and rows[1]['stop_status'] == 'dry_check'
    assert rows[0]['stop_status'] == ''
    for joint in observer.arm_actuators:
        assert model.actuator_trntype[joint] == mujoco.mjtTrn.mjTRN_JOINT
        shaft = int(model.actuator_trnid[joint, 0])
        assert model.jnt_type[shaft] == mujoco.mjtJoint.mjJNT_HINGE
    assert model.nv-model.nflexvert*3 == 8
    assert np.all(model.jnt_type[8:] == mujoco.mjtJoint.mjJNT_SLIDE)
    np.testing.assert_array_equal(model.jnt_axis[8:], np.tile(np.eye(3), (model.nflexvert, 1)))
    np.testing.assert_array_equal(model.jnt_bodyid[8:].reshape(-1, 3)[:, 0],
                                  model.flex_vertbodyid)

    dt = config['execution']['timestep_s']
    assert dt == model.opt.timestep == .0005
    cases = []
    for speed in SPEEDS:
        case_config = candidate(base, speed)
        assert no_speed(case_config) == no_speed(config)
        nominal_steps = round(case_config['execution']['push_command_distance_m']/speed/dt)
        cases.append(dict(case=CASE_NAMES[speed], speed_m_s=speed, nominal_steps=nominal_steps,
                          increment_mm=1000.*speed*dt))
    write_new(HERE / 'preflight.json', dict(base=base, cases=cases, dt_s=dt,
              integrated_steps=0, research_spec_function_differences=differences,
              read_only_telemetry_dry_check='passed',
              representative_configs_and_calibrations_verified=[3, 5, 7]))
    return cases


def attempt(base, speed):
    pre = read(HERE / 'preflight.json')
    if pre['base'] != base:
        raise RuntimeError('Preflight source changed')
    case = CASE_NAMES[speed]
    out = HERE / case
    if out.exists():
        raise FileExistsError(out)
    config_path = HERE / f'{case}.config.json'
    attempt_path = HERE / f'{case}.attempt.json'
    config = candidate(base, speed)
    write_new(attempt_path, dict(**base, speed_m_s=speed, episode=str(out)))
    write_new(config_path, config)
    telemetry_path = HERE / f'{case}_steps.csv.gz'
    try:
        with gzip.open(telemetry_path, 'xt', newline='', compresslevel=3) as stream:
            observer = PushStepTelemetry(stream, speed)
            try:
                summary = run('push', out, config=config_path,
                              calibration=Path(base['calibration']), force_definition='sum',
                              push_step_observer=observer)
            except Exception as error:
                observer.finish({'status': 'harness_exception', 'error': repr(error)})
                raise
            observer.finish(summary)
    except Exception as error:
        write_new(HERE / f'{case}.outcome.json',
                  dict(status='harness_exception', error=repr(error), traceback=traceback.format_exc()))
        raise
    write_new(HERE / f'{case}.outcome.json', dict(
        status=summary['status'], J=summary['J'], steps=summary['steps'],
        score_valid=summary['score_valid'], termination_phase=summary['termination_phase'],
        telemetry=str(telemetry_path), episode_provenance=str(out / 'provenance.json'),
        engineering_result=summary.get('engineering_result'), error=summary.get('error')))
    return {key: summary.get(key) for key in ('status', 'J', 'steps', 'termination_phase', 'error')}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument('--preflight', action='store_true')
    group.add_argument('--speed', type=float, choices=SPEEDS)
    args = parser.parse_args()
    base = provenance()
    print(preflight(base) if args.preflight else attempt(base, args.speed), flush=True)


if __name__ == '__main__':
    main()
