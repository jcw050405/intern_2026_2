"""Prepare and statically validate a Push-only design. This module never runs physics."""
import argparse
import hashlib
import json
from pathlib import Path
import shutil
import sys

import numpy as np

HERE = Path(__file__).resolve().parent
SOURCE = HERE / 'push_source' / 'minimal_scene'
DOMAIN = SOURCE / 'config' / 'push_action_domain.json'
SAMPLER = HERE.parents[1] / 'data_collection/saltelli_20261103T205659/sampler_packages'
sys.path.insert(0, str(SOURCE))
from research_spec import ACTION_BOUNDS, PROPERTY_BOUNDS, validate_action
from saltelli_design import PROPERTY_NAMES, assemble_rows, generate_base

BOUNDS = np.vstack((PROPERTY_BOUNDS, list(ACTION_BOUNDS['push'].values())))
COLUMNS = [*PROPERTY_NAMES, *ACTION_BOUNDS['push']]


def normalize(physical):
    x = np.asarray(physical, dtype=float)
    if x.ndim != 2 or x.shape[1] != 6 or not np.isfinite(x).all():
        raise ValueError('Expected a finite N x 6 physical input array')
    lo, hi = BOUNDS.T
    if np.any(x < lo) or np.any(x > hi):
        raise ValueError('Outside the v2 Push training domain')
    return (x-lo)/(hi-lo)


def assemble(a, b, seed):
    rows = assemble_rows('push', a, b, seed)
    normalize([row['values'] for row in rows])
    return rows


def pilot_candidates():
    return tuple(json.loads(DOMAIN.read_text())['pilot_candidate_speeds_m_s'])


def check(seed):
    base = json.loads((HERE/'push_base_config.json').read_text())
    validate_action('push',base['actions']['push'])
    for speed in pilot_candidates():
        validate_action('push',{**base['actions']['push'],'speed_m_s':speed})
    sys.path.append(str(SAMPLER))
    a, b = generate_base(128, seed)
    rows = assemble(a, b, seed)
    unit = normalize([r['values'] for r in rows]).reshape(128,8,6)
    np.testing.assert_allclose(unit[:,0],a,rtol=0,atol=1e-14)
    np.testing.assert_allclose(unit[:,-1],b,rtol=0,atol=1e-14)
    for column in range(6):
        expected=a.copy()
        expected[:,column]=b[:,column]
        np.testing.assert_allclose(unit[:,column+1],expected,rtol=0,atol=1e-14)
    return rows


def prepare_collection(output, seed):
    """Seal only Push inputs in the existing worker format."""
    from collect_parallel import fingerprints, verify_frozen
    from collect_saltelli import digest

    rows = check(seed)
    output.mkdir(parents=True, exist_ok=False)
    design = output/'design'
    design.mkdir()
    samples = design/'samples.jsonl'
    with samples.open('x') as stream:
        for row in rows:
            stream.write(json.dumps(row, allow_nan=False)+'\n')
    unit = np.array([r['normalized'] for r in rows]).reshape(128,8,6)
    np.savez_compressed(design/'push.npz', A_unit=unit[:,0], B_unit=unit[:,-1],
                        AB_unit=unit[:,1:-1], X=np.array([r['values'] for r in rows]), columns=COLUMNS)
    domain = json.loads(DOMAIN.read_text())['id']
    manifest = dict(domain=domain, N=128, D=6, calc_second_order=False,
                    order='A, AB_0..AB_5, B', distribution='independent uniform',
                    samples_sha256=digest(samples), domain_sha256=digest(DOMAIN),
                    push=dict(seed=seed, rows=len(rows), columns=COLUMNS, bounds=BOUNDS.tolist(),
                              npz_sha256=digest(design/'push.npz')))
    (design/'manifest.json').write_text(json.dumps(manifest,indent=2)+'\n')
    shutil.copyfile(HERE/'push_base_config.json',output/'base_config.json')
    source_hashes = fingerprints()
    for filename in source_hashes:
        destination = output/'source_frozen'/filename
        destination.parent.mkdir(parents=True,exist_ok=True)
        shutil.copyfile(SOURCE.parent/filename,destination)
        if digest(destination) != source_hashes[filename]:
            raise ValueError(f'Source changed during preparation: {filename}')
    for name in ('rows','worker_results','row_locks','calibration_locks'):
        (output/name).mkdir()
    collection = dict(mode='push_20261206_v2', tasks=['push'], N=128, D=6,
                      planned_total=len(rows), planned_per_task=len(rows),
                      source_fingerprints=source_hashes, base_config_sha256=digest(output/'base_config.json'),
                      design_fingerprints={p.name:digest(p) for p in design.iterdir()},
                      workers_max=6, worker_threads=1, collection_started=False,
                      execution_requires_explicit_run=True,
                      score_version='unchanged_push_release_0p3s_position_sigmoid',
                      bounds={'push':ACTION_BOUNDS['push']})
    (output/'collection_manifest.json').write_text(json.dumps(collection,indent=2)+'\n')
    verify_frozen(output)
    return rows


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--seed', type=int, required=True)
    parser.add_argument('--output', type=Path, help='optional new directory for a sealed Push-only input collection')
    args = parser.parse_args()
    rows = prepare_collection(args.output,args.seed) if args.output else check(args.seed)
    print(f'Validated {len(rows)} Push input rows and normalization; no episodes executed.')


if __name__ == '__main__':
    main()
