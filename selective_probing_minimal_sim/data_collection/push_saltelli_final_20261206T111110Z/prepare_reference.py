"""Validate and seal the frozen Push-only collection without simulating."""
import ast
from copy import deepcopy
import hashlib
import importlib.util
import json
from pathlib import Path
import shutil
import sys

import mujoco
import numpy as np

HERE = Path(__file__).resolve().parent
OUT = HERE / 'collection'
SOURCE = OUT / 'source_frozen/minimal_scene'
PROJECT = Path('/home/rllab/selective_probing_minimal_sim')
PREPARED = PROJECT / 'analysis/desktop_revision_20261206'
OLD = PROJECT / 'analysis/lift_push_final_20261122T112342Z/push_main'
sys.path.insert(0, str(SOURCE))
import push_action_spec
import research_spec
research_spec.ACTION_BOUNDS['push'] = push_action_spec.ACTION_BOUNDS['push']
import collect_parallel as p


def read(path):
    return json.loads(path.read_text())


def fingerprint_json(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True).encode()).hexdigest()


def without_speed(config):
    config = deepcopy(config)
    del config['actions']['push']['speed_m_s']
    config.pop('status')
    config.pop('push_action_domain_id', None)
    return config


def functions(path):
    return {node.name: ast.dump(node) for node in ast.parse(path.read_text()).body
            if isinstance(node, (ast.FunctionDef, ast.ClassDef))}


def prepare():
    assert mujoco.__version__ == '3.13.0'
    old_manifest = read(OLD / 'collection_manifest.json')
    old_base = OLD / 'base_config.json'
    assert old_manifest['base_config_sha256'] == p.digest(old_base)
    config_path = PREPARED / 'push_base_config.json'
    assert without_speed(read(config_path)) == without_speed(read(old_base))
    shutil.copyfile(config_path, OUT / 'base_config.json')
    old_design = OLD / 'design'
    for name, sha in old_manifest['design_fingerprints'].items():
        assert p.digest(old_design / name) == sha
    old_design_manifest = read(old_design / 'manifest.json')
    assert old_design_manifest['seed'] == 2026112204
    assert old_design_manifest['N'] == 128 and old_design_manifest['D'] == 6
    assert old_design_manifest['calc_second_order'] is False and old_design_manifest['rows'] == 1024
    prepared = PREPARED / 'push_source/minimal_scene'
    assert p.digest(SOURCE / 'research_spec.py') == old_manifest['source_fingerprints']['minimal_scene/research_spec.py']
    assert p.digest(SOURCE / 'research_spec.py') == '88bd465c406b2de91de7da4c1cc736e84eb6822acd55b3d6fca090578021d7e2'
    assert p.digest(SOURCE / 'push_action_spec.py') == p.digest(prepared / 'research_spec.py')
    assert p.digest(SOURCE / 'research_tasks.py') == p.digest(prepared / 'research_tasks.py')
    old_functions, new_functions = functions(SOURCE / 'research_spec.py'), functions(SOURCE / 'push_action_spec.py')
    assert {k for k in old_functions.keys() | new_functions.keys() if old_functions.get(k) != new_functions.get(k)} <= {'validate_action'}
    frozen = p.fingerprints()
    changes = [key for key, digest in old_manifest['source_fingerprints'].items() if frozen[key] != digest]
    assert sorted(changes) == ['minimal_scene/collect_parallel.py', 'minimal_scene/collect_saltelli.py', 'minimal_scene/research_tasks.py']
    # Use the previously prepared Push assembler with the archived arrays.
    spec = importlib.util.spec_from_file_location('prepared_push_design', PREPARED / 'push_design.py')
    assembler = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(assembler)
    sys.path.remove(str(prepared))
    with np.load(old_design / 'push.npz', allow_pickle=False) as archive:
        a, b, ab, old_x = [archive[key].copy() for key in ('A_unit', 'B_unit', 'AB_unit', 'X')]
    rows = assembler.assemble(a, b, 2026112204)
    old_rows = [json.loads(line) for line in (old_design / 'samples.jsonl').read_text().splitlines()]
    assert len(rows) == len(old_rows) == 1024
    for old, new in zip(old_rows, rows, strict=True):
        assert {key: value for key, value in old.items() if key != 'values'} == {
            key: value for key, value in new.items() if key != 'values'}
        push_action_spec.validate_action('push', dict(zip(new['columns'][3:], new['values'][3:])))
    unit = np.array([row['normalized'] for row in rows]).reshape(128,8,6)
    assert np.array_equal(unit[:,0], a) and np.array_equal(unit[:,-1], b) and np.array_equal(unit[:,1:-1], ab)
    x = np.array([row['values'] for row in rows])
    assert np.array_equal(old_x, np.array([row['values'] for row in old_rows]))
    assert np.array_equal(x[:,[0,1,2,4,5]], old_x[:,[0,1,2,4,5]])
    assert np.array_equal(x[:,3], .05 + 1.95 * unit[:,:,3].ravel())
    design_dir = OUT / 'design'
    design_dir.mkdir()
    samples = design_dir / 'samples.jsonl'
    with samples.open('x') as stream:
        for row in rows:
            stream.write(json.dumps(row, allow_nan=False) + '\n')
    npz = design_dir / 'push.npz'
    np.savez_compressed(npz, A_unit=a, B_unit=b, AB_unit=ab, X=x, columns=assembler.COLUMNS)
    domain = SOURCE / 'config/push_action_domain.json'
    manifest = dict(N=128, D=6, calc_second_order=False, task='push', rows=1024, seed=2026112204,
                    order='A, AB_0..AB_5, B', distribution='independent uniform',
                    domain=read(domain)['id'], domain_sha256=p.digest(domain),
                    samples_sha256=p.digest(samples), npz_sha256=p.digest(npz),
                    original_design=str(old_design), original_fingerprints=old_manifest['design_fingerprints'],
                    original_and_new_a_b_ab_exact=True, non_speed_physical_values_exact=True,
                    push=dict(seed=2026112204, rows=1024, bounds=assembler.BOUNDS.tolist(),
                              columns=assembler.COLUMNS, npz_sha256=p.digest(npz)))
    p.atomic_json(design_dir / 'manifest.json', manifest)
    for name in ('rows','worker_results','row_locks','calibration_locks','calibrations'):
        (OUT / name).mkdir()
    base_sha = p.digest(OUT/'base_config.json')
    m = dict(mode='push_20261206_v2', tasks=['push'], N=128, D=6, calc_second_order=False,
             seed=2026112204, planned_total=1024, planned_per_task=1024, source_fingerprints=frozen,
             base_config_sha256=base_sha, design_fingerprints={file.name:p.digest(file) for file in design_dir.iterdir()},
             workers_max=6, worker_threads=1, collection_started=False, execution_requires_explicit_run=True,
             score_version='unchanged_push_release_0p3s_position_sigmoid', bounds={'push':assembler.ACTION_BOUNDS['push']},
             score_provider_sha256=p.digest(SOURCE/'research_spec.py'),
             action_validator_sha256=p.digest(SOURCE/'push_action_spec.py'),
             calibration_policy='512 verified archived reports, copied byte-for-byte; reissued cache identities bind the new source and base config',
             raw_null_policy='Observed tetrahedron inversion, robot_environment_contact, release_not_observed only; must be a verified executed row; raw null retained; other outcomes halt')
    p.atomic_json(OUT/'collection_manifest.json', m)
    receipts = {}
    for row in old_rows:
        saved_path = OLD/'worker_results'/(row['sample_id']+'.json')
        saved = read(saved_path)
        assert saved['sample'] == row and saved['source_fingerprints'] == old_manifest['source_fingerprints']
        result = saved['result']
        assert result['task_executed'] and result['input_verified']
        receipts.setdefault(result['calibration_key'], []).append((saved_path, result))
    reused = {}
    old_source_identity = fingerprint_json(old_manifest['source_fingerprints'])
    for row in rows:
        key, new_identity = p.calibration_identity(OUT, row)
        if key in reused:
            continue
        report = OLD/'calibrations'/key/'calibration.json'
        old_identity_path = OLD/'calibrations'/(key+'.identity.json')
        old_identity = read(old_identity_path)
        assert old_identity == dict(new_identity, frozen_source_sha256=old_source_identity,
                                    base_config_sha256=old_manifest['base_config_sha256'])
        cal = read(report)
        assert cal['status'] == 'virtual_calibrated' and cal['mujoco'] == new_identity['mujoco']
        assert cal['source_sha256'] == new_identity['calibration_source']
        assert cal['target_keff_N_mm'] == new_identity['keff_N_mm']
        assert cal['profile']['mass_kg'] == new_identity['mass_kg']
        assert cal['profile']['dimensions_xyz_m'] == new_identity['dimensions'] and cal['profile']['name'] == new_identity['object']
        assert np.isfinite([cal['young_pa'], cal['keff_N_mm']]).all() and min(cal['young_pa'], cal['keff_N_mm']) > 0.
        for saved_path, record in receipts[key]:
            assert Path(record['calibration_path']) == report
            assert record['calibrated_keff_N_mm'] == cal['keff_N_mm'] and record['young_pa'] == cal['young_pa']
            assert record['calibration_spec'] == {k:v for k,v in old_identity.items() if k not in ('frozen_source_sha256','base_config_sha256')}
        local_report = OUT/'calibrations'/key/'calibration.json'
        local_report.parent.mkdir()
        shutil.copyfile(report, local_report)
        sha = p.digest(report)
        assert p.digest(local_report) == sha
        local_identity = local_report.parent.parent/(key+'.identity.json')
        p.atomic_json(local_identity, new_identity)
        reused[key] = dict(source_report=str(report), source_report_sha256=sha,
                           previous_identity_sha256=p.digest(old_identity_path), new_identity_sha256=p.digest(local_identity),
                           matched_approved_receipts=len(receipts[key]))
    assert len(reused) == len(receipts) == 512
    p.atomic_json(OUT/'calibration_reuse.json', dict(verified_against_archive=str(OLD),
                   keys_reused=len(reused), old_episodes_reused=0, reused_reports=reused))
    m['calibration_reuse_sha256'] = p.digest(OUT/'calibration_reuse.json')
    p.atomic_json(OUT/'collection_manifest.json', m)
    p.verify_frozen(OUT)
    p.atomic_json(OUT/'preflight.json', dict(episodes_executed=0, original_design=str(old_design),
        normalized_arrays_exact=['A_unit','B_unit','AB_unit'], non_speed_inputs_exact=True,
        non_speed_config_exact=True, archived_calibrations_verified=len(reused),
        physically_changed_sample_input='commanded speed', archived_source_differences=changes,
        score_provider_sha256=m['score_provider_sha256'], prepared_design_source_sha256=p.digest(PREPARED/'push_design.py')))
    print('Sealed 1024 rows and 512 prior calibration reports', flush=True)


if __name__ == '__main__':
    prepare()
