"""New-data training orchestration, reusing frozen A-stage learning functions.

No simulator imports. Outputs are exclusive-create inside this directory.
The obsolete A-stage prepare/derived_score/Sobol functions are never invoked.
"""
import csv
import hashlib
import io
import json
from pathlib import Path
import sys
import types
import numpy as np

OUT = Path(__file__).resolve().parent
ROOT = OUT.parents[1]
A = ROOT/'analysis/a1_a4_20261117T103914Z'
B = ROOT/'analysis/b1_b5_20261117T112513Z'
NEW = ROOT/'analysis/lift_push_resume_20261123T061755Z'
RAW = ROOT/'analysis/lift_push_final_20261122T112342Z'
SEED = 20261124
BOUNDS = {
    'lift': [[.01,.2],[.3,1.],[.1,1.],[.3,6.],[.55,1.],[.05,.2]],
    'push': [[.01,.2],[.3,1.],[.1,1.],[.01,.05],[.55,.90],[-.15,.15]],
}


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def write_json(name, value):
    with (OUT/name).open('x') as f:
        json.dump(value,f,ensure_ascii=False,indent=2,allow_nan=False)


def load_module(path, name):
    module = types.ModuleType(name)
    module.__file__ = str(path)
    sys.modules[name] = module
    exec(compile(path.read_bytes(),str(path),'exec'),module.__dict__)
    return module


def load_training_module():
    # The original run.py has only a guarded main; no A-stage output is touched.
    sys.modules['mlp'] = load_module(A/'mlp.py','_reused_mlp')
    m = load_module(A/'run.py','_reused_training')
    m.OUT, m.SEED = OUT, SEED
    # Preserve the approved 6-64-32-1 architecture supported by the selector.
    # Only learning rate/epoch selection uses development data, never heldout.
    m.CANDIDATES = [dict(hidden=[64,32],lr=.003),dict(hidden=[64,32],lr=.001)]
    m.write_json = write_json
    return m


def prepare():
    data, provenance = {},dict(collections={},files={})
    def read(path):
        provenance['files'][str(path.relative_to(ROOT))] = digest(path)
        return path.read_bytes()
    for task, expected_null, expected_seed in [('lift',14,2026112203),('push',209,2026112204)]:
        collection = RAW/f'{task}_main'
        manifest = json.loads(read(collection/'design/manifest.json'))
        assert (manifest['N'],manifest['D'],manifest['rows'],manifest['seed'],manifest['calc_second_order']) == (128,6,1024,expected_seed,False)
        bounds = np.array(BOUNDS[task])
        np.testing.assert_array_equal(manifest['bounds'],bounds)
        raw = read(collection/'design/samples.jsonl')
        assert hashlib.sha256(raw).hexdigest() == manifest['samples_sha256']
        samples = [json.loads(s) for s in raw.splitlines()]
        read(collection/'design'/f'{task}.npz')
        scores = list(csv.DictReader(io.StringIO(read(collection/'results.csv').decode())))
        derived_raw = read(NEW/f'{task}_derived_scores.csv')
        rows = list(csv.DictReader(io.StringIO(derived_raw.decode())))
        assert len(samples) == len(scores) == len(rows) == 1024
        score_map = {s['sample_id']:s for s in scores}
        assert len(score_map) == 1024
        columns = samples[0]['columns']
        physical = np.array([[float(r[c]) for c in columns] for r in rows])
        x = (physical-bounds[:,0])/(bounds[:,1]-bounds[:,0])
        assert np.isfinite(x).all() and x.min() >= 0 and x.max() <= 1
        records, mask, y = [], [], []
        for i,(r,s) in enumerate(zip(rows,samples)):
            raw_score = score_map[s['sample_id']]
            assert r['sample_id'] == s['sample_id'] and r['task'] == s['task'] == task
            assert int(r['base_index']) == s['base_index'] == i//8
            assert s['row_index'] == i and s['seed'] == expected_seed
            assert s['matrix'] == r['matrix'] == ('A' if i%8==0 else 'B' if i%8==7 else 'AB')
            if 1 <= i%8 <= 6:
                assert int(r['swap_index']) == s['swap_index'] == i%8-1
            np.testing.assert_array_equal(physical[i],s['values'])
            np.testing.assert_allclose(x[i],s['normalized'],rtol=0,atol=3e-16)
            raw_j = None if raw_score['J']=='' else float(raw_score['J'])
            assert (r['original_J']=='') == (raw_j is None) == (r['original_null']=='True')
            if raw_j is not None:
                assert raw_j == float(r['original_J'])
            else:
                # Explicit approved types only; unexpected nulls must stop.
                if task=='lift':
                    assert r['status']=='numerical_invalid' and 'Observed tetrahedron inversion' in r['error']
                else:
                    assert (r['status']=='numerical_invalid' and 'Observed tetrahedron inversion' in r['error']) or (r['status']=='physical_stop' and r['failure_reason'] in ('robot_environment_contact','release_not_observed'))
            target = 0. if raw_j is None else raw_j
            assert float(r['J_derived']) == target and 0 <= target <= 1
            assert raw_score['status'] == r['status']
            mask.append(raw_j is None)
            y.append(target)
            records.append(dict(sample_id=s['sample_id'],base_index=s['base_index'],
                                original_J=raw_j,original_status=r['status']))
        blocks = physical.reshape(128,8,6)
        for j in range(6):
            expected = blocks[:,0].copy()
            expected[:,j] = blocks[:,7,j]
            np.testing.assert_array_equal(blocks[:,j+1],expected)
        assert sum(mask) == expected_null
        data[task] = dict(x=x,y=np.array(y),mask=np.array(mask),bounds=bounds,
                          columns=columns,records=records,physical=physical,derived_raw=derived_raw)
        provenance['collections'][task] = dict(path=str(collection),seed=expected_seed,
            samples_sha256=manifest['samples_sha256'],rows=1024,valid=1024-expected_null,
            null_to_zero=expected_null,complete_blocks=128,
            score_version='Lift F .3–6 N, compression margin 0' if task=='lift' else 'unchanged Push task; approved null penalty 0')
    return data,provenance


def main():
    module = load_training_module()
    data, provenance = prepare()
    # Protect old A/B artifacts and sources as well as all consumed input files.
    protected = {str(p.relative_to(ROOT)):digest(p) for folder in (A,B) for p in folder.iterdir() if p.is_file()}
    protected.update(provenance['files'])
    protected.update({str(p.relative_to(ROOT)):digest(p) for p in (ROOT/'minimal_scene/research_spec.py',ROOT/'minimal_scene/research_tasks.py')})
    write_json('protected_inputs.json',protected)
    write_json('input_provenance.json',provenance)
    write_json('run_config.json',dict(seed=SEED,candidates=module.CANDIDATES,common=module.COMMON,
        architecture_policy='Reuse approved 6-64-32-1; compare two learning rates only',
        old_training_source=str(A/'run.py'),old_mlp_source=str(A/'mlp.py'),
        no_simulation=True,score_policy='valid J unchanged; explicitly approved null types become 0 in derived targets only',
        independent_evaluation=False))
    with (OUT/'mlp.py').open('xb') as f:
        f.write((A/'mlp.py').read_bytes())
    write_json('c2_selection.json',json.loads((NEW/'c2_selection.json').read_text()))
    for task,d in data.items():
        with (OUT/f'{task}_data.csv').open('xb') as f:
            f.write(d['derived_raw'])
        with (OUT/f'{task}_data.npz').open('xb') as f:
            np.savez_compressed(f,x=d['x'],physical=d['physical'],y=d['y'],null_mask=d['mask'],
                base_index=np.repeat(np.arange(128),8),bounds=d['bounds'],columns=d['columns'])
        norm = json.loads((A/f'{task}_normalization.json').read_text())
        norm.update(bounds=d['bounds'].tolist(),target='continuous J; approved raw null -> 0 only in derived data',
                    data_score_version=provenance['collections'][task]['score_version'])
        write_json(f'{task}_normalization.json',norm)
        module.train(task,d)
    manifest = {p.name:dict(sha256=digest(p),bytes=p.stat().st_size)
                for p in OUT.iterdir() if p.is_file() and p.suffix in ('.json','.npz','.py','.csv')}
    write_json('artifact_manifest.json',manifest)
    for name,expected in protected.items():
        assert digest(ROOT/name)==expected, name
    write_json('training_verification.json',dict(protected_files_unchanged=len(protected),
        original_data_unchanged=True,old_models_unchanged=True,no_simulation=True,
        block_disjoint_splits=True,normalization_and_raw_score_alignment=True))
    print('TRAINING COMPLETE',flush=True)


if __name__=='__main__':
    main()
